#!/usr/bin/env python3
"""Run the pre-specified design-only evaluation of the two executed designs (post hoc).

Plan of record: provenance/exploratory/v10_design_evaluation_v1.yaml, pinned by sha256 in
src/microgrowagents/analysis/design_evaluation.py together with the pinned amendments file
provenance/exploratory/v10_design_evaluation_v1_amendments.yaml.

All stages write under one root, outputs/exploratory/v10_design_evaluation_<YYYYMMDD>/ of
this worktree, whose date is the UTC date the first canary attempt starts:

  canary     v10 and round 1 only, at the canary settings: checks c01-c11, every v10 and
             round-1 output, the s = 42 reproduction gate and one timing seed, which runs in
             its own process exactly as every seed of the full sweep does. Each run is a new
             canary/attempt_<n>/.
  full       both designs and both rounds at the full settings, the seed sweep and the
             determinism check. Refuses unless the latest canary attempt passed at the same
             HEAD and plan sha256.
  summarize  the headline percentile overview and the tracked manifest
             provenance/exploratory/v10_design_evaluation_<YYYYMMDD>_outputs.sha256.

Every stage runs the plan's checks in order before any metric. A failure stops the run with
the check's name and writes no metric file; c11 only disables the seed sweep. A stage writes
a new directory and never overwrites one, never writes under --data-root, and appends to the
root's deviations.jsonl. Inputs are read from --data-root (the checkout holding the
gitignored inputs), only their columns_read are read, and archive members are read in memory.

The c11 alternative: when the canary's reproduction gate fails, the full evaluation may run
without the seed sweep only after the owner records that decision as one line appended to the
root's deviations.jsonl before the full run, for example

  {"id": "D9", "utc": "...", "stage": "owner", "kind": "amendment",
   "description": "run the full evaluation without the seed sweep", "reason": "...",
   "evidence": {"decision": "run_full_without_seed_sweep", "canary_attempt": 2},
   "decided_before_full_run": true}
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import multiprocessing
import platform
import re
import subprocess
import sys
import tarfile
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from importlib import metadata
from multiprocessing.connection import Connection
from multiprocessing.connection import wait as wait_for_connections
from pathlib import Path
from typing import Any, NoReturn, TypeVar, cast

import numpy as np
import pandas as pd
import yaml

from microgrowagents.analysis import design_evaluation as de
from microgrowagents.failures import report_degraded_operation

T = TypeVar("T")

REPO = Path(__file__).resolve().parents[1]
ROOT_PREFIX = "v10_design_evaluation_"
CHECK_NAMES: tuple[str, ...] = (
    "c01_plan", "c02_tree", "c03_hashes", "c04_archive_members", "c05_factor_order",
    "c06_matrix_shape", "c07_executed_levels", "c08_layouts", "c09_ctrl_media",
    "c10_regeneration", "c11_reproduction",
)
DEVIATION_KINDS: tuple[str, ...] = ("run_start", "amendment", "incident", "deviation", "gate_failure")
OWNER_DECISION = "run_full_without_seed_sweep"
ROOT_FILES: tuple[str, ...] = (
    "plan/v10_design_evaluation_v1.yaml", "plan/plan_sha256.json", "inputs_manifest.json",
    "deviations.jsonl",
)
PACKAGES: tuple[str, ...] = ("numpy", "scipy", "pandas", "matplotlib", "pyyaml", "openpyxl")
TSV_FLOAT_FORMAT = "%.17g"
#: The seed that reproduces the executed matrices (the generator's own seed).
REPRODUCTION_SEED = 42
#: Inputs whose missing file or hash mismatch is logged and never stops the run.
INFORMATIONAL_INPUTS: tuple[str, ...] = ("r2_per_well_590_layout",)
#: The rollup's level columns, in factor order.
R2_LEVEL_COLUMNS: tuple[str, ...] = ("Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ")
MATRIX_KEYS = {"v10": "v10_matrix", "matrix_20260129": "m0129_matrix"}
FACTOR_KEYS = {"v10": "v10_factors", "matrix_20260129": "m0129_factors"}
POOL_KEYS = {"v10": "v10_pool", "matrix_20260129": "m0129_pool"}
R1_PLATE_KEYS = {1: "r1_plate1", 2: "r1_plate2", 3: "r1_plate3"}
#: checks.c08_layouts and metrics.g.plates_observed.
R1_PLATES = (1, 2, 3)
R1_WELLS_PER_PLATE = 96
R1_DESIGNED_PER_PLATE = 23
R1_CTRL_PER_PLATE = 4
R2_PLATES = (1, 2, 3, 4)
R2_ROWS = 340
R2_STANDARDS = 48
R2_CULTURE_PER_PLATE = (76, 72, 72, 72)
R2_DESIGNED_PER_PLATE = (18, 17, 17, 17)
WELLS_PER_CONDITION = 4
DESIGNED = re.compile(r"^MPOB_(\d{3})$")
CULTURE = re.compile(r"^(MPOB_\d{3}|ctrl_media)$")
PERCENTILE_COLUMNS = ["design", "baseline", "metric", "scaling", "direction", "real", "B_eff", "n_nan",
                      "n_inf", "median", "q025", "q975", "pct_asc", "share_beaten"]
SWEEP_PERCENTILE_COLUMNS = ["metric", "scaling", "direction", "v10", "K_run", "median", "q025", "q975",
                            "pct_asc", "share_beaten", "rank_r", "wilson_low", "wilson_high"]
RUNS_COLUMNS = ["design", "seed", "status", "iterations", "converged", "criterion_raw_mM", "wall_seconds"]


class CheckFailed(ValueError):
    """A plan check refused the inputs; the message says what failed."""

    def __init__(self, message: str, observed: Any = None, *, check: str | None = None) -> None:
        super().__init__(message)
        self.observed = observed
        self.check = check


@dataclass(frozen=True)
class Context:
    """Where a stage runs and what it is pinned to (tests substitute synthetic roots)."""

    repo: Path = REPO
    src_root: Path = REPO / "src"
    data_root: Path | None = None
    out: Path | None = None
    plan_pin: str = de.PLAN_SHA256
    amendments_pin: str | None = de.AMENDMENTS_SHA256
    optimiser: de.OptimiserSettings = field(default_factory=de.OptimiserSettings)
    recorded: Mapping[str, float] = field(default_factory=lambda: dict(de.RECORDED_CRITERION))


# --- files, hashes and the deviation log ----------------------------------------------------------


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def versions() -> dict[str, str]:
    out = {"python": sys.version.split()[0], "platform": platform.platform()}
    for name in PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "absent"
    return out


def _jsonable(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, (Decimal, Path)):
        return str(value)
    raise TypeError(f"Not JSON serializable: {type(value)!r}")


def write_json(path: Path, payload: Any, *, sort_keys: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=sort_keys, default=_jsonable) + "\n")


def write_tsv(frame: pd.DataFrame, path: Path) -> None:
    """Tables that round-trip binary64 (settings.tsv_float_format); a missing value is ``NA``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, sep="\t", index=False, float_format=TSV_FLOAT_FORMAT, na_rep="NA")


def read_tsv(path: Path) -> pd.DataFrame:
    """A table this run wrote, parsed exactly (settings.csv_float_precision)."""
    return pd.read_csv(path, sep="\t", float_precision="round_trip")


def new_directory(path: Path) -> Path:
    """A new stage directory; an existing one, empty or not, is never written into."""
    if path.exists():
        raise SystemExit(f"Refusing to overwrite the existing directory {path}")
    path.mkdir(parents=True)
    return path


def append_deviation(root: Path, stage: str, kind: str, description: str, reason: str = "",
                     evidence: Any = None, decided_before_full_run: bool | None = None) -> dict[str, Any]:
    """Append one record to the root's deviations.jsonl (append only; the first line is R0)."""
    if kind not in DEVIATION_KINDS:
        raise ValueError(f"Unknown deviation kind {kind!r}; the plan's kinds are {list(DEVIATION_KINDS)}")
    path = root / "deviations.jsonl"
    count = len(path.read_text(encoding="utf-8").splitlines()) if path.exists() else 0
    if count == 0 and kind != "run_start":
        raise ValueError("The first record of deviations.jsonl must be the run-start record R0")
    entry = {
        "id": f"{'R' if kind == 'run_start' else 'D'}{count}",
        "utc": now(),
        "stage": stage,
        "kind": kind,
        "description": description,
        "reason": reason,
        "evidence": {} if evidence is None else evidence,
        "decided_before_full_run": decided_before_full_run,
    }
    root.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True, default=_jsonable) + "\n")
    return entry


def log_infinite_references(root: Path, stage: str, table: str, rows: Sequence[Mapping[str, Any]]) -> None:
    """Amendment A3: quantiles over a reference holding +inf use limit values; log each such table."""
    if rows:
        append_deviation(root, stage, "deviation", f"quantiles in {table} use limit values for references holding +inf",
                         reason="percentiles.quantiles (numpy 'linear') is undefined when a reference holds +inf; "
                                "an infinite neighbour gives an infinite quantile (amendment A3)",
                         evidence={"table": table, "rows": [dict(row) for row in rows]})


def _deviation_records(root: Path) -> list[dict[str, Any]]:
    path = root / "deviations.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _files(directory: Path) -> list[Path]:
    return sorted((p for p in directory.rglob("*") if p.is_file()),
                  key=lambda p: p.relative_to(directory).as_posix())


def _manifest_text(directory: Path, exclude: Sequence[str] = ()) -> str:
    lines = [f"{sha256_file(p)}  {p.relative_to(directory).as_posix()}" for p in _files(directory)
             if p.relative_to(directory).as_posix() not in exclude]
    return "".join(line + "\n" for line in lines)


def write_manifest(directory: Path, exclude: Sequence[str]) -> Path:
    """sha256sum-format manifest of every file under ``directory`` except ``exclude``."""
    path = directory / "outputs_manifest.sha256"
    text = _manifest_text(directory, (*exclude, "outputs_manifest.sha256"))
    path.write_text(text)
    return path


def read_manifest(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if line.strip():
            digest, relative = line.split("  ", 1)
            out[relative] = digest
    return out


# --- c01 and c02: the plan and the working tree ----------------------------------------------------


def load_plan(repo: Path, pin: str) -> tuple[dict[str, Any], bytes]:
    """The plan and its bytes, refused unless the bytes match the pinned sha256."""
    path = repo / de.PLAN_RELPATH
    if not path.is_file():
        raise CheckFailed(f"the plan is missing at {de.PLAN_RELPATH}")
    payload = path.read_bytes()
    got = sha256_bytes(payload)
    if got != pin:
        raise CheckFailed(f"plan sha256 {got} != pinned {pin}", {"observed": got, "pinned": pin})
    plan: dict[str, Any] = yaml.safe_load(payload.decode("utf-8"))
    return plan, payload


def check_amendments(repo: Path, pin: str | None) -> dict[str, Any] | None:
    """Amendments, refused when there is a file without a pin or a pin without the file."""
    path = repo / de.AMENDMENTS_RELPATH
    if pin is None:
        if path.exists():
            raise CheckFailed(f"an amendments file exists at {de.AMENDMENTS_RELPATH} but no pin is set")
        return None
    if not path.is_file():
        raise CheckFailed(f"the pinned amendments file is missing at {de.AMENDMENTS_RELPATH}")
    got = sha256_file(path)
    if got != pin:
        raise CheckFailed(f"amendments sha256 {got} != pinned {pin}")
    amendments: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return amendments


def _git(repo: Path, *args: str) -> str:
    try:
        completed = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as err:
        raise CheckFailed(f"git {' '.join(args)} failed in {repo}: {err}") from err
    return completed.stdout


def check_tree(repo: Path, src_root: Path) -> dict[str, Any]:
    """A clean working tree, its HEAD, and the package and library resolving under src_root."""
    status = _git(repo, "status", "--porcelain")
    if status.strip():
        raise CheckFailed(f"the working tree is not clean:\n{status}", {"status": status})
    head = _git(repo, "rev-parse", "HEAD").strip()
    import microgrowagents

    package = Path(str(microgrowagents.__file__)).resolve()
    library = Path(str(de.__file__)).resolve()
    root = Path(src_root).resolve()
    for path in (package, library):
        if not path.is_relative_to(root):
            raise CheckFailed(f"{path} does not resolve under {root}")
    return {"head": head, "clean": True, "microgrowagents": str(package), "library": str(library),
            "src_root": str(root)}


# --- c03-c05: readers -------------------------------------------------------------------------------


def _member_kind(member: tarfile.TarInfo) -> str:
    if member.issym():
        return "a symbolic link"
    if member.islnk():
        return "a hard link"
    if member.isdir():
        return "a directory"
    return f"tar type {member.type!r}"


def _read_members(archive: bytes, members: Mapping[str, str]) -> tuple[dict[str, bytes], list[dict[str, Any]]]:
    out: dict[str, bytes] = {}
    details: list[dict[str, Any]] = []
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        entries = tar.getmembers()
        for key, name in members.items():
            matches = [m for m in entries if m.name == name]
            if not matches:
                raise CheckFailed(f"archive member {name} is missing", check="c04_archive_members")
            if len(matches) > 1:
                raise CheckFailed(f"archive member {name} appears {len(matches)} times",
                                  check="c04_archive_members")
            member = matches[0]
            if not member.isreg():
                raise CheckFailed(f"archive member {name} is not a regular file ({_member_kind(member)})",
                                  check="c04_archive_members")
            handle = tar.extractfile(member)
            if handle is None:
                raise CheckFailed(f"archive member {name} cannot be read", check="c04_archive_members")
            with handle:
                out[key] = handle.read()
            details.append({"key": key, "member": name, "type": "regular file", "bytes": int(member.size)})
    return out, details


def read_archive_members(archive: bytes, members: Mapping[str, str]) -> dict[str, bytes]:
    """The named members' bytes, read in memory; links, directories and gaps are refused."""
    return _read_members(archive, members)[0]


def check_factor_order(header: Sequence[str], names: Sequence[str]) -> None:
    """c05: a header must equal the factor names in order (the filter indexes by position)."""
    if list(header) != list(names):
        raise CheckFailed(f"factor order {list(header)} != {list(names)}; "
                          "create_mp_medium_filter indexes columns by position")


def read_design_matrix(payload: bytes, expected_sha256: str, names: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    """A design matrix row for row: exact float values and the CSV tokens, under its pin."""
    got = sha256_bytes(payload)
    if got != expected_sha256:
        raise CheckFailed(f"matrix sha256 {got} != pinned {expected_sha256}")
    header = [str(c) for c in pd.read_csv(io.BytesIO(payload), nrows=0).columns]
    check_factor_order(header, names)
    columns = list(names)
    tokens = pd.read_csv(io.BytesIO(payload), dtype=str, keep_default_na=False)[columns]
    values = pd.read_csv(io.BytesIO(payload), float_precision="round_trip")[columns]
    return values.to_numpy(float), tokens.to_numpy(str)


def _allowed_columns(allowed: Sequence[str], columns: Sequence[str] | None) -> list[str]:
    wanted = list(allowed if columns is None else columns)
    outside = [c for c in wanted if c not in list(allowed)]
    if outside:
        raise ValueError(f"{outside} are not in the plan's columns_read {list(allowed)}")
    return wanted


def read_table(payload: bytes, allowed: Sequence[str], columns: Sequence[str] | None = None, *,
               sep: str = ",", text: bool = False) -> pd.DataFrame:
    """Only the requested columns of a CSV or TSV, each of which must be in columns_read."""
    wanted = _allowed_columns(allowed, columns)
    options: dict[str, Any] = (
        {"dtype": str, "keep_default_na": False} if text else {"float_precision": "round_trip"}
    )
    frame = pd.read_csv(io.BytesIO(payload), sep=sep, usecols=wanted, **options)
    return frame[wanted]


def load_round1_plates(payloads: Mapping[int, bytes], allowed: Sequence[str],
                       columns: Sequence[str] | None = None) -> pd.DataFrame:
    """The executed round-1 plate tables, numbered by their file (plate1-3), columns_read only."""
    wanted = _allowed_columns(allowed, columns)
    frames = []
    for plate in sorted(payloads):
        frame = read_table(payloads[plate], allowed, wanted, sep="\t")
        frame.insert(0, "Plate", int(plate))
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def load_round2_rollup(payload: bytes, allowed: Sequence[str], columns: Sequence[str] | None = None) -> pd.DataFrame:
    """The round-2 condition rollup as text tokens (the half-unit rule needs the tokens)."""
    return read_table(payload, allowed, columns, text=True)


def load_round2_assignment(payload: bytes, allowed: Sequence[str], columns: Sequence[str] | None = None,
                           sheet: str = "Sheet1") -> pd.DataFrame:
    """The round-2 well-assignment workbook; its only sheet, columns_read only."""
    wanted = _allowed_columns(allowed, columns)
    with pd.ExcelFile(io.BytesIO(payload)) as book:
        if list(book.sheet_names) != [sheet]:
            raise CheckFailed(f"the workbook's sheets are {book.sheet_names}, expected only {sheet}")
        frame = book.parse(sheet, usecols=wanted)
    return frame[wanted]


def load_round2_590(payload: bytes, allowed: Sequence[str], columns: Sequence[str] | None = None) -> pd.DataFrame:
    """The 590 nm per-well table's layout columns only (the informational cross-check)."""
    return read_table(payload, allowed, columns, sep="\t")


@dataclass
class InputSet:
    """Every verified input's bytes (files and archive members), read exactly once."""

    payloads: dict[str, bytes]
    manifest: list[dict[str, Any]]
    members: list[dict[str, Any]]
    per_well_590: str


def verify_inputs(data_root: Path, plan: Mapping[str, Any]) -> InputSet:
    """c03 (with c04's member rules): every input, archive and member against its pin."""
    payloads: dict[str, bytes] = {}
    manifest: list[dict[str, Any]] = []
    bad: list[str] = []
    per_well_590 = "verified"
    members: dict[str, dict[str, str]] = {}
    for key, spec in plan["inputs"].items():
        if "archive" in spec:
            members.setdefault(spec["archive"], {})[key] = spec["member"]
        elif "sha256" in spec:
            path = Path(data_root) / spec["path"]
            payload = path.read_bytes() if path.is_file() else None
            got = None if payload is None else sha256_bytes(payload)
            manifest.append({"key": key, "path": spec["path"], "member": None, "entity": spec.get("entity"),
                             "expected_sha256": spec["sha256"], "observed_sha256": got,
                             "bytes": None if payload is None else len(payload)})
            if payload is not None and got == spec["sha256"]:
                payloads[key] = payload
            elif key in INFORMATIONAL_INPUTS:
                per_well_590 = "missing" if payload is None else "sha256_mismatch"
            else:
                bad.append(f"{key}: {spec['path']} ({got or 'missing'})")
    if bad:
        raise CheckFailed("inputs do not match the plan: " + "; ".join(bad), {"inputs": manifest})
    details: list[dict[str, Any]] = []
    for archive_key, named in members.items():
        contents, read = _read_members(payloads[archive_key], named)
        details.extend(read)
        for key, payload in contents.items():
            spec = plan["inputs"][key]
            got = sha256_bytes(payload)
            manifest.append({"key": key, "path": plan["inputs"][archive_key]["path"], "member": spec["member"],
                             "entity": spec.get("entity"), "expected_sha256": spec["sha256"],
                             "observed_sha256": got, "bytes": len(payload)})
            if got == spec["sha256"]:
                payloads[key] = payload
            else:
                bad.append(f"{key}: member {spec['member']} ({got})")
    if bad:
        raise CheckFailed("archive members do not match the plan: " + "; ".join(bad), {"inputs": manifest})
    return InputSet(payloads, manifest, details, per_well_590)


# --- c07-c10: executed levels, layouts, ctrl_media and regeneration -----------------------------------


def check_round1_levels(plates: pd.DataFrame, matrix: np.ndarray, rtol: float) -> dict[str, Any]:
    """c07 round 1: constant levels within each condition and MPOB_k equal to matrix row k."""
    matrix = np.asarray(matrix, float)
    designed = plates[plates["Condition_ID"].astype(str).str.match(DESIGNED)].copy()
    designed["Condition_ID"] = designed["Condition_ID"].astype(str)
    numbers = pd.to_numeric(designed["MPOB_Condition_Number"], errors="coerce").to_numpy(float)
    labels = [f"MPOB_{int(n):03d}" if np.isfinite(n) else "" for n in numbers]
    mislabelled = sorted({c for c, label in zip(designed["Condition_ID"], labels) if c != label})
    if mislabelled:
        raise CheckFailed(f"Condition_ID disagrees with MPOB_Condition_Number for {mislabelled}")
    columns = list(de.POOL_COLUMNS)
    if not np.isfinite(designed[columns].to_numpy(float)).all():
        raise CheckFailed("round-1 designed levels must be finite")
    uneven: list[str] = []
    first: dict[str, np.ndarray] = {}
    for condition, group in designed.groupby("Condition_ID", sort=True):
        levels = group[columns].to_numpy(float)
        if not np.allclose(levels, levels[0], rtol=rtol, atol=0.0):
            uneven.append(str(condition))
        first[str(condition)] = levels[0]
    if uneven:
        raise CheckFailed(f"levels are not constant across the wells of {uneven}")
    expected = [f"MPOB_{k:03d}" for k in range(1, len(matrix) + 1)]
    missing = [c for c in expected if c not in first]
    extra = sorted(set(first) - set(expected))
    if missing or extra:
        raise CheckFailed(f"designed conditions missing {missing}, unexpected {extra}")
    executed = np.vstack([first[c] for c in expected])
    relative = np.abs(executed - matrix) / np.abs(matrix)
    differing = [c for c, row in zip(expected, relative) if (row > rtol).any()]
    if differing:
        raise CheckFailed(f"executed levels differ from the matrix beyond rtol {rtol} for {differing}",
                          {"max_relative_difference": float(relative.max())})
    return {"conditions": len(expected), "wells": int(len(designed)), "rtol": rtol,
            "max_relative_difference": float(relative.max())}


def check_round2_levels(rollup: pd.DataFrame, matrix_tokens: np.ndarray) -> dict[str, Any]:
    """c07 round 2: the rollup, sorted by ID, within each token's half unit of matrix row k."""
    tokens = np.asarray(matrix_tokens)
    conditions = rollup["condition"].astype(str)
    designed = rollup[conditions.str.match(DESIGNED)].assign(condition=lambda f: f["condition"].astype(str))
    repeated = sorted(set(designed["condition"][designed["condition"].duplicated()]))
    if repeated:
        raise CheckFailed(f"the rollup repeats {repeated}")
    expected = [f"MPOB_{k:03d}" for k in range(1, len(tokens) + 1)]
    present = set(designed["condition"])
    missing = [c for c in expected if c not in present]
    extra = sorted(present - set(expected))
    if missing or extra:
        raise CheckFailed(f"rollup conditions missing {missing}, unexpected {extra}")
    by_id = designed.set_index("condition")
    worst, widest = Decimal(0), Decimal(0)
    differing: list[str] = []
    for k, condition in enumerate(expected):  # sorted by ID, MPOB_k is matrix row k
        for j, column in enumerate(R2_LEVEL_COLUMNS):
            ok, difference, half = de.within_half_unit(str(by_id.at[condition, column]), str(tokens[k, j]))
            worst, widest = max(worst, difference), max(widest, half)
            if not ok and condition not in differing:
                differing.append(condition)
    if differing:
        raise CheckFailed(f"rollup levels differ from the matrix beyond the half-unit allowance for {differing}")
    n_reps = (dict(Counter(designed["n_reps"].astype(str))) if "n_reps" in designed.columns else None)
    return {"conditions": len(expected), "max_absolute_difference_mM": str(worst),
            "max_half_unit_mM": str(widest), "n_reps_recorded": n_reps,
            "rule": "half a unit of the last decimal of each rollup token (docs/V10_DELIVERED_COVERAGE.md, step 2)"}


def _integer_plates(values: pd.Series) -> np.ndarray:
    numbers = pd.to_numeric(values, errors="coerce").to_numpy(float)
    if not (np.isfinite(numbers).all() and (numbers == np.round(numbers)).all()):
        raise CheckFailed(f"plate identifiers must be integers: {sorted(set(values.astype(str)))[:8]}")
    return numbers.astype(int)


def _layout_frame(table: pd.DataFrame) -> pd.DataFrame:
    frame = pd.DataFrame({
        "plate": _integer_plates(table["Plate"]),
        "well": [de.normalise_well(w) for w in table["Well"].astype(str)],
        "condition": table["Condition_ID"].astype(str).str.strip().to_numpy(),
        "replicate": table["Replicate"].to_numpy(),
    })
    frame["role"] = np.where(frame["condition"].str.match(DESIGNED), "designed",
                             np.where(frame["condition"] == de.CONTROL, "ctrl_media", "other"))
    return frame


def _split_and_duplicates(frame: pd.DataFrame) -> None:
    designed = frame[frame["role"] == "designed"]
    spread = designed.groupby("condition")["plate"].nunique()
    split = sorted(str(c) for c in spread[spread > 1].index)
    if split:
        raise CheckFailed(f"designed conditions must each sit on one plate: {split}")
    duplicated = frame[frame.duplicated(["plate", "well"], keep=False)]
    if len(duplicated):
        pairs = sorted({(int(p), str(w)) for p, w in zip(duplicated["plate"], duplicated["well"])})
        raise CheckFailed(f"duplicate (Plate, Well) identities: {pairs[:8]}")


def _per_plate(series: pd.Series, plates: Sequence[int]) -> list[int]:
    return [int(v) for v in series.reindex(list(plates), fill_value=0)]


def _ctrl_wells(frame: pd.DataFrame) -> dict[str, list[str]]:
    control = frame[frame["role"] == "ctrl_media"]
    return {str(p): sorted(g["well"]) for p, g in control.groupby("plate")}


def _id_problems(conditions: set[str], n: int) -> list[str]:
    """The designed conditions must be exactly MPOB_001 .. MPOB_n (matrix rows 1 .. n)."""
    expected = set(_condition_ids(n))
    missing, extra = sorted(expected - conditions), sorted(conditions - expected)
    return [f"designed conditions missing {missing}, unexpected {extra}"] if missing or extra else []


def check_round1_layout(plates: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """c08 round 1: three plates of 96 distinct wells; 23 conditions x 4 wells and 4 ctrl_media."""
    frame = _layout_frame(plates)
    other = sorted(set(frame.loc[frame["role"] == "other", "condition"]))
    if other:
        raise CheckFailed(f"round-1 plates hold conditions that are neither designed nor ctrl_media: {other}")
    _split_and_duplicates(frame)
    seen = sorted(int(p) for p in set(frame["plate"]))
    designed = frame[frame["role"] == "designed"]
    wells = _per_plate(frame.groupby("plate").size(), R1_PLATES)
    per_plate = _per_plate(designed.groupby("plate")["condition"].nunique(), R1_PLATES)
    ctrl = _per_plate(frame[frame["role"] == "ctrl_media"].groupby("plate").size(), R1_PLATES)
    counts = designed.groupby("condition").size()
    uneven = sorted(str(c) for c in counts[counts != WELLS_PER_CONDITION].index)
    problems = _id_problems(set(counts.index), R1_DESIGNED_PER_PLATE * len(R1_PLATES))
    if seen != list(R1_PLATES):
        problems.append(f"plates {seen}, expected {list(R1_PLATES)}")
    if wells != [R1_WELLS_PER_PLATE] * len(R1_PLATES):
        problems.append(f"wells per plate {wells}, expected {R1_WELLS_PER_PLATE}")
    if per_plate != [R1_DESIGNED_PER_PLATE] * len(R1_PLATES):
        problems.append(f"designed conditions per plate {per_plate}, expected {R1_DESIGNED_PER_PLATE}")
    if ctrl != [R1_CTRL_PER_PLATE] * len(R1_PLATES):
        problems.append(f"ctrl_media wells per plate {ctrl}, expected {R1_CTRL_PER_PLATE}")
    if uneven:
        problems.append(f"conditions without exactly {WELLS_PER_CONDITION} wells: {uneven}")
    if problems:
        raise CheckFailed("round-1 layout: " + "; ".join(problems))
    observed = {"plates": seen, "wells_per_plate": wells, "designed_per_plate": per_plate,
                "ctrl_media_wells_per_plate": ctrl, "ctrl_media_wells": _ctrl_wells(frame),
                "designed_conditions": int(counts.size)}
    layout = frame[["plate", "well", "condition", "replicate", "role"]].reset_index(drop=True)
    return layout, observed


def check_round2_layout(assignment: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """c08 round 2: 340 rows, no duplicate well, 48 Nd standards excluded, 292 culture wells."""
    frame = _layout_frame(assignment)
    _split_and_duplicates(frame)
    culture = frame["condition"].str.match(CULTURE).to_numpy(bool)
    standards = frame[~culture]
    kept = frame[culture]
    designed = kept[kept["role"] == "designed"]
    seen = sorted(int(p) for p in set(kept["plate"]))
    per_plate_culture = _per_plate(kept.groupby("plate").size(), R2_PLATES)
    per_plate_designed = _per_plate(designed.groupby("plate")["condition"].nunique(), R2_PLATES)
    counts = designed.groupby("condition").size()
    uneven = sorted(str(c) for c in counts[counts != WELLS_PER_CONDITION].index)
    problems = _id_problems(set(counts.index), sum(R2_DESIGNED_PER_PLATE))
    if len(frame) != R2_ROWS:
        problems.append(f"{len(frame)} rows, expected {R2_ROWS}")
    if len(standards) != R2_STANDARDS:
        problems.append(f"{len(standards)} rows outside MPOB_*/ctrl_media, expected {R2_STANDARDS} Nd standards")
    if seen != list(R2_PLATES):
        problems.append(f"culture plates {seen}, expected {list(R2_PLATES)}")
    if per_plate_culture != list(R2_CULTURE_PER_PLATE):
        problems.append(f"culture wells per plate {per_plate_culture}, expected {list(R2_CULTURE_PER_PLATE)}")
    if per_plate_designed != list(R2_DESIGNED_PER_PLATE):
        problems.append(f"designed conditions per plate {per_plate_designed}, "
                        f"expected {list(R2_DESIGNED_PER_PLATE)}")
    if uneven:
        problems.append(f"conditions without exactly {WELLS_PER_CONDITION} wells: {uneven}")
    if problems:
        raise CheckFailed("round-2 layout: " + "; ".join(problems))
    observed = {
        "rows": int(len(frame)), "standards_excluded": int(len(standards)),
        "standards_per_plate": _per_plate(standards.groupby("plate").size(), R2_PLATES),
        "standard_rows": sorted({w[0] for w in standards["well"]}),
        "culture_wells_per_plate": per_plate_culture, "designed_per_plate": per_plate_designed,
        "ctrl_media_wells_per_plate": _per_plate(kept[kept["role"] == "ctrl_media"].groupby("plate").size(), R2_PLATES),
        "ctrl_media_wells": _ctrl_wells(kept), "designed_conditions": int(counts.size),
    }
    layout = kept[["plate", "well", "condition", "replicate", "role"]].reset_index(drop=True)
    return layout, observed


def _replicate_label(value: Any) -> str:
    text = str(value).strip()
    try:
        number = float(text)
    except ValueError:
        return text
    return str(int(number)) if number.is_integer() else text


def _layout_keys(plates: Sequence[Any], wells: Sequence[Any], conditions: Sequence[Any],
                 replicates: Sequence[Any]) -> list[tuple[int, str, str, str]]:
    return sorted(
        (int(p), de.normalise_well(str(w)), str(c).strip(), _replicate_label(r))
        for p, w, c, r in zip(plates, wells, conditions, replicates)
    )


def compare_590(layout: pd.DataFrame, per_well: pd.DataFrame) -> dict[str, Any]:
    """The informational cross-check: culture wells against the 590 nm table's layout."""
    left = _layout_keys(layout["plate"], layout["well"], layout["condition"], layout["replicate"])
    right = _layout_keys(per_well["Plate"], per_well["Well"], per_well["Condition_ID"], per_well["Replicate"])
    return {"equal": left == right, "rows_layout": len(left), "rows_590": len(right),
            "only_in_layout": len(set(left) - set(right)), "only_in_590": len(set(right) - set(left))}


def check_ctrl_media(plates: pd.DataFrame, rollup: pd.DataFrame, recipe: Mapping[str, float]) -> dict[str, Any]:
    """c09: ctrl_media rows equal recipe_mM, the plates exactly and the rollup within its half unit."""
    expected = np.array([float(recipe[f]) for f in de.FACTORS])
    control = plates[plates["Condition_ID"].astype(str) == de.CONTROL]
    if control.empty:
        raise CheckFailed("the round-1 plates hold no ctrl_media row")
    differing = int((~(control[list(de.POOL_COLUMNS)].to_numpy(float) == expected).all(axis=1)).sum())
    if differing:
        raise CheckFailed(f"{differing} ctrl_media plate rows differ from recipe_mM {expected.tolist()}")
    rows = rollup[rollup["condition"].astype(str) == de.CONTROL]
    if len(rows) != 1:
        raise CheckFailed(f"the rollup holds {len(rows)} ctrl_media rows, expected 1")
    tokens: dict[str, dict[str, Any]] = {}
    for factor, column in zip(de.FACTORS, R2_LEVEL_COLUMNS):
        token = str(rows.iloc[0][column])
        ok, difference, half = de.within_half_unit(token, repr(float(recipe[factor])))
        tokens[factor] = {"token": token, "difference": str(difference), "half_unit": str(half), "ok": ok}
    bad = [f for f, t in tokens.items() if not t["ok"]]
    if bad:
        raise CheckFailed(f"the rollup's ctrl_media levels differ from recipe_mM beyond the half unit for {bad}")
    n_reps = str(rows.iloc[0]["n_reps"]) if "n_reps" in rows.columns else None
    return {"recipe_mM": {f: float(recipe[f]) for f in de.FACTORS}, "plate_rows": int(len(control)),
            "rollup": tokens, "rollup_n_reps": n_reps}


def check_regeneration(design: str, archived: np.ndarray, regenerated: np.ndarray, matrix: np.ndarray, *,
                       pool_rtol: float, membership_rtol: float) -> dict[str, Any]:
    """regeneration.gate: archived row order and values, and every matrix row a pool member."""
    identity = de.pool_identity(archived, regenerated, pool_rtol)
    if not identity["ok"]:
        raise CheckFailed(f"{design}: the archived pool differs from the regenerated pool in row order "
                          f"or values beyond rtol {pool_rtol}", identity)
    membership = de.pool_membership(matrix, regenerated, membership_rtol)
    if not membership["ok"]:
        raise CheckFailed(f"{design}: matrix rows {membership['rows_without_a_member']} are not pool "
                          f"members within rtol {membership_rtol}",
                          {"rows_without_a_member": membership["rows_without_a_member"]})
    return {"pool": identity, "membership": membership}


# --- running the checks ----------------------------------------------------------------------------------


class Recorder:
    """Runs the checks in order, records each with its observed values and stops on failure."""

    def __init__(self, root: Path, stage: str, path: Path | None) -> None:
        self.root, self.stage, self.path = root, stage, path
        self.results: dict[str, dict[str, Any]] = {}

    def record(self, name: str, passed: bool, observed: Any, reason: str = "") -> None:
        entry: dict[str, Any] = {"passed": bool(passed), "observed": observed}
        if reason:
            entry["reason"] = reason
        self.results[name] = entry
        if self.path is not None:
            write_json(self.path, self.results, sort_keys=False)

    def fail(self, name: str, err: Exception) -> NoReturn:
        stopped_at = getattr(err, "check", None) or name
        if stopped_at != name:
            self.record(name, False, None, reason=f"stopped by {stopped_at}: {err}")
        self.record(stopped_at, False, getattr(err, "observed", None), reason=str(err))
        append_deviation(self.root, self.stage, "gate_failure", stopped_at, reason=str(err))
        raise SystemExit(f"Refusing to continue: {stopped_at} failed: {err}") from err

    def run(self, name: str, check: Callable[[], tuple[Any, T]]) -> T:
        try:
            observed, value = check()
        except (CheckFailed, ValueError, KeyError, OSError, tarfile.TarError) as err:
            self.fail(name, err)
        self.record(name, True, observed)
        return value


@dataclass
class Checked:
    """What the checks verified and every later step reads."""

    plan: dict[str, Any]
    plan_bytes: bytes
    head: str
    inputs: InputSet
    bounds: dict[str, tuple[np.ndarray, np.ndarray]]
    matrices: dict[str, np.ndarray]
    pools: dict[str, np.ndarray]
    regeneration: dict[str, Any]
    layouts: dict[str, pd.DataFrame]
    reproduction: dict[str, Any]
    gate_run: dict[str, Any]

    @property
    def settings(self) -> dict[str, Any]:
        settings: dict[str, Any] = self.plan["settings"]
        return settings


def _write_root_plan(root: Path, payload: bytes, pin: str) -> None:
    folder = root / "plan"
    copy = folder / Path(de.PLAN_RELPATH).name
    if copy.exists():
        if sha256_file(copy) != pin:
            raise CheckFailed(f"the root's plan copy {copy} does not match the pinned plan")
        return
    folder.mkdir(parents=True, exist_ok=True)
    copy.write_bytes(payload)
    write_json(folder / "plan_sha256.json", {"path": de.PLAN_RELPATH, "sha256": sha256_bytes(payload)})


def _write_root_inputs(root: Path, stage: str, manifest: list[dict[str, Any]]) -> None:
    path = root / "inputs_manifest.json"
    text = json.dumps(manifest, indent=2, sort_keys=True, default=_jsonable) + "\n"
    if not path.exists():
        path.write_text(text)
    elif path.read_text() != text:
        append_deviation(root, stage, "deviation", "this stage's inputs differ from the root inputs_manifest.json",
                         reason="the root manifest is written once and never overwritten; this stage's "
                                "observed hashes are in its checks.json", evidence={"inputs": manifest})


def _plan_observed(ctx: Context, payload: bytes, amendments: dict[str, Any] | None) -> dict[str, Any]:
    """What c01 observed: the plan's path, sha256 and pin, and the amendments' pin and presence."""
    return {"path": de.PLAN_RELPATH, "sha256": sha256_bytes(payload), "pin": ctx.plan_pin,
            "amendments": {"path": de.AMENDMENTS_RELPATH, "pin": ctx.amendments_pin,
                           "present": amendments is not None}}


def _inputs_observed(found: InputSet) -> dict[str, Any]:
    """What c03 observed: each input's expected and observed sha256."""
    rows = [{"key": r["key"], "member": r["member"], "expected_sha256": r["expected_sha256"],
             "observed_sha256": r["observed_sha256"], "ok": r["expected_sha256"] == r["observed_sha256"]}
            for r in found.manifest]
    return {"inputs": rows, "r2_per_well_590_layout": found.per_well_590}


def run_checks(ctx: Context, recorder: Recorder, root: Path, stage: str) -> Checked:
    """c01-c11 in the plan's order; a failure stops the run (c11 only disables the sweep)."""
    if ctx.data_root is None:
        raise SystemExit(f"Refusing to run {stage}: --data-root is required")
    data_root = Path(ctx.data_root)

    def c01() -> tuple[dict[str, Any], tuple[dict[str, Any], bytes]]:
        plan, payload = load_plan(ctx.repo, ctx.plan_pin)
        amendments = check_amendments(ctx.repo, ctx.amendments_pin)
        settings = plan["settings"]
        if settings["tsv_float_format"] != TSV_FLOAT_FORMAT or settings["csv_float_precision"] != "round_trip":
            raise CheckFailed("the plan's table formats differ from the runner's")
        if int(settings["n_points"]) != ctx.optimiser.n_points:
            raise CheckFailed(f"settings.n_points {settings['n_points']} != the optimiser's {ctx.optimiser.n_points}")
        _write_root_plan(root, payload, ctx.plan_pin)
        return _plan_observed(ctx, payload, amendments), (plan, payload)

    plan, payload = recorder.run("c01_plan", c01)
    settings: dict[str, Any] = plan["settings"]
    spec: dict[str, Any] = plan["inputs"]

    def c02() -> tuple[dict[str, Any], str]:
        observed = check_tree(ctx.repo, ctx.src_root)
        return observed, str(observed["head"])

    head = recorder.run("c02_tree", c02)

    def c03() -> tuple[dict[str, Any], InputSet]:
        found = verify_inputs(data_root, plan)
        return _inputs_observed(found), found

    inputs = recorder.run("c03_hashes", c03)
    _write_root_inputs(root, stage, inputs.manifest)
    if inputs.per_well_590 != "verified":
        append_deviation(root, stage, "deviation", "r2_per_well_590_layout cross-check skipped",
                         reason=f"the informational layout table is {inputs.per_well_590}; it never stops the run",
                         evidence={"status": inputs.per_well_590})
    recorder.run("c04_archive_members", lambda: (
        {"members_read": inputs.members, "only_named_members": True, "extracted_to_disk": False}, None))

    def c05() -> tuple[dict[str, Any], dict[str, Any]]:
        observed: dict[str, Any] = {}
        loaded: dict[str, Any] = {"matrices": {}, "tokens": {}, "pools": {}, "bounds": {}}
        for design in de.DESIGNS:
            factors = [{k: item[k] for k in ("name", "min", "max", "unit")}
                       for item in json.loads(inputs.payloads[FACTOR_KEYS[design]])]
            names = [str(f["name"]) for f in factors]
            check_factor_order(names, de.FACTORS)
            key = MATRIX_KEYS[design]
            values, tokens = read_design_matrix(inputs.payloads[key], spec[key]["sha256"], names)
            pool_spec = spec[POOL_KEYS[design]]
            pool_payload = inputs.payloads[POOL_KEYS[design]]
            pool_header = [str(c) for c in pd.read_csv(io.BytesIO(pool_payload), nrows=0).columns]
            check_factor_order(pool_header, pool_spec["columns_read"])
            loaded["pools"][design] = read_table(pool_payload, pool_spec["columns_read"]).to_numpy(float)
            loaded["matrices"][design], loaded["tokens"][design] = values, tokens
            lo = np.array([float(f["min"]) for f in factors])
            hi = np.array([float(f["max"]) for f in factors])
            loaded["bounds"][design] = (lo, hi)
            observed[design] = {"factors_json": names, "matrix_header": names, "pool_header": pool_header,
                                "bounds_mM": {n: [float(a), float(b)] for n, a, b in zip(names, lo, hi)},
                                "units": [str(f["unit"]) for f in factors]}
        declared = spec["v10_factors"].get("declared_bounds_mM", {})
        observed["v10"]["matches_declared_bounds_mM"] = all(
            [float(v) for v in declared.get(f, [])] == observed["v10"]["bounds_mM"][f] for f in de.FACTORS)
        return observed, loaded

    loaded = recorder.run("c05_factor_order", c05)
    n_points = int(settings["n_points"])

    def c06() -> tuple[dict[str, Any], None]:
        observed: dict[str, Any] = {}
        for design, values in loaded["matrices"].items():
            observed[design] = {"shape": list(values.shape), "finite": bool(np.isfinite(values).all()),
                                "strictly_positive": bool((values > 0).all())}
            if values.shape != (n_points, len(de.FACTORS)) or not all(list(observed[design].values())[1:]):
                raise CheckFailed(f"{design}: the matrix must hold {n_points} x {len(de.FACTORS)} finite, "
                                  f"strictly positive values; observed {observed[design]}", observed)
        return observed, None

    recorder.run("c06_matrix_shape", c06)

    def c07() -> tuple[dict[str, Any], tuple[pd.DataFrame, pd.DataFrame]]:
        columns = spec["r1_plate1"]["columns_read"]
        if any(spec[k]["columns_read"] != columns for k in R1_PLATE_KEYS.values()):
            raise CheckFailed("the three round-1 plates must share columns_read")
        plates = load_round1_plates({p: inputs.payloads[k] for p, k in R1_PLATE_KEYS.items()}, columns)
        rollup = load_round2_rollup(inputs.payloads["r2_condition_rollup"], spec["r2_condition_rollup"]["columns_read"])
        round1 = check_round1_levels(plates, loaded["matrices"]["v10"], float(settings["round1_level_rtol"]))
        round2 = check_round2_levels(rollup, loaded["tokens"]["matrix_20260129"])
        return {"round1": round1, "round2": round2}, (plates, rollup)

    plates, rollup = recorder.run("c07_executed_levels", c07)

    def c08() -> tuple[dict[str, Any], dict[str, Any]]:
        layout1, observed1 = check_round1_layout(plates)
        assignment = load_round2_assignment(inputs.payloads["r2_well_assignment"],
                                            spec["r2_well_assignment"]["columns_read"])
        layout2, observed2 = check_round2_layout(assignment)
        if inputs.per_well_590 == "verified":
            per_well = load_round2_590(inputs.payloads["r2_per_well_590_layout"],
                                       spec["r2_per_well_590_layout"]["columns_read"])
            cross: dict[str, Any] = {"status": "compared", **compare_590(layout2, per_well)}
        else:
            cross = {"status": f"skipped ({inputs.per_well_590})", "equal": None}
        observed2["per_well_590_crosscheck"] = cross
        return {"round1": observed1, "round2": observed2}, {"round1": layout1, "round2": layout2, "cross": cross}

    layouts = recorder.run("c08_layouts", c08)
    if layouts["cross"].get("equal") is False:
        append_deviation(root, stage, "deviation",
                         "r2_per_well_590_layout differs from r2_well_assignment's culture wells",
                         reason="informational cross-check recorded as failed; it never stops the run",
                         evidence=layouts["cross"])
    recorder.run("c09_ctrl_media",
                 lambda: (check_ctrl_media(plates, rollup, spec["ctrl_media"]["recipe_mM"]), None))

    def c10() -> tuple[dict[str, Any], tuple[dict[str, np.ndarray], dict[str, Any]]]:
        gate_rtol = min(float(settings["membership_rtol"]), de.MEMBERSHIP_GATE_RTOL)
        pools: dict[str, np.ndarray] = {}
        report: dict[str, Any] = {}
        observed: dict[str, Any] = {}
        reference = plan["regeneration"]["observed"]["regenerated_pool_sha256_float64_le"]
        for design in de.DESIGNS:
            lo, hi = loaded["bounds"][design]
            raw, pool, filter_stats = de.regenerate_pool(list(zip(lo.tolist(), hi.tolist())), ctx.optimiser)
            gate = check_regeneration(design, loaded["pools"][design], pool, loaded["matrices"][design],
                                      pool_rtol=float(settings["pool_rtol"]), membership_rtol=gate_rtol)
            pools[design] = pool
            digest = de.float64_sha256(pool)
            report[design] = {
                "call": {"n_candidates": ctx.optimiser.n_points * ctx.optimiser.multiplier,
                         "seed": ctx.optimiser.pool_seed, "bounds_mM": [[float(a), float(b)] for a, b in zip(lo, hi)]},
                "raw_points": int(len(raw)), "feasible": int(len(pool)),
                "removed_per_constraint": {k: int(v["filtered"]) for k, v in filter_stats["constraints"].items()},
                "archived_rows": int(len(loaded["pools"][design])), "pool_vs_archived": gate["pool"],
                "membership": {**gate["membership"], "settings_membership_rtol": float(settings["membership_rtol"]),
                               "gate_text_rtol": de.MEMBERSHIP_GATE_RTOL},
                "regenerated_pool_sha256_float64_le": digest,
                "plan_reference_sha256_float64_le": reference.get(design),
                "matches_plan_reference": digest == reference.get(design),
            }
            observed[design] = {"raw_points": int(len(raw)), "feasible": int(len(pool)),
                                "pool_max_relative_difference": gate["pool"]["max_relative_difference"],
                                "rows_with_a_member": int(sum(h >= 1 for h in gate["membership"]["hits"])),
                                "membership_rtol": gate_rtol}
        return observed, (pools, report)

    pools, regeneration = recorder.run("c10_regeneration", c10)

    started = time.perf_counter()
    result = de.sweep_call(pools["v10"], REPRODUCTION_SEED, ctx.optimiser)
    wall = time.perf_counter() - started
    rtol = float(settings["reproduction_rtol"])
    rows = de.rows_match(result["design"], loaded["matrices"]["v10"], rtol)
    recorded = float(ctx.recorded["v10"])
    relative = abs(float(result["criterion_value"]) - recorded) / abs(recorded)
    passed = bool(rows["ok"] and relative <= rtol)
    reproduction: dict[str, Any] = {
        "seed": REPRODUCTION_SEED, "passed": passed, "rows": rows,
        "criterion": {"value": float(result["criterion_value"]), "recorded": recorded,
                      "relative_difference": relative, "rtol": rtol, "ok": bool(relative <= rtol)},
        "iterations": int(result["n_iterations"]), "converged": bool(result["converged"]), "wall_seconds": wall,
    }
    recorder.record("c11_reproduction", passed, reproduction)
    if not reproduction["passed"]:
        append_deviation(root, stage, "gate_failure", "c11_reproduction",
                         reason="the s = 42 call does not reproduce v10_matrix and its recorded criterion; "
                                "the seed sweep is disabled", evidence=reproduction)
    gate_run = {"seed": REPRODUCTION_SEED, "design": np.asarray(result["design"], float),
                "criterion_raw_mM": float(result["criterion_value"]), "iterations": reproduction["iterations"],
                "converged": reproduction["converged"], "wall_seconds": wall,
                "status": "reproduction_gate_passed" if reproduction["passed"] else "reproduction_gate_failed"}
    return Checked(plan=plan, plan_bytes=payload, head=head, inputs=inputs, bounds=loaded["bounds"],
                   matrices=loaded["matrices"], pools=pools, regeneration=regeneration,
                   layouts={"round1": layouts["round1"], "round2": layouts["round2"]},
                   reproduction=reproduction, gate_run=gate_run)


# --- the canary pass check and the full-run condition ----------------------------------------------------


def expected_canary_files(plan: Mapping[str, Any]) -> list[str]:
    return [str(name) for name in plan["outputs"]["canary_files"]]


def expected_full_files(plan: Mapping[str, Any]) -> list[str]:
    out: list[str] = []
    for name in plan["outputs"]["full_files"]:
        if "<design>" in name:
            out += [name.replace("<design>", d) for d in de.DESIGNS]
        elif "<round>" in name:
            out += [name.replace("<round>", r) for r in de.ROUNDS]
        else:
            out.append(str(name))
    return out


def evaluate_canary(attempt: Path, root: Path, expected: Sequence[str], plan_pin: str, *,
                    owner_decision: bool = False) -> dict[str, Any]:
    """canary.pass for one attempt directory (the c11 alternative needs the owner's record)."""
    manifest = attempt / "outputs_manifest.sha256"
    listed = read_manifest(manifest) if manifest.is_file() else {}
    files: dict[str, dict[str, bool]] = {}
    for relative in expected:
        if relative in ("outputs_manifest.sha256", "canary_check.json"):
            continue
        path = attempt / relative
        exists = path.is_file()
        digest = sha256_file(path) if exists else None
        files[relative] = {"exists": exists, "non_empty": exists and path.stat().st_size > 0,
                           "in_manifest": relative in listed,
                           "sha256_matches": exists and listed.get(relative) == digest}
    files_ok = all(all(result.values()) for result in files.values())
    manifest_ok = manifest.is_file() and manifest.stat().st_size > 0
    root_files = {name: (root / name).is_file() and (root / name).stat().st_size > 0 for name in ROOT_FILES}
    plan_copy = root / "plan" / Path(de.PLAN_RELPATH).name
    plan_copy_ok = plan_copy.is_file() and sha256_file(plan_copy) == plan_pin
    checks_path = attempt / "checks.json"
    checks = json.loads(checks_path.read_text()) if checks_path.is_file() else {}
    c01_c10 = all(checks.get(name, {}).get("passed") is True for name in CHECK_NAMES[:-1])
    c11 = checks.get(CHECK_NAMES[-1], {}).get("passed") is True
    alternative = (not c11) and owner_decision
    passed = bool(files_ok and manifest_ok and all(root_files.values()) and plan_copy_ok and c01_c10
                  and (c11 or alternative))
    return {"passed": passed, "attempt": attempt.name, "files": files, "files_ok": files_ok,
            "manifest_sha256": sha256_file(manifest) if manifest_ok else None, "root_files": root_files,
            "plan_copy_matches_pin": plan_copy_ok, "checks_c01_c10_passed": c01_c10, "c11_passed": c11,
            "owner_decision_without_seed_sweep": owner_decision, "c11_alternative": alternative}


def owner_decision_recorded(root: Path, attempt: int) -> bool:
    """The owner's decision to run without the seed sweep, recorded before the full run."""
    for entry in _deviation_records(root):
        evidence = entry.get("evidence") or {}
        if (entry.get("kind") == "amendment" and entry.get("decided_before_full_run") is True
                and evidence.get("decision") == OWNER_DECISION and evidence.get("canary_attempt") == attempt):
            return True
    return False


def _attempts(root: Path) -> list[tuple[int, Path]]:
    folder = root / "canary"
    if not folder.is_dir():
        return []
    found = []
    for path in folder.iterdir():
        match = re.fullmatch(r"attempt_(\d+)", path.name)
        if match and path.is_dir():
            found.append((int(match.group(1)), path))
    return sorted(found)


def full_run_condition(root: Path, head: str, plan_sha256: str, plan: Mapping[str, Any],
                       plan_pin: str) -> dict[str, Any]:
    """canary.full_run_condition: the latest attempt passed at the same HEAD and plan sha256."""
    attempts = _attempts(root)
    if not attempts:
        raise SystemExit(f"Refusing to run full: no canary attempt under {root}")
    number, attempt = attempts[-1]
    meta_path = attempt / "run_metadata.json"
    if not meta_path.is_file():
        raise SystemExit(f"Refusing to run full: canary attempt {number} did not finish (no run_metadata.json)")
    meta = json.loads(meta_path.read_text())
    if meta.get("code_revision") != head:
        raise SystemExit(f"Refusing to run full: canary attempt {number} ran at HEAD {meta.get('code_revision')}, "
                         f"not {head}")
    if meta.get("plan", {}).get("sha256") != plan_sha256:
        raise SystemExit(f"Refusing to run full: canary attempt {number} ran under another plan sha256")
    decided = owner_decision_recorded(root, number)
    status = evaluate_canary(attempt, root, expected_canary_files(plan), plan_pin, owner_decision=decided)
    check_path = attempt / "canary_check.json"
    recorded = json.loads(check_path.read_text()) if check_path.is_file() else {}
    if recorded.get("manifest_sha256") != status["manifest_sha256"]:
        raise SystemExit(f"Refusing to run full: canary attempt {number}'s canary_check.json does not match "
                         "its manifest")
    if not status["passed"]:
        if status["files_ok"] and status["checks_c01_c10_passed"] and not status["c11_passed"]:
            raise SystemExit(f"Refusing to run full: canary attempt {number} failed c11 and no owner decision "
                             f"to run without the seed sweep is recorded in deviations.jsonl")
        raise SystemExit(f"Refusing to run full: canary attempt {number} did not pass canary.pass")
    return {"attempt": number, "seed_sweep": bool(status["c11_passed"]), "status": status}


# --- the seed sweep (one process per seed) -----------------------------------------------------------------


def _sweep_process(connection: Connection, pool: np.ndarray, seed: int, opt: de.OptimiserSettings) -> None:
    """One seed in its own process; the record or the failure goes back to the parent."""
    try:
        record = de.run_sweep_seed(pool, seed, opt)
    except Exception as err:  # the parent records the failure and reports the shortfall
        connection.send(("failed", f"{type(err).__name__}: {err}"))
    else:
        connection.send(("completed", record))
    finally:
        connection.close()


@dataclass
class SweepOutcome:
    """Completed seeds, failures, seeds the wall-clock cap left unstarted, and timing."""

    results: list[dict[str, Any]]
    failed: list[dict[str, Any]]
    not_started: list[int]
    max_concurrent: int
    elapsed_seconds: float
    workers: int
    cap_seconds: float


def run_sweep(pool: np.ndarray, seeds: Sequence[int], workers: int, cap_seconds: float,
              opt: de.OptimiserSettings, clock: Callable[[], float] = time.monotonic) -> SweepOutcome:
    """Seeds started in ascending order, one spawned process each, at most ``workers`` at once.

    A seed not started when the wall-clock cap is reached is not run; a started seed is never
    truncated.
    """
    context = multiprocessing.get_context("spawn")
    pending = sorted(int(s) for s in seeds)
    running: dict[Connection, tuple[int, Any, float]] = {}
    results: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    max_concurrent, capped = 0, False
    start = clock()
    while pending or running:
        while pending and len(running) < workers and not capped:
            moment = clock()
            if moment - start >= cap_seconds:
                capped = True
                break
            seed = pending.pop(0)
            receiver, sender = context.Pipe(duplex=False)
            process = context.Process(target=_sweep_process, args=(sender, pool, seed, opt),
                                      name=f"design-evaluation-seed-{seed}")
            process.start()
            sender.close()
            running[receiver] = (seed, process, moment - start)
            max_concurrent = max(max_concurrent, len(running))
        if not running:
            break
        for ready in wait_for_connections(list(running)):
            receiver = cast(Connection, ready)
            seed, process, submitted = running.pop(receiver)
            try:
                status, payload = receiver.recv()
            except EOFError:
                status, payload = "failed", f"the process for seed {seed} exited without a result"
            receiver.close()
            process.join()
            if status == "completed":
                results.append({**payload, "submitted_seconds": submitted})
            else:
                print(f"seed {seed}: {payload}", file=sys.stderr)
                failed.append({"seed": seed, "error": payload, "submitted_seconds": submitted,
                               "exitcode": process.exitcode})
    return SweepOutcome(results=sorted(results, key=lambda r: r["seed"]), failed=failed, not_started=pending,
                        max_concurrent=max_concurrent, elapsed_seconds=float(clock() - start),
                        workers=workers, cap_seconds=cap_seconds)


# --- metric outputs ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Scope:
    """What a stage evaluates and at which size."""

    stage: str
    designs: tuple[str, ...]
    rounds: tuple[str, ...]
    baseline_replicates: int
    layout_partitions: int
    sweep_seeds: tuple[int, ...]


def stage_scope(stage: str, settings: Mapping[str, Any]) -> Scope:
    if stage == "canary":
        seeds = tuple(int(s) for s in settings["canary_sweep_seeds"] if int(s) != REPRODUCTION_SEED)
        return Scope("canary", ("v10",), ("round1",), int(settings["canary_baseline_replicates"]),
                     int(settings["canary_layout_null_partitions"]), seeds)
    return Scope("full", de.DESIGNS, de.ROUNDS, int(settings["baseline_replicates"]),
                 int(settings["layout_null_partitions"]), tuple(int(s) for s in settings["sweep_seeds"]))


def _condition_ids(n: int) -> list[str]:
    return [f"MPOB_{k:03d}" for k in range(1, n + 1)]


def metric_specs(checked: Checked, designs: Sequence[str]) -> dict[str, de.MetricSpec]:
    settings = checked.settings
    base = int(checked.plan["seeds"]["base_seed"])
    w = de.sobol_reference(int(settings["reference_set_log2_size"]), de.reference_set_seed(base))
    recipe = checked.plan["inputs"]["ctrl_media"]["recipe_mM"]
    ctrl = np.array([float(recipe[f]) for f in de.FACTORS])
    specs = {}
    for design in designs:
        lo, hi = checked.bounds[design]
        specs[design] = de.MetricSpec(lo=lo, hi=hi, ctrl=ctrl, reference=de.reference_set(w, lo, hi),
                                      bins=tuple(int(b) for b in settings["bins_1d"]),
                                      grid=int(settings["grid_2d"]), epsilon=float(settings["maxpro_epsilon"]))
    return specs


def scalar_value(scalar: pd.DataFrame, scaling: str, metric: str) -> float:
    rows = scalar[(scalar["scaling"] == scaling) & (scalar["metric"] == metric)]
    if len(rows) != 1:
        raise KeyError(f"{scaling}.{metric}")
    return float(rows["value"].iloc[0])


def wide(scalar: pd.DataFrame) -> dict[str, float]:
    """One row of every scalar metric, keyed ``scaling.metric``."""
    return {f"{s}.{m}": float(v) for s, m, v in zip(scalar["scaling"], scalar["metric"], scalar["value"])}


def identity_gate(root: Path, stage: str, checked: Checked, evaluations: Mapping[str, de.DesignEvaluation],
                  recorded: Mapping[str, float]) -> dict[str, dict[str, Any]]:
    """metrics.f for every design; a failed identity check stops before any metric file."""
    settings = checked.settings
    criteria = {}
    for design, evaluation in evaluations.items():
        lo, hi = checked.bounds[design]
        side = {f"{s}.{m}": scalar_value(evaluation.scalar, s, m)
                for s in de.SCALINGS for m in ("maxpro", "maxpro_eps0")}
        criteria[design] = de.criterion_scale(checked.matrices[design], lo, hi, side_by_side=side,
                                              recorded=float(recorded[design]),
                                              epsilon=float(settings["maxpro_epsilon"]),
                                              recorded_rtol=float(settings["recorded_check_rtol"]))
    failed = [d for d, c in criteria.items() if not c["identity_ok"]]
    if failed:
        reason = "; ".join(f"{d}: relative difference {criteria[d]['identity_relative_difference']:.3g}"
                           for d in failed)
        evidence = {d: {k: criteria[d][k] for k in ("identity_lhs", "identity_rhs", "identity_relative_difference",
                                                     "exponent", "range_factor")} for d in failed}
        append_deviation(root, stage, "gate_failure", "metrics.f identity check", reason=reason, evidence=evidence)
        raise SystemExit(f"Refusing to continue: the metrics.f identity check failed ({reason}); "
                         "no metric file was written")
    for design, criterion in criteria.items():
        if not criterion["recorded_ok"]:
            append_deviation(root, stage, "deviation", f"{design}: the raw-mM MaxPro differs from its recorded value",
                             reason=f"|difference| {criterion['recorded_abs_difference']:.3g} exceeds "
                                    f"{settings['recorded_check_rtol']} x recorded; logged, not a stop",
                             evidence={k: criterion[k] for k in ("maxpro_raw_mM", "recorded")})
    return criteria


def _points_table(matrix: np.ndarray, spec: de.MetricSpec, ids: Sequence[str]) -> pd.DataFrame:
    rows = np.vstack([matrix, spec.ctrl[None, :]])
    frame = pd.DataFrame({"condition_id": [*ids, de.CONTROL], "role": ["designed"] * len(ids) + ["ctrl_media"]})
    for scaling, values in (("raw", rows), ("unit", de.scale_unit(rows, spec.lo, spec.hi)),
                            ("log", de.scale_log(rows, spec.lo, spec.hi))):
        for j, factor in enumerate(de.FACTORS):
            frame[f"{scaling}:{factor}"] = values[:, j]
    return frame


def _criterion_table(criterion: Mapping[str, Any]) -> pd.DataFrame:
    rows: list[tuple[str, str, float, Any]] = [
        ("maxpro_raw_mM", "", criterion["maxpro_raw_mM"], ""),
        ("maxpro_raw_mM_eps0", "", criterion["maxpro_raw_mM_eps0"], ""),
    ]
    rows += [(f"side_by_side:{key}", "", value, "") for key, value in criterion["side_by_side"].items()]
    rows += [
        ("recorded", "", criterion["recorded"], ""),
        ("recorded_abs_difference", "", criterion["recorded_abs_difference"], criterion["recorded_ok"]),
        ("identity_exponent", "", criterion["exponent"], ""),
        ("identity_range_factor", "", criterion["range_factor"], ""),
        ("identity_raw_eps0_times_range_factor", "", criterion["identity_lhs"], ""),
        ("identity_unit_maxpro_eps0", "", criterion["identity_rhs"], ""),
        ("identity_relative_difference", "", criterion["identity_relative_difference"], criterion["identity_ok"]),
    ]
    rows += [("eps_dominated_pair_share", f, share, "")
             for f, share in criterion["eps_dominated_pair_share"].items()]
    return pd.DataFrame(rows, columns=["quantity", "factor", "value", "passed"])


def write_design_outputs(directory: Path, design: str, matrix: np.ndarray, spec: de.MetricSpec,
                         evaluation: de.DesignEvaluation, criterion: Mapping[str, Any]) -> None:
    """The nine designs/<design>/ tables (metrics a-f)."""
    ids = _condition_ids(len(matrix))
    out = directory / "designs" / design
    write_tsv(_points_table(matrix, spec, ids), out / "points.tsv")
    table, counts = de.bounds_constraints(matrix, spec.lo, spec.hi, ids)
    write_tsv(table, out / "bounds_constraints.tsv")
    violations = pd.DataFrame([{"scaling": "raw", "metric": f"violations:{k}", "value": float(v),
                                "direction": "zero_expected", "detail": ""}
                               for k, v in counts.items() if k != "rows"])
    metrics = pd.concat([violations, evaluation.scalar], ignore_index=True)
    metrics.insert(0, "design", design)
    write_tsv(metrics, out / "metrics_scalar.tsv")
    write_tsv(evaluation.projections_1d, out / "projections_1d.tsv")
    write_tsv(evaluation.projections_2d, out / "projections_2d.tsv")
    write_tsv(evaluation.estimability, out / "estimability.tsv")
    write_tsv(evaluation.vif, out / "vif.tsv")
    write_tsv(evaluation.ctrl_media, out / "ctrl_media_coverage.tsv")
    write_tsv(_criterion_table(criterion), out / "criterion_scale.tsv")


def run_baselines(design: str, spec: de.MetricSpec, pool: np.ndarray, plan: Mapping[str, Any],
                  replicates: int) -> dict[str, pd.DataFrame]:
    """Every baseline type's replicates b = 0 .. B - 1 with every scalar metric of b-e."""
    seeds = plan["seeds"]
    settings = plan["settings"]
    base = int(seeds["base_seed"])
    out = {}
    for kind in de.BASELINES:
        rows = []
        for b in range(replicates):
            seed = de.baseline_seed(base, int(seeds["design_index"][design]), int(seeds["baseline_index"][kind]), b)
            draw = de.draw_baseline(kind, spec.lo, spec.hi, int(settings["n_points"]), seed,
                                    pool=pool if kind == "pool_subset" else None,
                                    first_block=int(settings["sobol_first_block"]))
            rows.append({"b": b, "seed": seed, "n_drawn": draw.n_drawn, "n_generated": draw.n_generated,
                         **wide(de.evaluate_design(draw.x, spec).scalar)})
        out[kind] = pd.DataFrame(rows)
    return out


def baseline_percentiles(design: str, evaluation: de.DesignEvaluation,
                         baselines: Mapping[str, pd.DataFrame]) -> list[dict[str, Any]]:
    rows = []
    scalar = evaluation.scalar
    for kind, frame in baselines.items():
        for scaling, metric, real, direction in zip(scalar["scaling"], scalar["metric"], scalar["value"],
                                                    scalar["direction"]):
            p = de.percentile(real, frame[f"{scaling}.{metric}"].to_numpy(float), direction)
            rows.append({"design": design, "baseline": kind, "metric": metric, "scaling": scaling,
                         "direction": direction, "real": float(real), "B_eff": p["B_eff"], "n_nan": p["n_nan"],
                         "n_inf": p["n_inf"], "median": p["median"], "q025": p["q025"], "q975": p["q975"],
                         "pct_asc": p["pct_asc"], "share_beaten": p["share_beaten"]})
    return rows


def run_layout(round_name: str, layout: pd.DataFrame, matrix: np.ndarray, spec: de.MetricSpec,
               plan: Mapping[str, Any], partitions: int) -> tuple[dict[str, pd.DataFrame], dict[str, float]]:
    """metrics.g for one round: membership, plate-factor association, edge wells and the null."""
    ids = _condition_ids(len(matrix))
    designed = layout[layout["role"] == "designed"]
    plate_of = designed.groupby("condition")["plate"].first()
    labels = plate_of.loc[ids].to_numpy(int)
    plates = sorted(int(p) for p in set(labels))
    if plates != list(range(1, len(plates) + 1)):
        raise CheckFailed(f"{round_name}: plates must be numbered 1..P, found {plates}")
    sizes = [int((labels == p).sum()) for p in plates]
    unit, log = de.scale_unit(matrix, spec.lo, spec.hi), de.scale_log(matrix, spec.lo, spec.hi)
    observed = de.partition_objectives(unit, log, matrix, labels, spec.epsilon)
    seed = de.layout_null_seed(int(plan["seeds"]["base_seed"]), de.ROUND_INDEX[round_name])
    null = de.layout_null(unit, log, matrix, sizes, seed, partitions, spec.epsilon)
    levels = pd.DataFrame(matrix, columns=list(de.FACTORS), index=ids)
    tables = {
        "plate_membership": de.plate_membership(layout),
        "plate_factor_kw": de.plate_factor_kw(matrix, labels, null),
        "edge_wells": de.edge_well_summary(layout, levels),
        "partition_null": null,
        "partition_summary": de.partition_summary(observed, null),
    }
    return tables, observed


# --- plots (matplotlib, headless) -------------------------------------------------------------------------------


def _pyplot() -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def plot_projections(path: Path, s: np.ndarray, title: str) -> None:
    plt = _pyplot()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(3, 5, figsize=(16, 9.5))
    ticks = np.linspace(0, 1, 9)
    for ax, (a, b) in zip(axes.ravel(), de.PAIRS):
        ax.scatter(s[:, a], s[:, b], s=9, color="#1f77b4")
        ax.set_xticks(ticks)
        ax.set_yticks(ticks)
        ax.grid(True, lw=0.4, color="0.85")
        ax.tick_params(labelbottom=False, labelleft=False, length=0)
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.02)
        ax.set_xlabel(de.FACTORS[a], fontsize=8)
        ax.set_ylabel(de.FACTORS[b], fontsize=8)
    fig.suptitle(f"{title} (8 x 8 grid of the 2-D projections; each design scaled by its own box)")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_baseline_percentiles(path: Path, frame: pd.DataFrame, design: str) -> None:
    plt = _pyplot()
    path.parent.mkdir(parents=True, exist_ok=True)
    headline = list(de.HEADLINE_METRICS)
    ypos = np.arange(len(headline))[::-1].astype(float)
    fig, axes = plt.subplots(1, 2, figsize=(13, 6), sharey=True)
    for ax, scaling in zip(axes, de.SCALINGS):
        for k, kind in enumerate(de.BASELINES):
            sub = frame[(frame["scaling"] == scaling) & (frame["baseline"] == kind)].set_index("metric")
            values = [float(sub["pct_asc"].get(m, np.nan)) for m in headline]
            ax.plot(values, ypos + (k - 1.5) * 0.15, "o", ms=5, label=kind)
        ax.axvline(50, color="grey", lw=0.8, ls="--")
        ax.set_xlim(-2, 102)
        ax.set_xlabel("pct_asc of the executed design among its baseline (descriptive)")
        ax.set_title(f"{design}, {scaling} scale")
    axes[0].set_yticks(ypos)
    axes[0].set_yticklabels(headline, fontsize=8)
    axes[1].legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_partition_null(path: Path, null: pd.DataFrame, summary: pd.DataFrame, round_name: str) -> None:
    plt = _pyplot()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    rows = summary.set_index("objective")
    for ax, objective in zip(axes, de.LAYOUT_OBJECTIVES):
        values = null[objective].to_numpy(float)
        finite = values[np.isfinite(values)]
        if finite.size:
            ax.hist(finite, bins=min(40, max(5, finite.size // 5)), color="#9ecae1")
        ax.axvline(float(rows.loc[objective, "observed"]), color="red", lw=1.2, label="executed plates")
        ax.set_xlabel(objective)
        ax.set_ylabel("random partitions")
        ax.set_title(f"{round_name}: {objective} (pct_asc {float(rows.loc[objective, 'pct_asc']):.1f})")
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_seed_sweep(path: Path, metrics: pd.DataFrame, percentiles: pd.DataFrame, v10_criterion: float,
                    k_run: int) -> None:
    plt = _pyplot()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    if k_run == 0:
        for ax in axes:
            ax.text(0.5, 0.5, "seed sweep not run", ha="center", va="center")
            ax.set_axis_off()
    else:
        axes[0].hist(metrics["criterion_raw_mM"].to_numpy(float), bins=max(5, k_run // 3), color="#9ecae1")
        axes[0].axvline(v10_criterion, color="red", lw=1.2, label="v10 (s = 42)")
        axes[0].set_xlabel("raw-mM criterion of each sweep design (the optimiser's objective)")
        axes[0].set_ylabel("seeds")
        axes[0].legend(fontsize=8)
        headline = list(de.HEADLINE_METRICS)
        ypos = np.arange(len(headline))[::-1].astype(float)
        for k, scaling in enumerate(de.SCALINGS):
            sub = percentiles[percentiles["scaling"] == scaling].set_index("metric")
            values = [float(sub["pct_asc"].get(m, np.nan)) for m in headline]
            axes[1].plot(values, ypos + (k - 0.5) * 0.2, "o", ms=5, label=scaling)
        axes[1].axvline(50, color="grey", lw=0.8, ls="--")
        axes[1].set_xlim(-2, 102)
        axes[1].set_yticks(ypos)
        axes[1].set_yticklabels(headline, fontsize=8)
        axes[1].set_xlabel(f"pct_asc of v10 among the K_run = {k_run} sweep designs")
        axes[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


# --- the seed sweep outputs ---------------------------------------------------------------------------------


def _run_row(design: str, seed: int, status: str, record: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if record is None:
        return {"design": design, "seed": seed, "status": status, "iterations": np.nan, "converged": "",
                "criterion_raw_mM": np.nan, "wall_seconds": np.nan}
    return {"design": design, "seed": seed, "status": status, "iterations": int(record["iterations"]),
            "converged": bool(record["converged"]), "criterion_raw_mM": float(record["criterion_raw_mM"]),
            "wall_seconds": float(record["wall_seconds"])}


def _design_rows(seed: int, design: np.ndarray) -> list[dict[str, Any]]:
    return [{"seed": seed, "row": r + 1, **{f: float(v) for f, v in zip(de.FACTORS, row)}}
            for r, row in enumerate(np.asarray(design, float))]


def sweep_percentiles(evaluation: de.DesignEvaluation, gate_criterion: float, metrics: pd.DataFrame) -> pd.DataFrame:
    """v10's percentile among the completed sweep designs per metric, with rank and Wilson interval."""
    k_run = len(metrics)
    entries = [("raw", "criterion_raw_mM", gate_criterion, "lower")]
    entries += list(zip(evaluation.scalar["scaling"], evaluation.scalar["metric"], evaluation.scalar["value"],
                        evaluation.scalar["direction"]))
    rows = []
    for scaling, metric, value, direction in entries:
        column = "criterion_raw_mM" if metric == "criterion_raw_mM" else f"{scaling}.{metric}"
        reference = metrics[column].to_numpy(float) if k_run else np.array([], float)
        p = de.percentile(float(value), reference, direction)
        share = p["share_beaten"]
        low, high = de.wilson_interval(share, p["B_eff"]) if not math.isnan(share) else (np.nan, np.nan)
        rows.append({"metric": metric, "scaling": scaling, "direction": direction, "v10": float(value),
                     "K_run": k_run, "median": p["median"], "q025": p["q025"], "q975": p["q975"],
                     "pct_asc": p["pct_asc"], "share_beaten": share,
                     "rank_r": share * p["B_eff"] if not math.isnan(share) else np.nan,
                     "wilson_low": low, "wilson_high": high})
    return pd.DataFrame(rows, columns=SWEEP_PERCENTILE_COLUMNS)


def write_seed_sweep(root: Path, directory: Path, stage: str, ctx: Context, checked: Checked, scope: Scope,
                     spec: de.MetricSpec, evaluation: de.DesignEvaluation, sweep_enabled: bool,
                     informational: tuple[dict[str, Any], dict[str, Any]] | None,
                     canary_timing: float | None) -> dict[str, Any]:
    """seed_sweep/: the reproduction record, every optimiser run, its designs and metrics."""
    out = directory / "seed_sweep"
    settings = checked.settings
    gate = checked.gate_run
    reproduction: dict[str, Any] = {"v10": {**checked.reproduction, "gates": "c11_reproduction"}}
    runs = [_run_row("v10", REPRODUCTION_SEED, gate["status"], gate)]
    designs = _design_rows(REPRODUCTION_SEED, gate["design"])
    metric_rows = [{"seed": REPRODUCTION_SEED, "criterion_raw_mM": gate["criterion_raw_mM"],
                    **wide(de.evaluate_design(gate["design"], spec).scalar)}]
    sweep_rows: list[dict[str, Any]] = []
    outcome: SweepOutcome | None = None
    if sweep_enabled and scope.sweep_seeds:
        outcome = run_sweep(checked.pools["v10"], scope.sweep_seeds, workers=int(settings["sweep_max_workers"]),
                            cap_seconds=float(settings["sweep_wall_clock_cap_hours"]) * 3600.0, opt=ctx.optimiser)
        for record in outcome.results:
            sweep_rows.append(_run_row("v10", int(record["seed"]), "completed", record))
            designs += _design_rows(int(record["seed"]), record["design"])
            metric_rows.append({"seed": int(record["seed"]), "criterion_raw_mM": float(record["criterion_raw_mM"]),
                                **wide(de.evaluate_design(record["design"], spec).scalar)})
        sweep_rows += [_run_row("v10", int(f["seed"]), "failed") for f in outcome.failed]
        sweep_rows += [_run_row("v10", s, "not_started_wall_clock_cap") for s in outcome.not_started]
    else:
        sweep_rows += [_run_row("v10", s, "not_run_sweep_disabled") for s in scope.sweep_seeds]
    runs += sorted(sweep_rows, key=lambda r: r["seed"])
    if informational is not None:
        info, record = informational
        reproduction["matrix_20260129"] = info
        runs.append(_run_row("matrix_20260129", REPRODUCTION_SEED, "reproduction_informational", record))
    write_json(out / "reproduction.json", reproduction)
    write_tsv(pd.DataFrame(runs, columns=RUNS_COLUMNS), out / "runs.tsv")
    write_tsv(pd.DataFrame(designs), out / "designs.tsv")
    metrics = pd.DataFrame(metric_rows)
    write_tsv(metrics, out / "metrics.tsv")
    completed = sorted(int(r["seed"]) for r in (outcome.results if outcome else []))
    k = len(scope.sweep_seeds)
    info_out: dict[str, Any] = {"K": k, "K_run": len(completed), "sweep_run": outcome is not None,
                                "completed": completed,
                                "failed": [] if outcome is None else outcome.failed,
                                "not_started": [] if outcome is None else outcome.not_started}
    if stage == "full":
        sweep_metrics = metrics[metrics["seed"].isin(completed)]
        table = sweep_percentiles(evaluation, float(gate["criterion_raw_mM"]), sweep_metrics)
        write_tsv(table, out / "percentiles.tsv")
        numeric = sweep_metrics.drop(columns="seed").apply(pd.to_numeric, errors="coerce")
        log_infinite_references(root, stage, "seed_sweep/percentiles.tsv",
                                [{"metric": str(column), "n_inf": int(np.isinf(numeric[column].to_numpy(float)).sum())}
                                 for column in numeric.columns if np.isinf(numeric[column].to_numpy(float)).any()])
        workers = int(settings["sweep_max_workers"])
        write_json(out / "runtime.json", {
            "K": k, "K_run": len(completed), "workers": workers,
            "wall_clock_cap_hours": float(settings["sweep_wall_clock_cap_hours"]),
            "per_seed_wall_seconds": {str(r["seed"]): float(r["wall_seconds"]) for r in (outcome.results if outcome else [])},
            "max_concurrent_processes": 0 if outcome is None else outcome.max_concurrent,
            "actual_total_seconds": 0.0 if outcome is None else outcome.elapsed_seconds,
            "projected_total_seconds_from_canary_timing_seed": (
                None if canary_timing is None else canary_timing * math.ceil(k / workers)),
            "canary_timing_seed_wall_seconds": canary_timing,
            "runtime_basis": checked.plan["optimiser_typicality"]["runtime_basis"],
            "not_started": info_out["not_started"], "failed": info_out["failed"],
        })
        plot_seed_sweep(directory / "plots" / "seed_sweep.png", sweep_metrics, table,
                        float(gate["criterion_raw_mM"]), len(completed))
    return info_out


def informational_reproduction(checked: Checked, ctx: Context) -> tuple[dict[str, Any], dict[str, Any]]:
    """optimiser_typicality.reproduction_informational: s = 42 on the 2026-01-29 pool; gates nothing."""
    started = time.perf_counter()
    result = de.sweep_call(checked.pools["matrix_20260129"], REPRODUCTION_SEED, ctx.optimiser)
    wall = time.perf_counter() - started
    rtol = float(checked.settings["reproduction_rtol"])
    rows = de.rows_match(result["design"], checked.matrices["matrix_20260129"], rtol)
    recorded = float(ctx.recorded["matrix_20260129"])
    relative = abs(float(result["criterion_value"]) - recorded) / abs(recorded)
    info = {"seed": REPRODUCTION_SEED, "gates_nothing": True, "reproduces_matrix": bool(rows["ok"]),
            "reproduces_recorded_criterion": bool(relative <= rtol), "rows": rows,
            "criterion": {"value": float(result["criterion_value"]), "recorded": recorded,
                          "relative_difference": relative, "rtol": rtol},
            "iterations": int(result["n_iterations"]), "converged": bool(result["converged"]), "wall_seconds": wall}
    record = {"criterion_raw_mM": float(result["criterion_value"]), "iterations": int(result["n_iterations"]),
              "converged": bool(result["converged"]), "wall_seconds": wall}
    return info, record


def _frames_close(left: pd.DataFrame, right: pd.DataFrame, rtol: float) -> dict[str, Any]:
    if list(left.columns) != list(right.columns) or len(left) != len(right):
        return {"equal": False, "reason": "columns or row counts differ", "rows": [len(left), len(right)]}
    worst = 0.0
    equal = True
    for column in left.columns:
        a, b = left[column], right[column]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            x, y = a.to_numpy(float), b.to_numpy(float)
            same = (x == y) | (np.isnan(x) & np.isnan(y))
            if (~same).any():
                with np.errstate(divide="ignore", invalid="ignore"):
                    relative = np.abs(x[~same] - y[~same]) / np.abs(y[~same])
                largest = float(np.nanmax(relative)) if np.isfinite(relative).any() else float("inf")
                worst = max(worst, largest)
                equal = equal and bool((relative <= rtol).all())
        elif not (a.astype(str).to_numpy() == b.astype(str).to_numpy()).all():
            equal = False
    return {"equal": equal, "rows": len(left), "max_relative_difference": worst}


def determinism_check(full: Path, canary: Path, rtol: float) -> dict[str, Any]:
    """The canary's replicates and permutations recomputed by the full run (settings.determinism_rtol)."""
    tables: dict[str, Any] = {}
    for relative in [*(f"baselines/v10/{kind}.tsv" for kind in de.BASELINES), "layout/round1/partition_null.tsv"]:
        reference = read_tsv(canary / relative)
        recomputed = read_tsv(full / relative).iloc[: len(reference)].reset_index(drop=True)
        tables[relative] = _frames_close(reference, recomputed, rtol)
    return {"passed": all(t["equal"] for t in tables.values()), "rtol": rtol, "canary_attempt": canary.name,
            "tables": tables}


# --- stages ------------------------------------------------------------------------------------------------------


def resolve_root(ctx: Context, stage: str) -> Path:
    """--out, or the single outputs/exploratory/v10_design_evaluation_*/ holding canary/."""
    if ctx.out is not None:
        return Path(ctx.out)
    parent = ctx.repo / "outputs" / "exploratory"
    existing = sorted(p for p in parent.glob(f"{ROOT_PREFIX}*") if (p / "canary").is_dir()) if parent.is_dir() else []
    if len(existing) > 1:
        raise SystemExit(f"Refusing to run {stage}: more than one root holds canary/: {[str(p) for p in existing]}")
    if existing:
        return existing[0]
    if stage != "canary":
        raise SystemExit(f"Refusing to run {stage}: no {parent}/{ROOT_PREFIX}*/ holds canary/; run the canary first")
    return parent / f"{ROOT_PREFIX}{datetime.now(timezone.utc):%Y%m%d}"


def refuse_under_data_root(ctx: Context, root: Path) -> None:
    if ctx.data_root is not None:
        data = Path(ctx.data_root).resolve()
        if Path(root).resolve().is_relative_to(data):
            raise SystemExit(f"Refusing to write {root} under --data-root {data}")


def _metadata(ctx: Context, stage: str, root: Path, checked: Checked, scope: Scope, started: str,
              timings: Mapping[str, float], extra: Mapping[str, Any]) -> dict[str, Any]:
    settings = checked.settings
    seeds = checked.plan["seeds"]
    base = int(seeds["base_seed"])
    lock = ctx.repo / "uv.lock"
    baseline_seeds = {
        f"{d}.{k}": [de.baseline_seed(base, int(seeds["design_index"][d]), int(seeds["baseline_index"][k]), 0),
                     de.baseline_seed(base, int(seeds["design_index"][d]), int(seeds["baseline_index"][k]),
                                      max(scope.baseline_replicates - 1, 0))]
        for d in scope.designs for k in de.BASELINES
    }
    return {
        "stage": stage, "command": [sys.executable, *sys.argv], "started_utc": started, "finished_utc": now(),
        "code_revision": checked.head, "tree_clean": True,
        "plan": {"path": de.PLAN_RELPATH, "sha256": sha256_bytes(checked.plan_bytes)},
        "amendments": {"path": de.AMENDMENTS_RELPATH, "sha256": ctx.amendments_pin},
        "uv_lock_sha256": sha256_file(lock) if lock.is_file() else None,
        "environment": versions(), "data_root": str(ctx.data_root), "root": str(root),
        "designs": list(scope.designs), "rounds": list(scope.rounds),
        "B": scope.baseline_replicates, "N": scope.layout_partitions,
        "seeds": {"base_seed": base, "baseline_replicate_first_last": baseline_seeds,
                  "layout_null": {r: de.layout_null_seed(base, de.ROUND_INDEX[r]) for r in scope.rounds},
                  "reference_set": de.reference_set_seed(base), "sweep": list(scope.sweep_seeds),
                  "reproduction": REPRODUCTION_SEED, "pool": ctx.optimiser.pool_seed},
        "settings": settings, "optimiser": asdict(ctx.optimiser), "recorded_criterion": dict(ctx.recorded),
        "table_float_format": TSV_FLOAT_FORMAT, "timings_seconds": dict(timings), **extra,
    }


def _evaluate(ctx: Context, stage: str, root: Path, directory: Path, extra: dict[str, Any], *,
              sweep_allowed: bool, canary_timing: float | None) -> tuple[Checked, Scope, dict[str, Any]]:
    """The checks and every metric output shared by the canary and the full run."""
    timings: dict[str, float] = {}
    tick = time.perf_counter()
    checked = run_checks(ctx, Recorder(root, stage, directory / "checks.json"), root, stage)
    timings["checks"] = time.perf_counter() - tick
    write_json(directory / "regeneration.json", checked.regeneration)
    scope = stage_scope(stage, checked.settings)
    specs = metric_specs(checked, scope.designs)
    ids = _condition_ids(int(checked.settings["n_points"]))

    tick = time.perf_counter()
    evaluations = {d: de.evaluate_design(checked.matrices[d], specs[d], ids) for d in scope.designs}
    criteria = identity_gate(root, stage, checked, evaluations, ctx.recorded)
    for design in scope.designs:
        write_design_outputs(directory, design, checked.matrices[design], specs[design], evaluations[design],
                             criteria[design])
    timings["designs"] = time.perf_counter() - tick

    tick = time.perf_counter()
    percentile_rows: list[dict[str, Any]] = []
    for design in scope.designs:
        frames = run_baselines(design, specs[design], checked.pools[design], checked.plan, scope.baseline_replicates)
        for kind, frame in frames.items():
            write_tsv(frame, directory / "baselines" / design / f"{kind}.tsv")
        percentile_rows += baseline_percentiles(design, evaluations[design], frames)
    percentiles = pd.DataFrame(percentile_rows, columns=PERCENTILE_COLUMNS)
    write_tsv(percentiles, directory / "baselines" / "percentiles.tsv")
    infinite = percentiles.loc[percentiles["n_inf"] > 0, ["design", "baseline", "metric", "scaling", "n_inf"]]
    log_infinite_references(root, stage, "baselines/percentiles.tsv", infinite.to_dict("records"))
    timings["baselines"] = time.perf_counter() - tick

    tick = time.perf_counter()
    for round_name in scope.rounds:
        design = de.ROUND_DESIGN[round_name]
        spec = specs.get(design) or metric_specs(checked, [design])[design]
        tables, _ = run_layout(round_name, checked.layouts[round_name], checked.matrices[design], spec,
                               checked.plan, scope.layout_partitions)
        for name, table in tables.items():
            write_tsv(table, directory / "layout" / round_name / f"{name}.tsv")
        plot_partition_null(directory / "plots" / f"partition_null_{round_name}.png", tables["partition_null"],
                            tables["partition_summary"], round_name)
    timings["layouts"] = time.perf_counter() - tick

    tick = time.perf_counter()
    c11_passed = bool(checked.reproduction["passed"])
    # The canary only records a c11 failure (checks.json, gate_failure); it must still finish so the
    # owner decision of optimiser_typicality.reproduction_gate can be taken (review of the code).
    if stage == "full" and not c11_passed:
        report_degraded_operation(
            f"design_evaluation.{stage}.seed_sweep",
            RuntimeError("c11_reproduction failed: the seed sweep is not run and the rest of the evaluation proceeds"),
            stage=stage)
    elif stage == "full" and not sweep_allowed:
        report_degraded_operation(
            f"design_evaluation.{stage}.seed_sweep",
            RuntimeError("the owner decided to run the full evaluation without the seed sweep"), stage=stage)
    informational = informational_reproduction(checked, ctx) if stage == "full" else None
    sweep = write_seed_sweep(root, directory, stage, ctx, checked, scope, specs["v10"], evaluations["v10"],
                             c11_passed and sweep_allowed, informational, canary_timing)
    if stage == "full" and sweep["K_run"] < sweep["K"]:
        reason = (f"K_run = {sweep['K_run']} of K = {sweep['K']}: not started {sweep['not_started']}, "
                  f"failed {[f['seed'] for f in sweep['failed']]}, sweep run {sweep['sweep_run']}")
        append_deviation(root, stage, "deviation", "seed sweep shortfall", reason=reason, evidence=sweep)
        report_degraded_operation(f"design_evaluation.{stage}.seed_sweep_shortfall", RuntimeError(reason),
                                  k_run=sweep["K_run"], k=sweep["K"])
    timings["seed_sweep"] = time.perf_counter() - tick

    tick = time.perf_counter()
    for design in scope.designs:
        for scaling in de.SCALINGS:
            s = de.scale(checked.matrices[design], specs[design].lo, specs[design].hi, scaling)
            plot_projections(directory / "plots" / f"projections_{design}_{scaling}.png", s,
                             f"{design}, {scaling} scale")
        plot_baseline_percentiles(directory / "plots" / f"baseline_percentiles_{design}.png",
                                  percentiles[percentiles["design"] == design], design)
    timings["plots"] = time.perf_counter() - tick
    extra.update(K_run=sweep["K_run"], seed_sweep_run=sweep["sweep_run"], c11_passed=c11_passed)
    extra["timings"] = timings
    return checked, scope, extra


def run_canary(ctx: Context) -> Path:
    """canary: v10 and round 1 at the canary settings, ending with canary_check.json."""
    started = now()
    if ctx.data_root is None:
        raise SystemExit("Refusing to run canary: --data-root is required")
    root = resolve_root(ctx, "canary")
    refuse_under_data_root(ctx, root)
    attempt = max([n for n, _ in _attempts(root)], default=0) + 1
    directory = new_directory(root / "canary" / f"attempt_{attempt}")
    append_deviation(root, "canary", "run_start", f"canary attempt {attempt} started",
                     evidence={"attempt": attempt, "command": sys.argv})
    try:
        checked, scope, extra = _evaluate(ctx, "canary", root, directory, {"attempt": attempt},
                                          sweep_allowed=True, canary_timing=None)
        timings = extra.pop("timings")
        write_json(directory / "run_metadata.json",
                   _metadata(ctx, "canary", root, checked, scope, started, timings, extra))
        write_manifest(directory, ("canary_check.json",))
        check = evaluate_canary(directory, root, expected_canary_files(checked.plan), ctx.plan_pin)
        write_json(directory / "canary_check.json", check)
    except Exception as err:
        append_deviation(root, "canary", "incident", f"canary attempt {attempt} stopped by {type(err).__name__}",
                         reason=str(err), evidence={"attempt": attempt})
        raise
    if not check["passed"]:
        append_deviation(root, "canary", "incident", f"canary attempt {attempt} did not pass canary.pass",
                         reason="see canary_check.json; a c11 failure needs the owner decision before full",
                         evidence={"attempt": attempt, "c11_passed": check["c11_passed"]})
        raise SystemExit(f"Canary attempt {attempt} did not pass; see {directory / 'canary_check.json'}")
    return directory


def _canary_timing(attempt: Path) -> float | None:
    runs = attempt / "seed_sweep" / "runs.tsv"
    if not runs.is_file():
        return None
    table = read_tsv(runs)
    completed = table[(table["status"] == "completed")]
    return float(completed["wall_seconds"].iloc[0]) if len(completed) else None


def preflight(root: Path, stage: str, ctx: Context, plan: Mapping[str, Any]) -> None:
    """The cheap refusals (c01 amendments, c02, c03) before a stage creates its directory.

    A refusal here leaves no stage directory, so fixing the cause (for example an uncommitted
    report draft) and rerunning is possible; the in-stage checks still run in order afterwards.
    """
    try:
        check_amendments(ctx.repo, ctx.amendments_pin)
        check_tree(ctx.repo, ctx.src_root)
        if ctx.data_root is not None:
            verify_inputs(Path(ctx.data_root), plan)
    except (CheckFailed, OSError, tarfile.TarError) as err:
        append_deviation(root, stage, "gate_failure", f"{stage} refused before creating its directory",
                         reason=str(err))
        raise SystemExit(f"Refusing to run {stage}: {err}") from err


def run_full(ctx: Context) -> Path:
    """full: both designs and rounds, the seed sweep and the determinism check."""
    started = now()
    if ctx.data_root is None:
        raise SystemExit("Refusing to run full: --data-root is required")
    root = resolve_root(ctx, "full")
    refuse_under_data_root(ctx, root)
    if (root / "full").exists():
        raise SystemExit(f"Refusing to overwrite the existing directory {root / 'full'}")
    try:
        plan, payload = load_plan(ctx.repo, ctx.plan_pin)
        head = _git(ctx.repo, "rev-parse", "HEAD").strip()
    except CheckFailed as err:
        raise SystemExit(f"Refusing to run full: {err}") from err
    status = full_run_condition(root, head, sha256_bytes(payload), plan, ctx.plan_pin)
    canary = root / "canary" / f"attempt_{status['attempt']}"
    preflight(root, "full", ctx, plan)
    directory = new_directory(root / "full")
    append_deviation(root, "full", "run_start", "full run started",
                     evidence={"canary_attempt": status["attempt"], "seed_sweep_allowed": status["seed_sweep"]})
    try:
        extra: dict[str, Any] = {"canary_attempt": status["attempt"], "seed_sweep_allowed": status["seed_sweep"]}
        checked, scope, extra = _evaluate(ctx, "full", root, directory, extra,
                                          sweep_allowed=bool(status["seed_sweep"]),
                                          canary_timing=_canary_timing(canary))
        timings = extra.pop("timings")
        determinism = determinism_check(directory, canary, float(checked.settings["determinism_rtol"]))
        write_json(directory / "determinism.json", determinism)
        if not determinism["passed"]:
            append_deviation(root, "full", "incident", "the full run did not reproduce the canary's draws",
                             reason="see determinism.json", evidence=determinism)
        extra["determinism_passed"] = determinism["passed"]
        write_json(directory / "run_metadata.json", _metadata(ctx, "full", root, checked, scope, started, timings, extra))
        write_manifest(directory, ())
    except Exception as err:
        append_deviation(root, "full", "incident", f"full run stopped by {type(err).__name__}", reason=str(err))
        raise
    return directory


def _require_complete_full(full: Path) -> None:
    manifest = full / "outputs_manifest.sha256"
    if not manifest.is_file():
        raise SystemExit(f"Refusing to summarize: {full} has no outputs_manifest.sha256")
    for relative, digest in read_manifest(manifest).items():
        path = full / relative
        if not path.is_file() or sha256_file(path) != digest:
            raise SystemExit(f"Refusing to summarize: {full / relative} is missing or differs from the manifest")


def _root_date(root: Path) -> str:
    meta = root / "canary" / "attempt_1" / "run_metadata.json"
    if meta.is_file():
        started = str(json.loads(meta.read_text()).get("started_utc", ""))
        if re.match(r"^\d{4}-\d{2}-\d{2}", started):
            return started[:10].replace("-", "")
    match = re.search(r"(\d{8})$", root.name)
    if match is None:
        raise SystemExit(f"Refusing to summarize: the date of the first canary attempt under {root} is unknown")
    return match.group(1)


def summarize_tables(root: Path, full: Path, gates_now: Mapping[str, Any], head: str,
                     not_run: Mapping[str, str]) -> tuple[dict[str, Any], pd.DataFrame]:
    """summary.json and percentile_overview.tsv from the full run's tables.

    summary.json also keeps what summarize's own c01-c03 observed, its HEAD and any check it did
    not run (#1305): the plan's c02 records HEAD, and the amendments put these results here.
    """
    percentiles = read_tsv(full / "baselines" / "percentiles.tsv")
    headline = list(de.HEADLINE_METRICS)
    order = {
        "design": {d: i for i, d in enumerate(de.DESIGNS)}, "baseline": {b: i for i, b in enumerate(de.BASELINES)},
        "scaling": {s: i for i, s in enumerate(de.SCALINGS)}, "metric": {m: i for i, m in enumerate(headline)},
    }
    overview = percentiles[percentiles["metric"].isin(headline) & percentiles["scaling"].isin(de.SCALINGS)].copy()
    overview = overview.sort_values(by=list(order), key=lambda column: column.map(order[str(column.name)]))
    overview = overview[["design", "baseline", "scaling", "metric", "direction", "real", "B_eff", "median", "q025",
                         "q975", "pct_asc", "share_beaten"]].reset_index(drop=True)
    meta = json.loads((full / "run_metadata.json").read_text())
    runtime = json.loads((full / "seed_sweep" / "runtime.json").read_text())
    determinism = json.loads((full / "determinism.json").read_text())
    full_checks = json.loads((full / "checks.json").read_text())
    deviations = _deviation_records(root)
    headline_values: dict[str, Any] = {}
    for row in overview.to_dict("records"):
        slot = headline_values.setdefault(row["design"], {}).setdefault(row["scaling"], {}).setdefault(
            row["metric"], {"real": row["real"], "direction": row["direction"], "baselines": {}})
        slot["baselines"][row["baseline"]] = {k: row[k] for k in ("pct_asc", "share_beaten", "median", "q025",
                                                                   "q975", "B_eff")}
    sweep = read_tsv(full / "seed_sweep" / "percentiles.tsv")
    sweep = sweep[sweep["metric"].isin([*headline, "criterion_raw_mM"])]
    summary = {
        "plan": meta["plan"], "code_revision": meta["code_revision"], "canary_attempt": meta["canary_attempt"],
        "summarize_code_revision": head, "same_code_revision_as_full": head == meta["code_revision"],
        "summarize_checks": dict(gates_now), "summarize_checks_not_run": dict(not_run),
        "gates": {"full": {name: bool(c["passed"]) for name, c in full_checks.items()},
                  "summarize": {name: bool(c["passed"]) for name, c in gates_now.items()},
                  "determinism": bool(determinism["passed"])},
        "K": runtime["K"], "K_run": runtime["K_run"], "seed_sweep_run": meta["seed_sweep_run"],
        "deviations": {"count": len(deviations), "by_kind": dict(Counter(d["kind"] for d in deviations))},
        "headline_metrics": headline, "headline": headline_values,
        "seed_sweep_headline": sweep.to_dict("records"),
        "interpretation": "descriptive percentiles only; see the plan's interpretation section",
    }
    return summary, overview


def summarize_refusals(root: Path, full: Path, plan: Mapping[str, Any], repo: Path) -> Path:
    """summarize's remaining refusals, made before summary/ exists; returns the tracked manifest's path.

    A planned file missing from full/, an unknown root date and an existing tracked manifest
    used to stop summarize after it had created summary/, with no record of the cause (#1312).
    Each now refuses first and appends a gate_failure record, as preflight does; so does any other
    error found here, such as an unreadable canary record (#1313).
    """
    try:
        missing = [f for f in expected_full_files(plan) if not (full / f).is_file()]
        if missing:
            raise SystemExit(f"Refusing to summarize: the full run lacks {missing}")
        tracked = repo / "provenance" / "exploratory" / f"{ROOT_PREFIX}{_root_date(root)}_outputs.sha256"
        if tracked.exists():
            raise SystemExit(f"Refusing to overwrite the tracked manifest {tracked}")
    except (SystemExit, Exception) as err:
        append_deviation(root, "summarize", "gate_failure", "summarize refused before creating its directory",
                         reason=str(err))
        raise
    return tracked


def run_summarize(ctx: Context) -> Path:
    """summarize: the headline overview and the tracked outputs manifest."""
    root = resolve_root(ctx, "summarize")
    refuse_under_data_root(ctx, root)
    full = root / "full"
    _require_complete_full(full)
    if (root / "summary").exists():
        raise SystemExit(f"Refusing to overwrite the existing directory {root / 'summary'}")
    recorder = Recorder(root, "summarize", None)

    def c01() -> tuple[dict[str, Any], dict[str, Any]]:
        plan, payload = load_plan(ctx.repo, ctx.plan_pin)
        amendments = check_amendments(ctx.repo, ctx.amendments_pin)
        return _plan_observed(ctx, payload, amendments), plan

    def c02() -> tuple[dict[str, Any], str]:
        observed = check_tree(ctx.repo, ctx.src_root)
        return observed, str(observed["head"])

    plan = recorder.run("c01_plan", c01)
    head = recorder.run("c02_tree", c02)
    not_run: dict[str, str] = {}
    if ctx.data_root is None:
        not_run["c03_hashes"] = "no --data-root"
    else:
        data_root = Path(ctx.data_root)

        def c03() -> tuple[dict[str, Any], InputSet]:
            found = verify_inputs(data_root, plan)
            return _inputs_observed(found), found

        recorder.run("c03_hashes", c03)
    tracked = summarize_refusals(root, full, plan, ctx.repo)
    directory = new_directory(root / "summary")
    append_deviation(root, "summarize", "run_start", "summarize started")
    try:
        summary, overview = summarize_tables(root, full, recorder.results, head, not_run)
        write_json(directory / "summary.json", summary)
        write_tsv(overview, directory / "percentile_overview.tsv")
        tracked.parent.mkdir(parents=True, exist_ok=True)
        tracked.write_text(_manifest_text(root))
    except Exception as err:
        append_deviation(root, "summarize", "incident", f"summarize stopped by {type(err).__name__}", reason=str(err))
        raise
    return directory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["canary", "full", "summarize"])
    parser.add_argument("--data-root", type=Path,
                        help="the checkout holding the gitignored inputs (read only); required for canary and full")
    parser.add_argument("--out", type=Path,
                        help=f"the output root (default: outputs/exploratory/{ROOT_PREFIX}<YYYYMMDD>/ of this worktree)")
    args = parser.parse_args(argv)
    if args.stage in ("canary", "full") and args.data_root is None:
        parser.error(f"{args.stage} needs --data-root")
    ctx = Context(data_root=args.data_root, out=args.out)
    stages: dict[str, Callable[[Context], Path]] = {"canary": run_canary, "full": run_full,
                                                    "summarize": run_summarize}
    directory = stages[args.stage](ctx)
    print(f"{args.stage}: wrote {directory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

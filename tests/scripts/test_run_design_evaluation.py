"""Provenance gates and end-to-end behaviour of the design-evaluation runner.

Plan of record: provenance/exploratory/v10_design_evaluation_v1.yaml (``tests.input_guards``).
Every end-to-end run here uses a synthetic data root built in this module: synthetic bounds,
pools regenerated from them, matrices chosen from those pools by a one-iteration optimiser
run, synthetic plate tables, a synthetic rollup, workbook and per-well table whose response
columns hold a sentinel string, and a synthetic tar.gz archive with known member hashes.
The plan file the runner reads in those runs is the committed plan with only its input
hashes and its run-size settings replaced, committed to a throwaway git repository. No test
reads the real inputs unless MGA_DESIGN_EVAL_DATA_ROOT names a data root, and that test
computes no metric.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import run_design_evaluation as runner  # noqa: E402

from microgrowagents.analysis import design_evaluation as de  # noqa: E402

PLAN_PATH = REPO / de.PLAN_RELPATH
SENTINEL = "RESPONSE_SENTINEL_7f1c"
SYN_BOUNDS = {
    "v10": [(0.6, 40.0), (1.2, 80.0), (0.0003, 0.08), (0.5, 120.0), (12.0, 140.0), (6e-05, 0.004)],
    "matrix_20260129": [(0.6, 40.0), (1.2, 80.0), (0.0003, 0.08), (0.5, 120.0), (12.0, 400.0),
                        (6e-05, 0.004)],
}
#: A one-iteration optimiser keeps every end-to-end run in seconds.
TINY = de.OptimiserSettings(max_iterations=1, candidate_sample_size=4)
FAST_SETTINGS = {
    "baseline_replicates": 4, "canary_baseline_replicates": 2, "layout_null_partitions": 24,
    "canary_layout_null_partitions": 8, "sweep_seeds": [0, 1], "canary_sweep_seeds": [42, 0],
    "sweep_max_workers": 2, "sweep_wall_clock_cap_hours": 1, "reference_set_log2_size": 7,
}
MEMBER_DIR = "plate_designs_v10_maxprooptblock_long"
WELLS = [f"{row}{col:02d}" for col in range(1, 13) for row in "ABCDEFGH"]
RECIPE = ("25.0", "50.0", "0.001", "15.0", "125.0", "0.001")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def _tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*")):
        digest.update(str(path.relative_to(root)).encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def _csv(header: list[str], rows: list[list[str]], sep: str = ",") -> bytes:
    return ("\n".join([sep.join(header)] + [sep.join(r) for r in rows]) + "\n").encode()


def _matrix_csv(values: np.ndarray, header: list[str] | None = None) -> bytes:
    return _csv(header or list(de.FACTORS), [[repr(float(v)) for v in row] for row in values])


def _factors_json(bounds: list[tuple[float, float]]) -> bytes:
    items = [{"name": f, "min": lo, "max": hi, "unit": "mM", "description": "synthetic"}
             for f, (lo, hi) in zip(de.FACTORS, bounds)]
    return json.dumps(items, indent=2).encode()


def _archive(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        folder = tarfile.TarInfo(MEMBER_DIR)
        folder.type, folder.mode = tarfile.DIRTYPE, 0o755
        tar.addfile(folder)
        extra = {f"{MEMBER_DIR}/design_quality_metrics_v10.yaml": b"maxpro_criterion: 0.5\n"}
        for name, payload in {**members, **extra}.items():
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


def _plate_files(matrix: np.ndarray, plate_of: dict[int, int]) -> dict[int, bytes]:
    header = ["Condition_ID", "MPOB_Condition_Number", "Well", "Replicate", "Total_Phosphate_mM",
              "(NH4)2SO4_mM", "CoCl2", "Succinate_mM", "Methanol_mM", "PQQ", "", "OD600_t0",
              "OD600_t3", "Volume_ml", "Transfer_ml"]
    out = {}
    for plate in (1, 2, 3):
        rows = []
        ctrl = ["A01", "B01", "C01", "D01"]
        free = [w for w in WELLS if w not in ctrl]
        for r, well in enumerate(ctrl):
            rows.append(["ctrl_media", "", well.replace("0", "", 1), str(r + 1), *RECIPE] + [SENTINEL] * 5)
        for i, k in enumerate(sorted(c for c, p in plate_of.items() if p == plate)):
            levels = [repr(float(v)) for v in matrix[k - 1]]
            for r in range(4):
                well = free[4 * i + r]
                label = well[0] + str(int(well[1:]))
                rows.append([f"MPOB_{k:03d}", str(k), label, str(r + 1), *levels] + [SENTINEL] * 5)
        out[plate] = _csv(header, rows[::-1], sep="\t")
    return out


def _rollup_csv(matrix: np.ndarray) -> bytes:
    rows = []
    for k, row in enumerate(matrix, start=1):
        tokens = [str(Decimal(repr(float(v))).quantize(Decimal("1e-7"))) for v in row]
        rows.append([f"MPOB_{k:03d}", *tokens, "4", SENTINEL])
    rows.append(["ctrl_media", *RECIPE, "16", SENTINEL])
    order = np.random.default_rng(3).permutation(len(rows))
    header = ["condition", "Phosphates", "NH4SO4", "CoCl2", "Succinate", "Methanol", "PQQ", "n_reps",
              "growth_auc_mean"]
    return _csv(header, [rows[i] for i in order])


def _assignment(plate_of: dict[int, int]) -> pd.DataFrame:
    controls = (["A01", "A12", "H01", "H12"], ["A02", "A11", "H02", "H11"],
                ["C01", "C12", "F01", "F12"], ["D03", "E03", "D10", "E10"])
    rows: list[dict[str, Any]] = []
    for plate in (1, 2, 3, 4):
        standards = [f"B{c:02d}" for c in range(1, 13)]
        ctrl = controls[plate - 1]
        free = [w for w in WELLS if w not in standards and w not in ctrl]
        rows += [dict(Plate=plate, Well=w, Condition_ID=f"Nd_std_{i % 6}", Replicate=i // 6 + 1)
                 for i, w in enumerate(standards)]
        rows += [dict(Plate=plate, Well=w, Condition_ID="ctrl_media", Replicate=r + 1)
                 for r, w in enumerate(ctrl)]
        for i, k in enumerate(sorted(c for c, p in plate_of.items() if p == plate)):
            rows += [dict(Plate=plate, Well=free[4 * i + r], Condition_ID=f"MPOB_{k:03d}", Replicate=r + 1)
                     for r in range(4)]
    return pd.DataFrame(rows)


def _xlsx(frame: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    frame.to_excel(buffer, sheet_name="Sheet1", index=False)
    return buffer.getvalue()


def _per_well_590(assignment: pd.DataFrame) -> bytes:
    culture = assignment[assignment.Condition_ID.str.match(r"^(MPOB_\d{3}|ctrl_media)$")]
    rows = [[str(r.Plate), r.Well[0] + str(int(r.Well[1:])), r.Condition_ID, str(r.Replicate),
             SENTINEL, SENTINEL] for r in culture.itertuples()]
    return _csv(["Plate", "Well", "Condition_ID", "Replicate", "fit_param_1", "fit_param_2"], rows, sep="\t")


@dataclass
class Synthetic:
    data_root: Path
    repo: Path
    plan: dict[str, Any]
    pin: str
    recorded: dict[str, float]
    matrices: dict[str, np.ndarray]
    pools: dict[str, np.ndarray]
    files: dict[str, bytes]


def _repo_with_plan(base: Path, plan: dict[str, Any]) -> tuple[Path, str]:
    """A throwaway git repository holding only this plan, committed (a clean tree)."""
    repo = base / "repo"
    path = repo / de.PLAN_RELPATH
    path.parent.mkdir(parents=True)
    payload = yaml.safe_dump(plan, sort_keys=False, allow_unicode=True).encode()
    path.write_bytes(payload)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "test")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "plan")
    return repo, _sha(payload)


def _write_inputs(data_root: Path, plan: dict[str, Any], files: dict[str, bytes]) -> dict[str, Any]:
    """Write every input under ``data_root`` and pin the synthetic plan to their hashes."""
    plan = copy.deepcopy(plan)
    for key, payload in files.items():
        spec = plan["inputs"][key]
        if "archive" in spec:
            spec["sha256"] = _sha(payload)
            continue
        path = data_root / spec["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        spec["sha256"] = _sha(payload)
    return plan


def _build(base: Path) -> Synthetic:
    matrices, pools, recorded = {}, {}, {}
    for design, bounds in SYN_BOUNDS.items():
        _, pool, _ = de.regenerate_pool(bounds, TINY)
        result = de.sweep_call(pool, 42, TINY)
        pools[design], matrices[design] = pool, result["design"]
        recorded[design] = float(result["criterion_value"])
    plan_of = {int(k): 1 + i // 23 for i, k in enumerate(np.random.default_rng(7).permutation(np.arange(1, 70)))}
    cuts = np.cumsum([0, 18, 17, 17, 17])
    perm2 = np.random.default_rng(8).permutation(np.arange(1, 70))
    plate_of2 = {int(k): int(np.searchsorted(cuts, i, side="right")) for i, k in enumerate(perm2)}
    assignment = _assignment(plate_of2)
    members = {
        "m0129_matrix": _matrix_csv(matrices["matrix_20260129"]),
        "m0129_factors": _factors_json(SYN_BOUNDS["matrix_20260129"]),
        "m0129_pool": _csv(list(de.POOL_COLUMNS), [[repr(float(v)) for v in r] for r in pools["matrix_20260129"]]),
    }
    plates = _plate_files(matrices["v10"], plan_of)
    files = {
        "v10_matrix": _matrix_csv(matrices["v10"]),
        "v10_factors": _factors_json(SYN_BOUNDS["v10"]),
        "v10_pool": _csv(list(de.POOL_COLUMNS), [[repr(float(v)) for v in r] for r in pools["v10"]]),
        "r1_plate1": plates[1], "r1_plate2": plates[2], "r1_plate3": plates[3],
        **members,
        "m0129_archive": _archive({f"{MEMBER_DIR}/design_matrix_v10.csv": members["m0129_matrix"],
                                   f"{MEMBER_DIR}/factors_v10.json": members["m0129_factors"],
                                   f"{MEMBER_DIR}/candidate_points_v10.csv": members["m0129_pool"]}),
        "r2_condition_rollup": _rollup_csv(matrices["matrix_20260129"]),
        "r2_well_assignment": _xlsx(assignment),
        "r2_per_well_590_layout": _per_well_590(assignment),
    }
    data_root = base / "data_root"
    plan = yaml.safe_load(PLAN_PATH.read_text(encoding="utf-8"))
    plan["settings"].update(FAST_SETTINGS)
    plan = _write_inputs(data_root, plan, files)
    repo, pin = _repo_with_plan(base / "template", plan)
    return Synthetic(data_root, repo, plan, pin, recorded, matrices, pools, files)


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory: pytest.TempPathFactory) -> Synthetic:
    return _build(tmp_path_factory.mktemp("design_evaluation"))


def _context(syn: Synthetic, repo: Path, out: Path, *, data_root: Path | None = None,
             pin: str | None = None) -> runner.Context:
    return runner.Context(repo=repo, src_root=REPO / "src", data_root=data_root or syn.data_root,
                          out=out, plan_pin=pin or syn.pin, amendments_pin=None, optimiser=TINY,
                          recorded=syn.recorded)


def _copy_repo(syn: Synthetic, base: Path) -> Path:
    return Path(shutil.copytree(syn.repo, base / "repo"))


def _metric_dirs(attempt: Path) -> list[str]:
    return [name for name in ("designs", "baselines", "layout", "seed_sweep", "plots")
            if (attempt / name).exists()]


def _deviations(root: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (root / "deviations.jsonl").read_text().splitlines()]


@pytest.fixture(scope="module")
def end_to_end(synthetic: Synthetic, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """Two canaries into two roots, then full and summarize on the first root."""
    base = tmp_path_factory.mktemp("end_to_end")
    repo = _copy_repo(synthetic, base)
    data_before = _tree_hash(synthetic.data_root)
    out_a = base / "v10_design_evaluation_20261008"
    out_b = base / "second" / "v10_design_evaluation_20261008"
    attempt_a = runner.run_canary(_context(synthetic, repo, out_a))
    attempt_b = runner.run_canary(_context(synthetic, repo, out_b))
    after_canary = dict(data=_tree_hash(synthetic.data_root), repo_status=_git(repo, "status", "--porcelain"))
    full = runner.run_full(_context(synthetic, repo, out_a))
    summary = runner.run_summarize(_context(synthetic, repo, out_a))
    return dict(repo=repo, out_a=out_a, out_b=out_b, attempt_a=attempt_a, attempt_b=attempt_b,
                full=full, summary=summary, data_before=data_before, after_canary=after_canary,
                data_after=_tree_hash(synthetic.data_root))


# --- plan, pins and the working tree ------------------------------------------------------------


def test_the_committed_plan_matches_its_pin_and_lists_every_output() -> None:
    plan, payload = runner.load_plan(REPO, de.PLAN_SHA256)
    assert _sha(payload) == de.PLAN_SHA256 and plan["plan_id"] == "v10-design-evaluation-v1"
    canary = runner.expected_canary_files(plan)
    assert canary[-2:] == ["outputs_manifest.sha256", "canary_check.json"] and len(canary) == 32
    full = runner.expected_full_files(plan)
    assert "designs/matrix_20260129/criterion_scale.tsv" in full
    assert "layout/round2/partition_summary.tsv" in full and "plots/partition_null_round2.png" in full
    assert not any("<" in name for name in full) and len(full) == 4 + 2 * 9 + 2 * 4 + 1 + 2 * 5 + 6 + 2 * 3 + 2 + 1 + 1
    amendments = runner.check_amendments(REPO, de.AMENDMENTS_SHA256)
    assert amendments is not None and amendments["plan_sha256"] == de.PLAN_SHA256
    assert [a["id"] for a in amendments["amendments"]] == ["A1", "A2", "A3", "A4", "A5"]
    assert amendments["decided_before_canary"] is True


def test_a_changed_plan_byte_is_refused(tmp_path: Path) -> None:
    path = tmp_path / de.PLAN_RELPATH
    path.parent.mkdir(parents=True)
    payload = bytearray(PLAN_PATH.read_bytes())
    path.write_bytes(bytes(payload))
    assert runner.load_plan(tmp_path, de.PLAN_SHA256)[0]["plan_id"] == "v10-design-evaluation-v1"
    payload[200] ^= 0x01
    path.write_bytes(bytes(payload))
    with pytest.raises(runner.CheckFailed, match="plan sha256"):
        runner.load_plan(tmp_path, de.PLAN_SHA256)


def test_amendments_need_both_their_file_and_their_pin(tmp_path: Path) -> None:
    assert runner.check_amendments(tmp_path, None) is None
    with pytest.raises(runner.CheckFailed, match="missing"):
        runner.check_amendments(tmp_path, "0" * 64)
    path = tmp_path / de.AMENDMENTS_RELPATH
    path.parent.mkdir(parents=True)
    body = yaml.safe_dump({"amendments": [{"id": "A1", "reason": "synthetic"}]}).encode()
    path.write_bytes(body)
    with pytest.raises(runner.CheckFailed, match="no pin"):
        runner.check_amendments(tmp_path, None)
    with pytest.raises(runner.CheckFailed, match="amendments sha256"):
        runner.check_amendments(tmp_path, "0" * 64)
    assert runner.check_amendments(tmp_path, _sha(body)) == {"amendments": [{"id": "A1", "reason": "synthetic"}]}


def test_a_dirty_worktree_is_refused_and_the_library_must_resolve_under_src(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _git(tmp_path, "config", "user.name", "test")
    (tmp_path / "f.txt").write_text("a\n")
    _git(tmp_path, "add", "f.txt")
    _git(tmp_path, "commit", "-q", "-m", "init")
    observed = runner.check_tree(tmp_path, REPO / "src")
    assert len(observed["head"]) == 40 and observed["clean"] is True
    (tmp_path / "untracked.txt").write_text("b\n")
    with pytest.raises(runner.CheckFailed, match="not clean"):
        runner.check_tree(tmp_path, REPO / "src")
    (tmp_path / "untracked.txt").unlink()
    (tmp_path / "f.txt").write_text("changed\n")
    with pytest.raises(runner.CheckFailed, match="not clean"):
        runner.check_tree(tmp_path, REPO / "src")
    _git(tmp_path, "checkout", "--", "f.txt")
    with pytest.raises(runner.CheckFailed, match="resolve"):
        runner.check_tree(tmp_path, tmp_path / "src")


# --- readers ------------------------------------------------------------------------------------


def test_both_matrices_are_read_row_for_row_under_their_pins(synthetic: Synthetic) -> None:
    plan = synthetic.plan
    payload = (synthetic.data_root / plan["inputs"]["v10_matrix"]["path"]).read_bytes()
    values, tokens = runner.read_design_matrix(payload, plan["inputs"]["v10_matrix"]["sha256"], de.FACTORS)
    np.testing.assert_array_equal(values, synthetic.matrices["v10"])
    assert tokens.shape == (69, 6) and tokens[0, 0] == repr(float(synthetic.matrices["v10"][0, 0]))
    archive = (synthetic.data_root / plan["inputs"]["m0129_archive"]["path"]).read_bytes()
    members = runner.read_archive_members(archive, {"m0129_matrix": plan["inputs"]["m0129_matrix"]["member"]})
    values, _ = runner.read_design_matrix(members["m0129_matrix"], plan["inputs"]["m0129_matrix"]["sha256"],
                                          de.FACTORS)
    np.testing.assert_array_equal(values, synthetic.matrices["matrix_20260129"])
    with pytest.raises(runner.CheckFailed, match="sha256"):
        runner.read_design_matrix(payload + b"\n", plan["inputs"]["v10_matrix"]["sha256"], de.FACTORS)


def _real_data_root() -> Path:
    """MGA_DESIGN_EVAL_DATA_ROOT if set, else this checkout (where data/ is local-only)."""
    return Path(os.environ.get("MGA_DESIGN_EVAL_DATA_ROOT") or REPO)


def test_the_real_matrices_are_read_row_for_row_under_their_pins() -> None:
    """Reads both executed matrices under their pins; computes no design metric."""
    root = _real_data_root()
    plan, _ = runner.load_plan(REPO, de.PLAN_SHA256)
    inputs = plan["inputs"]
    needed = [root / inputs["v10_matrix"]["path"], root / inputs["m0129_archive"]["path"]]
    if not all(path.is_file() for path in needed):
        pytest.skip(f"the pinned inputs are absent under {root} (data/ is local-only)")
    payload = (root / inputs["v10_matrix"]["path"]).read_bytes()
    values, tokens = runner.read_design_matrix(payload, inputs["v10_matrix"]["sha256"], de.FACTORS)
    assert values.shape == tokens.shape == (inputs["v10_matrix"]["rows"], 6)
    assert all(float(t) == v for t, v in zip(tokens.ravel(), values.ravel()))
    archive = (root / inputs["m0129_archive"]["path"]).read_bytes()
    assert _sha(archive) == inputs["m0129_archive"]["sha256"]
    members = runner.read_archive_members(archive, {"m0129_matrix": inputs["m0129_matrix"]["member"]})
    values, tokens = runner.read_design_matrix(members["m0129_matrix"], inputs["m0129_matrix"]["sha256"],
                                               de.FACTORS)
    assert values.shape == tokens.shape == (inputs["m0129_matrix"]["rows"], 6)
    assert all(float(t) == v for t, v in zip(tokens.ravel(), values.ravel()))


def test_the_archive_reader_reads_only_named_regular_members(tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        folder = tarfile.TarInfo("d")
        folder.type = tarfile.DIRTYPE
        tar.addfile(folder)
        for name, payload in (("d/regular.csv", b"a,b\n1,2\n"), ("d/extra.txt", b"x\n")):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
        link = tarfile.TarInfo("d/link.csv")
        link.type, link.linkname = tarfile.SYMTYPE, "regular.csv"
        tar.addfile(link)
        hard = tarfile.TarInfo("d/hard.csv")
        hard.type, hard.linkname = tarfile.LNKTYPE, "d/regular.csv"
        tar.addfile(hard)
    archive = buffer.getvalue()

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the archive reader must never extract to disk")

    monkeypatch.setattr(tarfile.TarFile, "extract", refuse)
    monkeypatch.setattr(tarfile.TarFile, "extractall", refuse)
    monkeypatch.chdir(tmp_path)
    assert runner.read_archive_members(archive, {"a": "d/regular.csv"}) == {"a": b"a,b\n1,2\n"}
    for name, message in (("d/link.csv", "regular"), ("d/hard.csv", "regular"), ("d", "regular"),
                          ("d/missing.csv", "missing")):
        with pytest.raises(runner.CheckFailed, match=message):
            runner.read_archive_members(archive, {"a": name})
    assert list(tmp_path.iterdir()) == []


def test_response_columns_are_never_read(synthetic: Synthetic) -> None:
    inputs = synthetic.plan["inputs"]
    plates = runner.load_round1_plates({1: synthetic.files["r1_plate1"]}, inputs["r1_plate1"]["columns_read"])
    rollup = runner.load_round2_rollup(synthetic.files["r2_condition_rollup"],
                                       inputs["r2_condition_rollup"]["columns_read"])
    per_well = runner.load_round2_590(synthetic.files["r2_per_well_590_layout"],
                                      inputs["r2_per_well_590_layout"]["columns_read"])
    assignment = runner.load_round2_assignment(synthetic.files["r2_well_assignment"],
                                               inputs["r2_well_assignment"]["columns_read"])
    for frame, key in ((plates, "r1_plate1"), (rollup, "r2_condition_rollup"),
                       (per_well, "r2_per_well_590_layout"), (assignment, "r2_well_assignment")):
        assert set(frame.columns) <= set(inputs[key]["columns_read"]) | {"Plate"}
        assert not frame.astype(str).isin([SENTINEL]).any().any()
    for payload, key, sep in ((synthetic.files["r1_plate1"], "r1_plate1", "\t"),
                              (synthetic.files["r2_condition_rollup"], "r2_condition_rollup", ","),
                              (synthetic.files["r2_per_well_590_layout"], "r2_per_well_590_layout", "\t")):
        with pytest.raises(ValueError, match="columns_read"):
            runner.read_table(payload, inputs[key]["columns_read"], ["OD600_t3"], sep=sep)
    with pytest.raises(ValueError, match="columns_read"):
        runner.load_round1_plates({1: synthetic.files["r1_plate1"]}, inputs["r1_plate1"]["columns_read"],
                                  columns=[*inputs["r1_plate1"]["columns_read"], "OD600_t3"])


# --- checks c05-c10 -----------------------------------------------------------------------------


def test_a_matrix_with_methanol_and_succinate_swapped_is_refused() -> None:
    runner.check_factor_order(list(de.FACTORS), list(de.FACTORS))
    swapped = ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Methanol", "Succinate", "PQQ"]
    with pytest.raises(runner.CheckFailed, match="factor order"):
        runner.check_factor_order(swapped, list(de.FACTORS))
    with pytest.raises(runner.CheckFailed, match="factor order"):
        runner.check_factor_order(list(de.FACTORS), swapped)


def test_round1_executed_levels_pass_when_equal_and_refuse_defects(synthetic: Synthetic) -> None:
    inputs = synthetic.plan["inputs"]
    plates = runner.load_round1_plates({p: synthetic.files[f"r1_plate{p}"] for p in (1, 2, 3)},
                                       inputs["r1_plate1"]["columns_read"])
    matrix = synthetic.matrices["v10"]
    observed = runner.check_round1_levels(plates, matrix, 1e-9)
    assert observed["conditions"] == 69 and observed["max_relative_difference"] == 0.0
    with pytest.raises(runner.CheckFailed, match="MPOB_001"):
        runner.check_round1_levels(plates, matrix[[1, 0, *range(2, 69)]], 1e-9)
    shifted = plates.copy()
    rows = shifted.Condition_ID == "MPOB_005"
    shifted.loc[rows, "PQQ"] *= 1 + 1e-6
    with pytest.raises(runner.CheckFailed, match="MPOB_005"):
        runner.check_round1_levels(shifted, matrix, 1e-9)
    with pytest.raises(runner.CheckFailed, match="MPOB_007"):
        runner.check_round1_levels(plates[plates.Condition_ID != "MPOB_007"], matrix, 1e-9)
    uneven = plates.copy()
    uneven.loc[uneven.index[uneven.Condition_ID == "MPOB_009"][0], "CoCl2"] *= 1.5
    with pytest.raises(runner.CheckFailed, match="constant"):
        runner.check_round1_levels(uneven, matrix, 1e-9)


def test_round2_executed_levels_use_the_half_unit_allowance(synthetic: Synthetic) -> None:
    inputs = synthetic.plan["inputs"]
    rollup = runner.load_round2_rollup(synthetic.files["r2_condition_rollup"],
                                       inputs["r2_condition_rollup"]["columns_read"])
    _, tokens = runner.read_design_matrix(synthetic.files["m0129_matrix"], inputs["m0129_matrix"]["sha256"],
                                          de.FACTORS)
    observed = runner.check_round2_levels(rollup, tokens)
    assert observed["conditions"] == 69 and Decimal(observed["max_absolute_difference_mM"]) <= Decimal("5E-8")
    permuted = rollup.copy()
    a, b = permuted.index[permuted.condition == "MPOB_002"][0], permuted.index[permuted.condition == "MPOB_003"][0]
    permuted.loc[[a, b], "condition"] = ["MPOB_003", "MPOB_002"]
    with pytest.raises(runner.CheckFailed, match="MPOB_00[23]"):
        runner.check_round2_levels(permuted, tokens)
    beyond = rollup.copy()
    row = beyond.index[beyond.condition == "MPOB_004"][0]
    beyond.loc[row, "Methanol"] = str(Decimal(beyond.loc[row, "Methanol"]) + Decimal("2E-7"))
    with pytest.raises(runner.CheckFailed, match="MPOB_004"):
        runner.check_round2_levels(beyond, tokens)
    with pytest.raises(runner.CheckFailed, match="MPOB_010"):
        runner.check_round2_levels(rollup[rollup.condition != "MPOB_010"], tokens)


def test_layout_checks_refuse_duplicate_wells_and_split_conditions(synthetic: Synthetic) -> None:
    inputs = synthetic.plan["inputs"]
    plates = runner.load_round1_plates({p: synthetic.files[f"r1_plate{p}"] for p in (1, 2, 3)},
                                       inputs["r1_plate1"]["columns_read"])
    layout, observed = runner.check_round1_layout(plates)
    assert observed["designed_per_plate"] == [23, 23, 23] and len(layout) == 288
    duplicate = plates.copy()
    duplicate.loc[duplicate.index[1], "Well"] = duplicate.loc[duplicate.index[0], "Well"]
    with pytest.raises(runner.CheckFailed, match="duplicate"):
        runner.check_round1_layout(duplicate)
    split = plates.copy()
    row = split.index[split.Condition_ID.str.startswith("MPOB_") & (split.Plate == 1)][0]
    split.loc[row, "Plate"] = 2
    with pytest.raises(runner.CheckFailed, match="one plate"):
        runner.check_round1_layout(split)

    assignment = runner.load_round2_assignment(synthetic.files["r2_well_assignment"],
                                               inputs["r2_well_assignment"]["columns_read"])
    layout, observed = runner.check_round2_layout(assignment)
    assert observed["standards_excluded"] == 48 and observed["culture_wells_per_plate"] == [76, 72, 72, 72]
    assert observed["designed_per_plate"] == [18, 17, 17, 17] and len(layout) == 292
    assert not layout.condition.str.startswith("Nd_").any()
    duplicate = assignment.copy()
    duplicate.loc[duplicate.index[20], "Well"] = duplicate.loc[duplicate.index[21], "Well"]
    with pytest.raises(runner.CheckFailed, match="duplicate"):
        runner.check_round2_layout(duplicate)
    split = assignment.copy()
    row = split.index[split.Condition_ID.str.startswith("MPOB_") & (split.Plate == 2)][0]
    split.loc[row, ["Plate", "Well"]] = [1, "G12"]
    with pytest.raises(runner.CheckFailed, match="one plate"):
        runner.check_round2_layout(split)
    renamed = assignment.copy()
    renamed.loc[renamed.Condition_ID == "MPOB_069", "Condition_ID"] = "MPOB_070"
    with pytest.raises(runner.CheckFailed, match="MPOB_070"):
        runner.check_round2_layout(renamed)
    renamed = plates.copy()
    renamed.loc[renamed.Condition_ID == "MPOB_069", "Condition_ID"] = "MPOB_070"
    with pytest.raises(runner.CheckFailed, match="MPOB_070"):
        runner.check_round1_layout(renamed)
    per_well = runner.load_round2_590(synthetic.files["r2_per_well_590_layout"],
                                      inputs["r2_per_well_590_layout"]["columns_read"])
    assert runner.compare_590(layout, per_well)["equal"] is True
    assert runner.compare_590(layout, per_well.iloc[1:])["equal"] is False


def test_the_regeneration_gate_passes_an_identical_pool_and_stops_otherwise(synthetic: Synthetic) -> None:
    pool, matrix = synthetic.pools["v10"], synthetic.matrices["v10"]
    observed = runner.check_regeneration("v10", pool.copy(), pool, matrix, pool_rtol=1e-9, membership_rtol=1e-12)
    assert observed["pool"]["ok"] and observed["membership"]["ok"]
    with pytest.raises(runner.CheckFailed, match="row order"):
        runner.check_regeneration("v10", pool[[1, 0, *range(2, len(pool))]], pool, matrix,
                                  pool_rtol=1e-9, membership_rtol=1e-12)
    perturbed = pool.copy()
    perturbed[10, 3] *= 1 + 1e-7
    with pytest.raises(runner.CheckFailed, match="row order"):
        runner.check_regeneration("v10", perturbed, pool, matrix, pool_rtol=1e-9, membership_rtol=1e-12)
    with pytest.raises(runner.CheckFailed, match="member"):
        runner.check_regeneration("v10", pool.copy(), pool, matrix * (1 + 1e-9), pool_rtol=1e-9,
                                  membership_rtol=1e-12)


# --- outputs, deviations and the canary pass check ----------------------------------------------


def test_tsv_writes_round_trip_binary64(tmp_path: Path) -> None:
    values = np.array([np.pi, np.nextafter(1.0, 2.0), 1.2345678901234567e-120, np.inf])
    runner.write_tsv(pd.DataFrame({"value": values}), tmp_path / "v.tsv")
    restored = pd.read_csv(tmp_path / "v.tsv", sep="\t", float_precision="round_trip")
    np.testing.assert_array_equal(restored.value.to_numpy(), values)


def test_the_deviation_log_starts_with_r0_and_only_appends(tmp_path: Path) -> None:
    first = runner.append_deviation(tmp_path, "canary", "run_start", "canary attempt 1 started")
    assert first["id"] == "R0"
    runner.append_deviation(tmp_path, "canary", "gate_failure", "c03_hashes", reason="mismatch")
    entries = _deviations(tmp_path)
    assert [e["id"] for e in entries] == ["R0", "D1"]
    assert set(entries[0]) == {"id", "utc", "stage", "kind", "description", "reason", "evidence",
                               "decided_before_full_run"}
    with pytest.raises(ValueError, match="kind"):
        runner.append_deviation(tmp_path, "canary", "note", "not a plan kind")


def test_new_stage_directories_never_overwrite(tmp_path: Path) -> None:
    target = runner.new_directory(tmp_path / "full")
    (target / "x.tsv").write_text("x\n")
    with pytest.raises(SystemExit, match="overwrite"):
        runner.new_directory(target)
    empty = tmp_path / "summary"
    empty.mkdir()
    with pytest.raises(SystemExit, match="overwrite"):
        runner.new_directory(empty)


def test_quantiles_over_a_reference_holding_infinity_are_logged(tmp_path: Path) -> None:
    """Amendment A3: an infinite neighbour gives an infinite quantile, and the log says so."""
    root = tmp_path / "root"
    runner.append_deviation(root, "canary", "run_start", "R0")
    runner.log_infinite_references(root, "canary", "baselines/percentiles.tsv", [])
    assert len(_deviations(root)) == 1
    rows = [{"design": "v10", "baseline": "sobol_filtered", "metric": "max_vif", "scaling": "unit", "n_inf": 3}]
    runner.log_infinite_references(root, "canary", "baselines/percentiles.tsv", rows)
    last = _deviations(root)[-1]
    assert last["kind"] == "deviation" and last["evidence"] == {"table": "baselines/percentiles.tsv", "rows": rows}


def _complete_attempt(root: Path, n: int, *, head: str = "a" * 40, plan_sha: str = "b" * 64,
                      c11: bool = True) -> tuple[Path, list[str], str]:
    plan, payload = runner.load_plan(REPO, de.PLAN_SHA256)
    expected = runner.expected_canary_files(plan)
    attempt = root / "canary" / f"attempt_{n}"
    for rel in expected[:-2]:
        path = attempt / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{rel}\n")
    checks = {name: {"passed": True} for name in runner.CHECK_NAMES}
    checks["c11_reproduction"] = {"passed": c11}
    (attempt / "checks.json").write_text(json.dumps(checks))
    (attempt / "run_metadata.json").write_text(json.dumps({"code_revision": head, "plan": {"sha256": plan_sha}}))
    runner.write_manifest(attempt, ("outputs_manifest.sha256", "canary_check.json"))
    (root / "plan").mkdir(exist_ok=True)
    (root / "plan" / Path(de.PLAN_RELPATH).name).write_bytes(payload)
    (root / "plan" / "plan_sha256.json").write_text("{}\n")
    (root / "inputs_manifest.json").write_text("[]\n")
    if not (root / "deviations.jsonl").exists():
        runner.append_deviation(root, "canary", "run_start", "synthetic")
    check = runner.evaluate_canary(attempt, root, expected, de.PLAN_SHA256)
    (attempt / "canary_check.json").write_text(json.dumps(check))
    return attempt, expected, payload.decode()


def test_the_canary_pass_check_detects_every_defect(tmp_path: Path) -> None:
    root = tmp_path / "root"
    attempt, expected, _ = _complete_attempt(root, 1)
    assert runner.evaluate_canary(attempt, root, expected, de.PLAN_SHA256)["passed"] is True
    target = attempt / "layout/round1/edge_wells.tsv"
    original = target.read_bytes()
    manifest = (attempt / "outputs_manifest.sha256").read_text()

    def failing(file: str) -> dict[str, Any]:
        result = runner.evaluate_canary(attempt, root, expected, de.PLAN_SHA256)
        assert result["passed"] is False
        return result["files"][file]

    target.unlink()
    assert failing("layout/round1/edge_wells.tsv")["exists"] is False
    target.write_bytes(b"")
    assert failing("layout/round1/edge_wells.tsv")["non_empty"] is False
    target.write_bytes(original + b"changed\n")
    assert failing("layout/round1/edge_wells.tsv")["sha256_matches"] is False
    target.write_bytes(original)
    (attempt / "outputs_manifest.sha256").write_text(
        "".join(line + "\n" for line in manifest.splitlines() if not line.endswith("edge_wells.tsv")))
    assert failing("layout/round1/edge_wells.tsv")["in_manifest"] is False
    (attempt / "outputs_manifest.sha256").write_text(manifest)
    assert runner.evaluate_canary(attempt, root, expected, de.PLAN_SHA256)["passed"] is True
    assert runner.evaluate_canary(attempt, root, expected, "0" * 64)["passed"] is False


def test_full_requires_the_latest_canary_attempt_to_pass_at_the_same_head(tmp_path: Path) -> None:
    root = tmp_path / "root"
    plan, _ = runner.load_plan(REPO, de.PLAN_SHA256)
    _complete_attempt(root, 1, c11=False)
    with pytest.raises(SystemExit, match="canary"):
        runner.full_run_condition(root, "a" * 40, "b" * 64, plan, de.PLAN_SHA256)
    _complete_attempt(root, 2)
    status = runner.full_run_condition(root, "a" * 40, "b" * 64, plan, de.PLAN_SHA256)
    assert status["attempt"] == 2 and status["seed_sweep"] is True
    with pytest.raises(SystemExit, match="HEAD"):
        runner.full_run_condition(root, "c" * 40, "b" * 64, plan, de.PLAN_SHA256)
    _complete_attempt(root, 3, c11=False)
    with pytest.raises(SystemExit, match="c11"):
        runner.full_run_condition(root, "a" * 40, "b" * 64, plan, de.PLAN_SHA256)
    runner.append_deviation(root, "owner", "amendment", "run the full evaluation without the seed sweep",
                            reason="synthetic owner decision",
                            evidence={"decision": runner.OWNER_DECISION, "canary_attempt": 3},
                            decided_before_full_run=True)
    status = runner.full_run_condition(root, "a" * 40, "b" * 64, plan, de.PLAN_SHA256)
    assert status["attempt"] == 3 and status["seed_sweep"] is False


def test_the_sweep_runs_one_process_per_seed_within_the_limit_and_the_cap(synthetic: Synthetic) -> None:
    pool = synthetic.pools["v10"]
    outcome = runner.run_sweep(pool, [0, 1, 2], workers=2, cap_seconds=3600.0, opt=TINY)
    assert [r["seed"] for r in outcome.results] == [0, 1, 2] and outcome.not_started == []
    assert len({r["pid"] for r in outcome.results}) == 3 and os.getpid() not in {r["pid"] for r in outcome.results}
    assert 1 <= outcome.max_concurrent <= 2
    for record in outcome.results:
        np.testing.assert_array_equal(record["design"], de.sweep_call(pool, record["seed"], TINY)["design"])
    clock = itertools.chain([0.0, 0.0], itertools.repeat(100.0))
    capped = runner.run_sweep(pool, [0, 1, 2], workers=1, cap_seconds=5.0, opt=TINY, clock=lambda: next(clock))
    assert [r["seed"] for r in capped.results] == [0] and capped.not_started == [1, 2]


# --- end to end on a synthetic data root -------------------------------------------------------------


def test_the_canary_writes_every_planned_file_and_passes(synthetic: Synthetic, end_to_end: dict[str, Any]) -> None:
    attempt, root = end_to_end["attempt_a"], end_to_end["out_a"]
    assert attempt == root / "canary" / "attempt_1"
    for rel in runner.expected_canary_files(synthetic.plan):
        assert (attempt / rel).stat().st_size > 0, rel
    check = json.loads((attempt / "canary_check.json").read_text())
    assert check["passed"] is True
    assert check["manifest_sha256"] == _sha((attempt / "outputs_manifest.sha256").read_bytes())
    checks = json.loads((attempt / "checks.json").read_text())
    assert list(checks) == list(runner.CHECK_NAMES) and all(c["passed"] for c in checks.values())
    assert (root / "plan" / Path(de.PLAN_RELPATH).name).read_bytes() == (end_to_end["repo"] / de.PLAN_RELPATH).read_bytes()
    assert _deviations(root)[0]["id"] == "R0" and _deviations(root)[0]["kind"] == "run_start"
    assert not (attempt / "designs" / "matrix_20260129").exists() and not (attempt / "layout" / "round2").exists()
    percentiles = pd.read_csv(attempt / "baselines" / "percentiles.tsv", sep="\t")
    assert set(percentiles.design) == {"v10"} and set(percentiles.baseline) == set(de.BASELINES)
    text = pd.read_csv(attempt / "baselines" / "percentiles.tsv", sep="\t", dtype=str, keep_default_na=False)
    descriptive = text[text.direction == "descriptive"]
    assert len(descriptive) and set(descriptive.share_beaten) == {"NA"} and "NA" not in set(descriptive.pct_asc)
    baseline = pd.read_csv(attempt / "baselines" / "v10" / "lhs_filtered.tsv", sep="\t")
    assert baseline.b.tolist() == [0, 1]
    runs = pd.read_csv(attempt / "seed_sweep" / "runs.tsv", sep="\t")
    assert runs.seed.tolist() == [42, 0]


def test_the_canary_leaves_the_data_root_and_the_repository_untouched(end_to_end: dict[str, Any]) -> None:
    assert end_to_end["after_canary"]["data"] == end_to_end["data_before"]
    assert end_to_end["data_after"] == end_to_end["data_before"]
    assert end_to_end["after_canary"]["repo_status"] == ""


def test_no_output_carries_a_response_value(end_to_end: dict[str, Any]) -> None:
    for root in (end_to_end["out_a"], end_to_end["out_b"]):
        for path in root.rglob("*"):
            if path.is_file() and path.suffix != ".png":
                assert SENTINEL not in path.read_text(), path


def test_two_runs_with_the_same_seeds_write_byte_identical_tsvs(end_to_end: dict[str, Any]) -> None:
    a, b = end_to_end["attempt_a"], end_to_end["attempt_b"]
    tables = sorted(p.relative_to(a) for p in a.rglob("*.tsv"))
    assert tables and tables == sorted(p.relative_to(b) for p in b.rglob("*.tsv"))
    for rel in tables:
        if rel == Path("seed_sweep/runs.tsv"):
            left = pd.read_csv(a / rel, sep="\t", dtype=str).drop(columns="wall_seconds")
            right = pd.read_csv(b / rel, sep="\t", dtype=str).drop(columns="wall_seconds")
            pd.testing.assert_frame_equal(left, right)
        else:
            assert (a / rel).read_bytes() == (b / rel).read_bytes(), rel


def test_full_writes_every_planned_file_and_reproduces_the_canary(
    synthetic: Synthetic, end_to_end: dict[str, Any]
) -> None:
    full = end_to_end["full"]
    assert full == end_to_end["out_a"] / "full"
    for rel in runner.expected_full_files(synthetic.plan):
        assert (full / rel).stat().st_size > 0, rel
    determinism = json.loads((full / "determinism.json").read_text())
    assert determinism["passed"] is True
    listed = dict(line.split("  ", 1)[::-1] for line in (full / "outputs_manifest.sha256").read_text().splitlines())
    files = sorted(str(p.relative_to(full)) for p in full.rglob("*") if p.is_file())
    assert sorted(listed) == [f for f in files if f != "outputs_manifest.sha256"]
    assert all(_sha((full / f).read_bytes()) == digest for f, digest in listed.items())
    meta = json.loads((full / "run_metadata.json").read_text())
    assert meta["canary_attempt"] == 1 and meta["seed_sweep_run"] is True
    runs = pd.read_csv(full / "seed_sweep" / "runs.tsv", sep="\t")
    assert runs[runs.design == "v10"].seed.tolist() == [42, 0, 1]
    assert runs[runs.design == "matrix_20260129"].seed.tolist() == [42]
    assert json.loads((full / "seed_sweep" / "runtime.json").read_text())["K_run"] == 2
    sweep = pd.read_csv(full / "seed_sweep" / "percentiles.tsv", sep="\t")
    assert set(sweep.K_run) == {2} and "criterion_raw_mM" in set(sweep.metric)
    percentiles = pd.read_csv(full / "baselines" / "percentiles.tsv", sep="\t")
    assert set(percentiles.design) == set(de.DESIGNS)
    reproduction = json.loads((full / "seed_sweep" / "reproduction.json").read_text())
    assert reproduction["v10"]["passed"] is True and "matrix_20260129" in reproduction


def test_summarize_writes_the_summary_and_the_tracked_manifest(
    synthetic: Synthetic, end_to_end: dict[str, Any]
) -> None:
    summary, root = end_to_end["summary"], end_to_end["out_a"]
    overview = pd.read_csv(summary / "percentile_overview.tsv", sep="\t")
    assert len(overview) == 2 * 4 * 2 * len(de.HEADLINE_METRICS)
    content = json.loads((summary / "summary.json").read_text())
    assert content["K_run"] == 2 and content["deviations"]["count"] == len(_deviations(root))
    date = json.loads((root / "canary" / "attempt_1" / "run_metadata.json").read_text())["started_utc"][:10]
    tracked = (end_to_end["repo"] / "provenance" / "exploratory"
               / f"v10_design_evaluation_{date.replace('-', '')}_outputs.sha256")
    listed = dict(line.split("  ", 1)[::-1] for line in tracked.read_text().splitlines())
    files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    assert sorted(listed) == files
    assert all(_sha((root / f).read_bytes()) == digest for f, digest in listed.items())


def test_summarize_records_its_checks_observed_values_and_head(
    synthetic: Synthetic, end_to_end: dict[str, Any]
) -> None:
    """#1305: summary.json keeps what summarize's c01-c03 observed, including its HEAD.

    The plan's c02 says HEAD is recorded, and the amendments say summarize's c01-c03 results go
    into summary.json. Before #1305 only their pass/fail flags did, so no output recorded the
    revision summarize ran at.
    """
    content = json.loads((end_to_end["summary"] / "summary.json").read_text())
    head = _git(end_to_end["repo"], "rev-parse", "HEAD").strip()
    checks = content["summarize_checks"]
    assert list(checks) == ["c01_plan", "c02_tree", "c03_hashes"]
    assert all(entry["passed"] is True for entry in checks.values())
    assert content["gates"]["summarize"] == {name: True for name in checks}
    plan = checks["c01_plan"]["observed"]
    assert plan["path"] == de.PLAN_RELPATH and plan["sha256"] == plan["pin"] == synthetic.pin
    assert plan["amendments"] == {"path": de.AMENDMENTS_RELPATH, "pin": None, "present": False}
    tree = checks["c02_tree"]["observed"]
    assert tree["head"] == head and tree["clean"] is True
    rows = checks["c03_hashes"]["observed"]["inputs"]
    assert rows and all(row["ok"] and row["observed_sha256"] == row["expected_sha256"] for row in rows)
    assert content["summarize_code_revision"] == head == content["code_revision"]
    assert content["same_code_revision_as_full"] is True
    assert content["summarize_checks_not_run"] == {}


def test_summarize_without_a_data_root_says_c03_did_not_run(synthetic: Synthetic, tmp_path: Path) -> None:
    """#1305: an absent check is named as not run, not silently left out."""
    repo = _copy_repo(synthetic, tmp_path)
    out = tmp_path / "out"
    runner.run_canary(_context(synthetic, repo, out))
    runner.run_full(_context(synthetic, repo, out))
    ctx = dataclasses.replace(_context(synthetic, repo, out), data_root=None)
    content = json.loads((runner.run_summarize(ctx) / "summary.json").read_text())
    assert list(content["summarize_checks"]) == ["c01_plan", "c02_tree"]
    assert content["summarize_checks_not_run"] == {"c03_hashes": "no --data-root"}


def test_summarize_applies_the_amendments_half_of_c01_and_records_its_own_head(
    synthetic: Synthetic, tmp_path: Path
) -> None:
    """#1305, #1312: summarize's c01 checks the amendments pin, as canary's and full's c01 do (A5).

    A file without a pin stops summarize at c01 before summary/ exists. With the pin set, as in
    production, summarize records the pin and the file. The commit made after the full run
    moves HEAD, so summarize's own HEAD must differ from the full run's code revision.
    """
    repo = _copy_repo(synthetic, tmp_path)
    out = tmp_path / "out"
    runner.run_canary(_context(synthetic, repo, out))
    runner.run_full(_context(synthetic, repo, out))
    full_head = _git(repo, "rev-parse", "HEAD").strip()
    path = repo / de.AMENDMENTS_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("amendments: []\n")
    _git(repo, "add", de.AMENDMENTS_RELPATH)
    _git(repo, "commit", "-q", "-m", "an amendments file")
    with pytest.raises(SystemExit, match="c01_plan failed: an amendments file exists"):
        runner.run_summarize(_context(synthetic, repo, out))
    assert not (out / "summary").exists()
    last = _deviations(out)[-1]
    assert last["kind"] == "gate_failure" and last["description"] == "c01_plan"
    pin = _sha(path.read_bytes())
    pinned = dataclasses.replace(_context(synthetic, repo, out), amendments_pin=pin)
    content = json.loads((runner.run_summarize(pinned) / "summary.json").read_text())
    head = _git(repo, "rev-parse", "HEAD").strip()
    assert head != full_head == content["code_revision"]
    checks = content["summarize_checks"]
    assert checks["c01_plan"]["observed"]["amendments"] == {
        "path": de.AMENDMENTS_RELPATH, "pin": pin, "present": True}
    assert checks["c02_tree"]["observed"]["head"] == content["summarize_code_revision"] == head
    assert content["same_code_revision_as_full"] is False


@pytest.mark.parametrize("cause", ["tracked_manifest", "missing_full_file", "unknown_date", "unreadable_canary"])
def test_summarize_refuses_before_creating_its_directory(
    synthetic: Synthetic, tmp_path: Path, cause: str
) -> None:
    """#1312, #1313: summarize's later refusals come before summary/ exists, with one gate_failure.

    Each used to stop summarize after it had created summary/ (or, for the unreadable canary
    record, to log an incident there), leaving summary/ behind. Each cause is set up after a
    complete canary and full run, so only the refusal under test can stop summarize.
    """
    repo = _copy_repo(synthetic, tmp_path)
    out = tmp_path / "out"
    runner.run_canary(_context(synthetic, repo, out))
    runner.run_full(_context(synthetic, repo, out))
    canary_meta = out / "canary" / "attempt_1" / "run_metadata.json"
    expected: type[BaseException] = SystemExit
    if cause == "tracked_manifest":
        date = json.loads(canary_meta.read_text())["started_utc"][:10].replace("-", "")
        tracked = repo / "provenance" / "exploratory" / f"v10_design_evaluation_{date}_outputs.sha256"
        tracked.parent.mkdir(parents=True, exist_ok=True)
        tracked.write_text("an earlier manifest\n")
        _git(repo, "add", str(tracked.relative_to(repo)))
        _git(repo, "commit", "-q", "-m", "a tracked manifest for this date")
    elif cause == "missing_full_file":
        plan = yaml.safe_load((repo / de.PLAN_RELPATH).read_text())
        relative = runner.expected_full_files(plan)[0]
        (out / "full" / relative).unlink()
        manifest = out / "full" / "outputs_manifest.sha256"
        lines = manifest.read_text().splitlines(keepends=True)
        manifest.write_text("".join(line for line in lines if not line.rstrip("\n").endswith(f"  {relative}")))
    elif cause == "unknown_date":
        canary_meta.unlink()  # the root "out" has no date suffix to fall back on
    else:
        canary_meta.write_text("{")
        expected = ValueError
    before = len(_deviations(out))
    with pytest.raises(expected):
        runner.run_summarize(_context(synthetic, repo, out))
    assert not (out / "summary").exists()
    added = _deviations(out)[before:]
    assert [(d["kind"], d["description"]) for d in added] == [
        ("gate_failure", "summarize refused before creating its directory")]


def test_existing_stage_directories_are_never_overwritten(synthetic: Synthetic, end_to_end: dict[str, Any],
                                                         tmp_path: Path) -> None:
    repo, out_a, out_b = end_to_end["repo"], end_to_end["out_a"], end_to_end["out_b"]
    before = _tree_hash(out_a)
    with pytest.raises(SystemExit, match="overwrite"):
        runner.run_full(_context(synthetic, repo, out_a))
    with pytest.raises(SystemExit, match="overwrite"):
        runner.run_summarize(_context(synthetic, repo, out_a))
    assert _tree_hash(out_a) == before
    first = _tree_hash(out_b / "canary" / "attempt_1")
    # summarize committed nothing, so the first repository now holds an untracked manifest.
    second = runner.run_canary(_context(synthetic, _copy_repo(synthetic, tmp_path), out_b))
    assert second == out_b / "canary" / "attempt_2"
    assert _tree_hash(out_b / "canary" / "attempt_1") == first


def test_a_refused_full_or_summarize_leaves_no_stage_directory_and_can_be_retried(
    synthetic: Synthetic, tmp_path: Path
) -> None:
    """Review of the implementation: c01-c03 refuse before full/ or summary/ exists."""
    repo = _copy_repo(synthetic, tmp_path)
    out = tmp_path / "out"
    runner.run_canary(_context(synthetic, repo, out))
    draft = repo / "draft.md"
    draft.write_text("an uncommitted report draft\n")
    with pytest.raises(SystemExit, match="not clean"):
        runner.run_full(_context(synthetic, repo, out))
    assert not (out / "full").exists() and _deviations(out)[-1]["kind"] == "gate_failure"
    draft.unlink()
    full = runner.run_full(_context(synthetic, repo, out))
    assert (full / "outputs_manifest.sha256").is_file()
    draft.write_text("again\n")
    with pytest.raises(SystemExit, match="not clean"):
        runner.run_summarize(_context(synthetic, repo, out))
    assert not (out / "summary").exists()
    draft.unlink()
    assert (runner.run_summarize(_context(synthetic, repo, out)) / "summary.json").is_file()


def test_a_canary_whose_reproduction_fails_still_finishes_under_strict_failures(
    synthetic: Synthetic, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The c11 alternative needs a finished attempt; strict mode raises only in the full run."""
    monkeypatch.setenv("MGA_STRICT_FAILURES", "1")
    repo = _copy_repo(synthetic, tmp_path)
    out = tmp_path / "out"
    ctx = _context(synthetic, repo, out)
    ctx = dataclasses.replace(ctx, recorded={**ctx.recorded, "v10": float(ctx.recorded["v10"]) * 1.01})
    with pytest.raises(SystemExit, match="did not pass"):
        runner.run_canary(ctx)
    attempt = out / "canary" / "attempt_1"
    check = json.loads((attempt / "canary_check.json").read_text())
    assert check["passed"] is False and check["c11_passed"] is False
    assert (attempt / "run_metadata.json").is_file()
    assert any(d["kind"] == "gate_failure" and d["description"] == "c11_reproduction" for d in _deviations(out))


def _mutated(synthetic: Synthetic, base: Path, files: dict[str, bytes]) -> tuple[Path, Path, str]:
    """A copy of the synthetic data root with some inputs replaced, and a plan pinning them."""
    data_root = Path(shutil.copytree(synthetic.data_root, base / "data_root"))
    plan = _write_inputs(data_root, synthetic.plan, files)
    repo, pin = _repo_with_plan(base, plan)
    return data_root, repo, pin


@pytest.mark.parametrize("target", ["input", "member", "archive"])
def test_any_changed_byte_stops_the_run_before_any_metric(synthetic: Synthetic, tmp_path: Path,
                                                          target: str) -> None:
    data_root, repo, pin = _mutated(synthetic, tmp_path, {})
    plan_inputs = synthetic.plan["inputs"]
    if target == "input":
        path = data_root / plan_inputs["r1_plate2"]["path"]
        payload = bytearray(path.read_bytes())
        payload[-3] ^= 0x01
        path.write_bytes(bytes(payload))
    else:
        path = data_root / plan_inputs["m0129_archive"]["path"]
        if target == "archive":
            payload = bytearray(path.read_bytes())
            payload[len(payload) // 2] ^= 0x01
            path.write_bytes(bytes(payload))
        else:
            matrix = bytearray(synthetic.files["m0129_matrix"])
            matrix[-2] = ord("7") if matrix[-2] != ord("7") else ord("3")
            archive = _archive({f"{MEMBER_DIR}/design_matrix_v10.csv": bytes(matrix),
                                f"{MEMBER_DIR}/factors_v10.json": synthetic.files["m0129_factors"],
                                f"{MEMBER_DIR}/candidate_points_v10.csv": synthetic.files["m0129_pool"]})
            data_root, repo, pin = _mutated(synthetic, tmp_path / "member", {"m0129_archive": archive})
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="c03_hashes"):
        runner.run_canary(_context(synthetic, repo, out, data_root=data_root, pin=pin))
    attempt = out / "canary" / "attempt_1"
    assert _metric_dirs(attempt) == []
    checks = json.loads((attempt / "checks.json").read_text())
    assert checks["c03_hashes"]["passed"] is False and "c04_archive_members" not in checks
    assert _deviations(out)[-1]["kind"] == "gate_failure"


def test_a_swapped_factor_header_stops_the_run_before_any_metric(synthetic: Synthetic, tmp_path: Path) -> None:
    swapped = ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Methanol", "Succinate", "PQQ"]
    payload = _matrix_csv(synthetic.matrices["v10"], header=swapped)
    data_root, repo, pin = _mutated(synthetic, tmp_path, {"v10_matrix": payload})
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="c05_factor_order"):
        runner.run_canary(_context(synthetic, repo, out, data_root=data_root, pin=pin))
    assert _metric_dirs(out / "canary" / "attempt_1") == []


def test_an_identity_check_failure_stops_before_any_criterion_scale_file(
    synthetic: Synthetic, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(de, "IDENTITY_EXPONENT", 1.0 / 6.0)
    repo = _copy_repo(synthetic, tmp_path)
    out = tmp_path / "out"
    with pytest.raises(SystemExit, match="identity"):
        runner.run_canary(_context(synthetic, repo, out))
    assert list(out.rglob("criterion_scale.tsv")) == []
    assert _metric_dirs(out / "canary" / "attempt_1") == []
    assert _deviations(out)[-1]["kind"] == "gate_failure"


def test_outputs_under_the_data_root_are_refused(synthetic: Synthetic, tmp_path: Path) -> None:
    repo = _copy_repo(synthetic, tmp_path)
    data_root = Path(shutil.copytree(synthetic.data_root, tmp_path / "data_root"))
    before = _tree_hash(data_root)
    with pytest.raises(SystemExit, match="data-root"):
        runner.run_canary(_context(synthetic, repo, data_root / "outputs" / "x", data_root=data_root))
    assert _tree_hash(data_root) == before

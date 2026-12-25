#!/usr/bin/env python3
"""Execute the deterministic closure of a provenance manifest and verify it.

Every `ReplaySpec` in a manifest is a claim: *run this command in this
environment and you will get these bytes back*. Until the command is actually
run, that claim is structural — which is why every spec ships with
``verification_status: NOT_ATTEMPTED``. This script discharges the claim.

For each activity in the deterministic closure, in dependency order:

1. **Back up** every directory the step writes into. The replay targets are the
   artifacts of record, including files under ``data/``; a crashing or partial
   run must not damage them.
2. **Run** the recorded command with a timeout.
3. **Compare** each expected output against its recorded SHA256 using the
   activity's declared ``comparison_method``. An output named in the spec's
   ``key_exclusions`` is instead compared with its pinned recorded file exactly,
   with only the declared keys left out; the receipt records the declaration it ran
   under (#2198, #2215).
4. **Restore** the backups unconditionally, so the working tree is byte-identical
   to how it started whether the replay passed, failed, or crashed. This covers the
   declared write targets only; a write anywhere else is not undone. The restore
   copies the backup beside the target, checks the copy and swaps it in by rename; if
   that fails nothing is deleted and the run stops. From the moment a step's backup is
   complete until its targets are restored, the checkout holds a record that the step
   is not restored; while any such record exists no replay starts (#2253). Each step
   first checks that there is free space for its copies. The checksum
   block the round-1 analysis appends is sent to a scratch log named in
   ``MGA_CHECKSUM_MANIFEST``, so a replay never writes the shared
   ``data/checksums.txt`` unless its command names that file (#2225, #2231, #2233).

Results are written to a sidecar, ``data/provenance/replay_results.json``, which
``build_provenance_manifest.py`` reads to stamp ``verification_status`` into the
manifests. The sidecar — not a hand-edit — is the source of truth, so the
manifests stay fully generated.

Usage::

    uv run python scripts/run_provenance_replay.py                  # all steps
    uv run python scripts/run_provenance_replay.py --dry-run        # plan only
    uv run python scripts/run_provenance_replay.py --only act:r2_pareto
    uv run python scripts/run_provenance_replay.py --skip act:r1_design_generation
    uv run python scripts/run_provenance_replay.py --status         # stamps only; runs nothing
"""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from microgrowagents.provenance.manifest import (  # noqa: E402
    build_replay_plan,
    load_manifest,
    sha256_file,
)
from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance  # noqa: E402
from microgrowagents.provenance.replay_code import (  # noqa: E402
    CODE_HASH_SCHEME, NOT_RESTORED_DIR, bound_sources_sha256, command_code_sha256,
    exclusion_declaration, key_exclusion_problems, replay_record_is_running,
    unrestored_replay_records,
)
from microgrowagents.utils.checksums import CHECKSUM_MANIFEST_ENV  # noqa: E402

MANIFEST_DIR = REPO_ROOT / "data" / "provenance"
RESULTS_PATH = MANIFEST_DIR / "replay_results.json"
# System temp, not a hardcoded session path (#414/N2): the previous value was a
# session-specific agent scratchpad baked into the tracked script — backups of
# artifacts of record landed in a directory another session's cleanup could
# remove mid-replay.
BACKUP_ROOT = Path(tempfile.gettempdir()) / "mga_replay_backups"
#: Exit code of a run whose restore failed. `just verify-provenance-replay` does not
#: rebuild the manifests after it, since the tree is not as it began.
RESTORE_FAILED_EXIT = 3
#: Exit code of a run stopped by a refused step (no free space, a record that cannot be
#: written). Nothing ran, so there is nothing to stamp; the recipe does not rebuild after
#: it either, since a nearly full disk is no place to rewrite the manifests (#2266).
REFUSED_EXIT = 4
#: Free space a step needs beyond its copies, on the checkout's volume and the backups'.
FREE_SPACE_MARGIN_BYTES = 256 * 1024 * 1024
DEFAULT_TIMEOUT_S = 900


@dataclass
class OutputComparison:
    entity_id: str
    path: Optional[str]
    method: str
    status: str  # MATCH | MISMATCH | MISSING | NO_BASELINE | UNTOUCHED
    detail: str = ""
    #: Keys left out of this output's comparison under the spec's key_exclusions (#2198).
    #: Empty when the output was compared whole, including when its bytes matched.
    excluded_keys: list[str] = field(default_factory=list)
    #: The pinned sha256 of the recorded file a key-exclusion comparison was made
    #: against (#2202). None for outputs compared without an exclusion.
    recorded_sha256: Optional[str] = None


@dataclass
class StepResult:
    activity_id: str
    label: str
    command: str
    comparison_method: str
    status: str  # VERIFIED | FAILED | ERROR | SKIPPED
    duration_s: float = 0.0
    exit_code: Optional[int] = None
    outputs: list[OutputComparison] = field(default_factory=list)
    message: str = ""
    code_sha256: Optional[str] = None
    code_hash_scheme: str = CODE_HASH_SCHEME
    #: The spec's bound_source_files and their digest when the replay ran (#2198).
    bound_source_files: list[str] = field(default_factory=list)
    bound_sources_sha256: Optional[str] = None
    #: The key-exclusion declaration the replay ran under: entity, keys and pin, in the
    #: canonical form ``stamp_replay_outcomes`` compares with the current one (#2215).
    key_exclusions: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------


def _read_table(path: Path):
    import pandas as pd

    sep = "\t" if path.suffix.lower() in (".tsv", ".txt") else ","
    return pd.read_csv(path, sep=sep)


def compare_numeric(path: Path, baseline_sha: str, rtol: float, atol: float) -> OutputComparison:
    """Numeric columns within tolerance; non-numeric must match exactly.

    A NUMERIC_TOLERANCE step whose bytes happen to match is still a pass — we
    check that first and only fall back to a column-wise comparison, which needs
    the pre-replay copy of the file.
    """
    if sha256_file(path) == baseline_sha:
        return OutputComparison("", str(path), "NUMERIC_TOLERANCE", "MATCH", "bytewise identical")
    return OutputComparison(
        "", str(path), "NUMERIC_TOLERANCE", "MISMATCH",
        "bytes differ; column-wise tolerance check requires the pre-replay copy "
        "(recorded below by the caller)",
    )


def _load_structured(path: Path):
    import json

    import yaml

    text = path.read_text()
    return json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)


def _structured_diff(a: Any, b: Any, rtol: float, atol: float, where: str = "") -> list[str]:
    """Recursively compare parsed YAML/JSON, allowing numeric tolerance."""
    if isinstance(a, dict) and isinstance(b, dict):
        diffs = [f"{where}: keys differ"] if set(a) != set(b) else []
        for k in sorted(set(a) & set(b)):
            diffs += _structured_diff(a[k], b[k], rtol, atol, f"{where}.{k}" if where else str(k))
        return diffs
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{where}: length {len(b)} -> {len(a)}"]
        out: list[str] = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += _structured_diff(x, y, rtol, atol, f"{where}[{i}]")
        return out
    if isinstance(a, bool) or isinstance(b, bool):
        return [] if a == b else [f"{where}: {b!r} -> {a!r}"]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) <= atol + rtol * abs(b):
            return []
        return [f"{where}: {b!r} -> {a!r}"]
    return [] if a == b else [f"{where}: {b!r} -> {a!r}"]


def _relocated_validation_schema_sha(
    entity_id: str, current: Any, previous: Any, method: str
) -> str | None:
    """Prove one known schema-reference relocation from the files' current bytes.

    This is not a general path normalization. Missing historical references or
    different schema bytes remain unproved, as do references outside the active
    checkout's expected schema location.
    """
    if (
        entity_id != "ent:r1_design_validation"
        or method != "NUMERIC_TOLERANCE"
        or not isinstance(current, dict)
        or not isinstance(previous, dict)
    ):
        return None
    new_value, old_value = current.get("schema_path"), previous.get("schema_path")
    if not isinstance(new_value, str) or not isinstance(old_value, str) or new_value == old_value:
        return None
    relative = Path("src/microgrowagents/schema/experimental_design_schema.yaml")
    new_schema, old_schema = Path(new_value), Path(old_value)
    if any(
        not path.is_absolute() or path.parts[-len(relative.parts):] != relative.parts
        for path in (new_schema, old_schema)
    ):
        return None
    try:
        expected = (REPO_ROOT / relative).resolve()
        if (
            not expected.is_relative_to(REPO_ROOT.resolve())
            or new_schema.resolve() != expected
            or not new_schema.is_file()
            or not old_schema.is_file()
        ):
            return None
        observed_sha = sha256_file(new_schema)
        return observed_sha if observed_sha == sha256_file(old_schema) else None
    except OSError:
        return None


def _compare_structured(
    entity_id: str, path: Path, baseline_copy: Optional[Path], method: str, rtol: float, atol: float
) -> OutputComparison:
    """YAML/JSON outputs compared as parsed structures, not as text.

    A generator that writes a wall-clock ``generation_date`` or a different float
    repr produces different bytes for an identical result; comparing the parsed
    structure separates those from real numeric divergence.
    """
    if baseline_copy is None or not baseline_copy.exists():
        return OutputComparison(entity_id, str(path), method, "MISMATCH", "no pre-replay copy to compare")
    try:
        current, previous = _load_structured(path), _load_structured(baseline_copy)
        schema_sha = _relocated_validation_schema_sha(entity_id, current, previous, method)
        if schema_sha:
            # Compare a temporary structure; neither retained report is rewritten.
            current = {**current, "schema_path": previous["schema_path"]}
        diffs = _structured_diff(current, previous, rtol, atol)
    except Exception as exc:  # noqa: BLE001
        return OutputComparison(entity_id, str(path), method, "MISMATCH", f"parse failed: {exc}")
    proof = f"verified relocated schema_path with identical schema SHA-256 {schema_sha}; " if schema_sha else ""
    if not diffs:
        return OutputComparison(entity_id, str(path), method, "MATCH", proof + f"structurally equal within rtol={rtol}")
    # Fields that record WHEN or HOW LONG, not WHAT. A design whose every factor
    # value and optimality criterion match is reproduced, even if the optimiser
    # happened to take 16 s longer this time.
    volatile = {
        "generation_date", "validation_timestamp", "timestamp", "generated_at", "date",
        "optimization_time_seconds", "runtime_seconds", "elapsed_seconds", "duration_seconds",
    }
    substantive = [d for d in diffs if d.split(":")[0].split(".")[-1].split("[")[0] not in volatile]
    if not substantive:
        return OutputComparison(entity_id, str(path), method, "MATCH", proof + f"differs only in timestamps ({len(diffs)} field(s))")
    return OutputComparison(entity_id, str(path), method, "MISMATCH", "; ".join(substantive[:3]))


_STRUCTURED_SUFFIXES = (".yaml", ".yml", ".json")


class StrictLoadError(ValueError):
    """A YAML/JSON construct the key-exclusion comparison refuses (#2199 review).

    Subclass names are what a mismatch reports, so no file content is ever quoted.
    """


class DuplicateKeyError(StrictLoadError):
    """Two equal keys in one mapping: parsers keep the last, line readers the first."""


class AnchorOrAliasError(StrictLoadError):
    """A YAML anchor, alias or merge key: one node reachable by two paths."""


class NonStringKeyError(StrictLoadError):
    """A mapping key that is not a string: ``1`` and ``true`` look up as equal."""


class NonStandardConstantError(StrictLoadError):
    """``NaN`` or ``Infinity`` in a JSON file, which JSON does not allow."""


class ExplicitTagError(StrictLoadError):
    """An explicit YAML tag: ``!!float {=: 1, x: 2}`` loads as ``1``, ``!!set`` drops
    values, and ``!!pairs`` builds tuples (#2216)."""


def _load_strict(path: Path) -> Any:
    """Parse a YAML/JSON output for the key-exclusion comparison, refusing ambiguity.

    Duplicate keys, anchors, aliases, merge keys, explicit tags, non-string mapping
    keys and non-standard JSON constants all raise a ``StrictLoadError`` subclass.
    Plain scalars keep PyYAML's YAML 1.1 typing, so ``no`` and ``false`` load alike;
    values are compared as this loader reads them (#2220).
    """
    text = path.read_text()
    if path.suffix.lower() == ".json":
        def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
            mapping: dict[str, Any] = {}
            for key, value in items:
                if key in mapping:
                    raise DuplicateKeyError()
                mapping[key] = value
            return mapping

        def constant(_name: str) -> Any:
            raise NonStandardConstantError()

        return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)

    import yaml

    for event in yaml.parse(text, Loader=yaml.SafeLoader):
        if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None) is not None:
            raise AnchorOrAliasError()
        if getattr(event, "tag", None) is not None:
            raise ExplicitTagError()

    class StrictLoader(yaml.SafeLoader):
        def construct_mapping(self, node: Any, deep: bool = False) -> Any:
            seen: list[str] = []
            for key_node, _value in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    raise AnchorOrAliasError()
                key = self.construct_object(key_node, deep=True)
                if not isinstance(key, str):
                    raise NonStringKeyError()
                if key in seen:
                    raise DuplicateKeyError()
                seen.append(key)
            return super().construct_mapping(node, deep=deep)

    return yaml.load(text, Loader=StrictLoader)  # noqa: S506 - a SafeLoader subclass


def _split_key(key: str) -> tuple[str, ...]:
    return tuple(key.split("."))


def _lookup(document: Any, key: str) -> tuple[bool, Any]:
    """Whether a dotted key exists in a parsed document, and its value if so."""
    node = document
    for part in _split_key(key):
        if not isinstance(node, dict) or part not in node:
            return False, None
        node = node[part]
    return True, node


def _render(trail: tuple[Any, ...]) -> str:
    text = ""
    for part in trail:
        text += f"[{part}]" if isinstance(part, int) else (f".{part}" if text else str(part))
    return text or "<document>"


def _differing_paths(current: Any, recorded: Any, skip: frozenset = frozenset(),
                     trail: tuple[Any, ...] = ()) -> list[str]:
    """Paths at which two parsed documents differ, exactly and type-strictly.

    Unlike ``_structured_diff`` there is no numeric tolerance and no timestamp
    allow-list. Paths in ``skip`` are left out without changing either document. Only
    paths that exist in the recorded document are named; keys found only in the
    regenerated one are counted, since a rendering error can turn text into a key. No
    value is ever returned: a sidecar's text fields can carry attribution, and a
    mismatch detail travels into replay_results.json and from there into the
    manifests' known_obstacles (#2205).
    """
    if isinstance(current, dict) and isinstance(recorded, dict):
        out: list[str] = []
        for key in sorted(recorded):
            child = trail + (key,)
            if child in skip:
                continue
            if key not in current:
                out.append(_render(child))
            else:
                out += _differing_paths(current[key], recorded[key], skip, child)
        added = sum(1 for key in current if key not in recorded and trail + (key,) not in skip)
        if added:
            out.append(f"{_render(trail)}: {added} key(s) not in the recorded file")
        return out
    if isinstance(current, list) and isinstance(recorded, list):
        if len(current) != len(recorded):
            return [_render(trail)]
        out = []
        for index, (new, old) in enumerate(zip(current, recorded)):
            out += _differing_paths(new, old, skip, trail + (index,))
        return out
    # repr too: equal datetimes can carry different offsets, and 0.0 == -0.0 (#2220).
    if type(current) is type(recorded) and current == recorded and repr(current) == repr(recorded):
        return []
    return [_render(trail)]


def compare_with_key_exclusion(
    entity_id: str,
    path: Path,
    recorded_sha256: Optional[str],
    baseline_copy: Optional[Path],
    method: str,
    keys: list[str],
) -> OutputComparison:
    """Compare a YAML/JSON output with its pinned recorded file, leaving out declared keys.

    Added for #2198 and tightened after the review of PR #2199. The rule is narrow on
    purpose:

    - the comparison is with the file whose sha256 the exclusion pins
      (``recorded_sha256``), not with the manifest's hash of whatever is on disk, so a
      re-rendered file cannot become its own baseline (#2202). The pre-replay copy
      must have that hash before anything else is compared (#2217);
    - identical bytes then pass, and no key is reported as left out;
    - both files must parse without duplicate keys, anchors, aliases, merge keys,
      explicit tags, non-string mapping keys or non-standard JSON constants (#2204,
      #2207, #2209, #2216);
    - every declared key must exist in both files, with the same value type (#2208);
    - everything else must be equal exactly: same structure, same types, same values
      and the same repr, with no numeric tolerance. Key order and YAML layout are not
      compared, and scalars are compared as PyYAML reads them (#2220).

    Only paths from the recorded file and declared key names are reported, never values.
    """
    def result(status: str, detail: str, excluded: Optional[list[str]] = None) -> OutputComparison:
        return OutputComparison(entity_id, str(path), method, status, detail,
                                list(excluded or []), recorded_sha256)

    if not path.exists():
        return result("MISSING", "replay did not produce it")
    if not recorded_sha256:
        return result("NO_BASELINE", "the key exclusion pins no recorded_sha256")
    if path.suffix.lower() not in _STRUCTURED_SUFFIXES:
        return result("MISMATCH", "a key exclusion applies only to YAML or JSON outputs")
    if baseline_copy is None or not baseline_copy.exists() or sha256_file(baseline_copy) != recorded_sha256:
        return result("MISMATCH", "the pre-replay copy is not the file the exclusion pins as "
                                  "recorded_sha256, so the declared keys cannot be checked "
                                  "against the record")
    if sha256_file(path) == recorded_sha256:
        return result("MATCH", "bytewise identical")
    try:
        current = _load_strict(path)
    except Exception as exc:  # noqa: BLE001 - report the failure class, not the content
        return result("MISMATCH", f"the regenerated file cannot be compared: {type(exc).__name__}")
    try:
        recorded = _load_strict(baseline_copy)
    except Exception as exc:  # noqa: BLE001 - report the failure class, not the content
        return result("MISMATCH", f"the recorded file cannot be compared: {type(exc).__name__}")
    found = {key: (_lookup(current, key), _lookup(recorded, key)) for key in keys}
    absent = [key for key, (_new, old) in found.items() if not old[0]]
    if absent:
        return result("MISMATCH", f"declared key(s) absent from the recorded file: {', '.join(absent)}")
    dropped = [key for key, (new, _old) in found.items() if not new[0]]
    if dropped:
        return result("MISMATCH", f"declared key(s) absent from the regenerated file: {', '.join(dropped)}")
    retyped = [key for key, (new, old) in found.items() if type(new[1]) is not type(old[1])]
    if retyped:
        return result("MISMATCH", f"declared key(s) changed type: {', '.join(retyped)}")
    differing = _differing_paths(current, recorded, frozenset(_split_key(key) for key in keys))
    if differing:
        shown = "; ".join(differing[:5]) + (f" and {len(differing) - 5} more" if len(differing) > 5 else "")
        return result("MISMATCH", f"differs outside the declared keys ({', '.join(keys)}) at: {shown}", keys)
    return result("MATCH", f"equal with the declared keys left out: {', '.join(keys)}", keys)


def compare_output(
    entity_id: str,
    path: Path,
    baseline_sha: Optional[str],
    baseline_copy: Optional[Path],
    method: str,
    rtol: float,
    atol: float,
) -> OutputComparison:
    if not path.exists():
        return OutputComparison(entity_id, str(path), method, "MISSING", "replay did not produce it")
    if not baseline_sha:
        return OutputComparison(entity_id, str(path), method, "NO_BASELINE", "no recorded sha256")

    actual = sha256_file(path)
    if actual == baseline_sha:
        return OutputComparison(entity_id, str(path), method, "MATCH", "bytewise identical")

    if method == "BYTEWISE":
        return OutputComparison(entity_id, str(path), method, "MISMATCH", f"sha256 {actual[:12]}… != recorded {baseline_sha[:12]}…")

    if baseline_copy is None or not baseline_copy.exists():
        return OutputComparison(entity_id, str(path), method, "MISMATCH", "bytes differ and no pre-replay copy to compare numerically")

    if path.suffix.lower() in (".yaml", ".yml", ".json"):
        return _compare_structured(entity_id, path, baseline_copy, method, rtol, atol)

    try:
        import numpy as np
        import pandas as pd

        new, old = _read_table(path), _read_table(baseline_copy)
        if list(new.columns) != list(old.columns) or new.shape != old.shape:
            return OutputComparison(entity_id, str(path), method, "MISMATCH", f"shape/columns differ: {old.shape}->{new.shape}")

        if method == "SET_EQUALITY":
            key = new.columns[0]
            same = set(new[key].astype(str)) == set(old[key].astype(str))
            return OutputComparison(entity_id, str(path), method, "MATCH" if same else "MISMATCH", f"key column '{key}' set comparison")

        if method == "RANK_ORDER":
            key = new.columns[0]
            same = list(new[key].astype(str)) == list(old[key].astype(str))
            return OutputComparison(entity_id, str(path), method, "MATCH" if same else "MISMATCH", f"key column '{key}' order comparison")

        # NUMERIC_TOLERANCE
        worst, worst_col = 0.0, ""
        for col in new.columns:
            if pd.api.types.is_numeric_dtype(new[col]) and pd.api.types.is_numeric_dtype(old[col]):
                a, b = new[col].to_numpy(float), old[col].to_numpy(float)
                both_nan = np.isnan(a) & np.isnan(b)
                if not np.allclose(a[~both_nan], b[~both_nan], rtol=rtol, atol=atol, equal_nan=True):
                    denom = np.maximum(np.abs(b[~both_nan]), 1e-30)
                    d = float(np.nanmax(np.abs(a[~both_nan] - b[~both_nan]) / denom))
                    if d > worst:
                        worst, worst_col = d, col
            elif not new[col].astype(str).equals(old[col].astype(str)):
                return OutputComparison(entity_id, str(path), method, "MISMATCH", f"non-numeric column '{col}' differs")
        if worst == 0.0:
            return OutputComparison(entity_id, str(path), method, "MATCH", f"within rtol={rtol}, atol={atol}")
        return OutputComparison(entity_id, str(path), method, "MISMATCH", f"column '{worst_col}' max rel dev {worst:.3e} > rtol {rtol}")
    except Exception as exc:  # noqa: BLE001 - comparison must never mask a real result
        return OutputComparison(entity_id, str(path), method, "MISMATCH", f"comparison failed: {exc}")


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


def write_targets(entities: dict, generated: tuple[str, ...]) -> list[Path]:
    """Directories a step writes into, deduplicated to their common parents."""
    dirs: set[Path] = set()
    for eid in generated:
        p = entities.get(eid, {}).get("path")
        if p:
            dirs.add((REPO_ROOT / p).parent)
    minimal: list[Path] = []
    for d in sorted(dirs, key=lambda x: len(x.parts)):
        if not any(str(d).startswith(str(m) + "/") or d == m for m in minimal):
            minimal.append(d)
    return minimal


class RestoreFailed(RuntimeError):
    """A write target could not be restored from its backup. The backup is untouched."""

    def __init__(self, original: Path, backup: Path, reason: str) -> None:
        self.original, self.backup, self.reason = Path(original), Path(backup), reason
        #: The step's result so far, set by run_step: the receipt must keep the bound-source
        #: digest and the key-exclusion declaration the step ran under (#2265).
        self.result: Optional["StepResult"] = None
        super().__init__(
            f"could not restore {self.original} from {self.backup}: {reason}. The backup "
            f"at {self.backup} holds the pre-replay files and was not changed. Copy it "
            "somewhere durable first (the system may clear its temporary directory), then "
            "restore the target from it by hand and remove the step's record under "
            f"{NOT_RESTORED_DIR}."
        )


class StepRefused(RuntimeError):
    """A step did not start. Nothing was run or copied, and it is not a replay result."""


def step_backup_dir(activity_id: str) -> Path:
    """This checkout's backup directory for one step.

    Keyed by the checkout's path: two checkouts replaying the same step must not share
    a directory, or one would delete the other's backup (#2263).
    """
    checkout = hashlib.sha256(str(REPO_ROOT.resolve()).encode()).hexdigest()[:12]
    return BACKUP_ROOT / checkout / activity_id.replace(":", "_")


def not_restored_record(activity_id: str) -> Path:
    return REPO_ROOT / NOT_RESTORED_DIR / (activity_id.replace(":", "_") + ".txt")


def unrestored_steps() -> dict[str, str]:
    """Steps of this checkout recorded as not restored: activity id to the record's text."""
    return unrestored_replay_records(REPO_ROOT)


def free_bytes(path: Path) -> int:
    """Free space on the volume holding `path`, or its nearest existing parent."""
    probe = Path(path)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free


def _file_sizes(root: Path) -> dict[str, int]:
    return {str(p.relative_to(root)): p.stat().st_size for p in sorted(root.rglob("*")) if p.is_file()}


def _tree_differences(wanted: Path, copied: Path) -> list[str]:
    """Paths at which `copied` is not `wanted`: a file or folder on one side only, or other bytes."""
    def listing(root: Path) -> tuple[set[str], set[str]]:
        entries = sorted(root.rglob("*"))
        return ({str(p.relative_to(root)) for p in entries if p.is_file()},
                {str(p.relative_to(root)) for p in entries if p.is_dir()})

    (wanted_files, wanted_dirs), (copied_files, copied_dirs) = listing(wanted), listing(copied)
    differing = sorted((wanted_files ^ copied_files) | (wanted_dirs ^ copied_dirs))
    differing += [name for name in sorted(wanted_files & copied_files)
                  if not filecmp.cmp(wanted / name, copied / name, shallow=False)]
    return differing


def required_free_bytes(targets: list[Path]) -> int:
    """Space a step needs before it starts: two copies of its write targets, and a margin.

    One copy is the backup and one is the staging copy the restore swaps in. What the
    command itself writes is not known in advance and is left to the margin.
    """
    size = sum(sum(_file_sizes(target).values()) for target in targets if target.exists())
    return 2 * size + FREE_SPACE_MARGIN_BYTES


def restore_target(original: Path, backup: Path) -> None:
    """Put `backup` back as `original` without a moment in which files can be lost.

    The backup is copied to a folder beside the target and compared with the backup:
    the same files and folders, and the same bytes in every file. Only then is the
    target set aside and the copy renamed into place. A copy that fails or comes back
    short or different, as on a full or failing disk, leaves the target and the backup
    as they were and raises RestoreFailed (#2253, #2267).

    `original` is replaced as it is named: a link found there is set aside and removed,
    never followed, since a command may have put it there and what it points to is
    outside the write target. A target that was a link when it was backed up is passed
    here already resolved (run_step does that), so its real folder is restored and the
    link kept. The staging and set-aside folders have unique names. A set-aside folder that cannot
    be removed afterwards is reported on stderr: the restore succeeded, and the leftover
    holds the replay's output (#2264).
    """
    parent, name = original.parent, original.name
    try:
        parent.mkdir(parents=True, exist_ok=True)  # the command may have removed it (#2265)
        staging = Path(tempfile.mkdtemp(prefix=f".{name}.mga-restore-", dir=parent))
    except OSError as exc:
        raise RestoreFailed(original, backup, str(exc)) from exc
    aside = parent / f".{name}.mga-replaced-{os.getpid()}-{time.time_ns()}"
    try:
        shutil.copytree(backup, staging, dirs_exist_ok=True)
        differing = _tree_differences(backup, staging)
        if differing:
            raise OSError(f"the copy differs from the backup at {', '.join(differing[:5])}")
    except OSError as exc:  # shutil.Error is an OSError
        shutil.rmtree(staging, ignore_errors=True)
        raise RestoreFailed(
            original, backup, f"{exc}. Nothing was deleted: the target is as the replay left it"
        ) from exc
    had_original = original.exists() or original.is_symlink()
    try:
        if had_original:
            os.rename(original, aside)
    except OSError as exc:
        shutil.rmtree(staging, ignore_errors=True)
        raise RestoreFailed(
            original, backup, f"{exc}. Nothing was deleted: the target is as the replay left it"
        ) from exc
    try:
        os.rename(staging, original)
    except OSError as exc:
        where = "the target is as the replay left it"
        if had_original:
            try:
                os.rename(aside, original)
            except OSError as rollback:
                where = f"the target's files, as the replay left them, are now at {aside} ({rollback})"
        shutil.rmtree(staging, ignore_errors=True)
        raise RestoreFailed(original, backup, f"{exc}. Nothing was deleted: {where}") from exc
    if had_original:
        try:
            if aside.is_symlink():
                aside.unlink()  # the link only; what it points to is not ours to remove
            else:
                shutil.rmtree(aside)
        except OSError as exc:
            print(f"    restored {original}, but could not remove the set-aside copy {aside}: {exc}. "
                  "It holds the replay's output; remove it by hand.", file=sys.stderr)


def _write_record(record: Path, text: str) -> None:
    """Write a not-restored record whole or not at all: temporary file, then rename."""
    record.parent.mkdir(parents=True, exist_ok=True)
    temporary = record.with_name(f".{record.name}.{os.getpid()}.tmp")  # not *.txt: never read as a record
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, record)
    finally:
        temporary.unlink(missing_ok=True)


def print_status(manifests: Any) -> int:
    """Print each replay's verification stamp from built manifests; run and write nothing.

    `manifests` is (name, manifest) pairs. Returns 0 when every replay reads VERIFIED,
    1 otherwise. This is the read-only way to see which receipts are stale (#2253).
    """
    counts: dict[str, int] = {}
    for name, manifest in manifests:
        for activity in manifest.get("activities") or []:
            stamp = (activity.get("replay") or {}).get("verification_status")
            if stamp is None:
                continue
            counts[stamp] = counts.get(stamp, 0) + 1
            if stamp != "VERIFIED":
                print(f"  {stamp:<14} {activity['activity_id']}  ({name})")
    total = sum(counts.values())
    print(f"{total} replay(s): " + ", ".join(f"{count} {stamp}" for stamp, count in sorted(counts.items())))
    return 0 if set(counts) <= {"VERIFIED"} else 1


def run_step(step, entities: dict, replay: dict, timeout: int, dry_run: bool) -> StepResult:
    result = StepResult(
        activity_id=step.activity_id,
        label=step.label,
        command=step.command,
        comparison_method=step.comparison_method,
        status="SKIPPED",
    )
    expected = [e for e in replay.get("expected_outputs", []) if e in entities]
    targets = write_targets(entities, tuple(expected))

    # The declaration the replay runs under, recorded first so that even a refused
    # step's receipt carries it; stamp_replay_outcomes compares it with the declaration
    # current at build time (#2215).
    result.key_exclusions = exclusion_declaration(replay.get("key_exclusions") or [])

    # The files the result depends on besides its scripts (#2198), hashed just before
    # the command runs; a change made during the replay and reverted before the build
    # is not detected (#2212). stamp_replay_outcomes compares this digest with the
    # files as they are at build time. A declared list that cannot be hashed stops the
    # step: a receipt without its digest would read VERIFIED here and NOT_ATTEMPTED in
    # the manifest (#2206).
    bound = list(replay.get("bound_source_files") or [])
    if bound:
        result.bound_source_files = bound
        result.bound_sources_sha256 = bound_sources_sha256(bound, REPO_ROOT)
        if result.bound_sources_sha256 is None:
            result.status = "ERROR"
            result.message = ("a declared bound source file cannot be read within this "
                              "checkout: " + ", ".join(bound))
            return result

    # A malformed exclusion would loosen a comparison silently, so it stops the step
    # before anything runs, in a dry run too (#2206, #2210, #2213). It is checked after
    # the digest is recorded, so the stamp reads a refusal as FAILED (#2221). The
    # manifest verifier applies the same validator (#2223).
    problems = key_exclusion_problems(
        replay, {eid: entity.get("path") for eid, entity in entities.items()})
    if problems:
        result.status = "ERROR"
        result.message = "key_exclusions refused: " + "; ".join(problems)
        return result
    exclusions = {
        exclusion["entity"]: exclusion for exclusion in replay.get("key_exclusions") or []
    }

    if dry_run:
        result.message = f"would run; write targets: {[str(t.relative_to(REPO_ROOT)) for t in targets]}"
        return result

    backup_dir = step_backup_dir(step.activity_id)
    record = not_restored_record(step.activity_id)
    # An earlier run of this step did not restore its targets: its backup is the only
    # intact copy, and the lines below would delete it (#2253).
    if record.exists():
        raise StepRefused(
            f"{step.activity_id} is recorded as not restored ({record}). Restore its write "
            f"targets from the backup named there by hand, then remove that file."
        )
    # The record must outlive the restore of every target, so it cannot sit inside one.
    # This is the step's own error, not a refusal that stops the run: nothing that
    # refuses this step would refuse the next (#2267).
    folder = (REPO_ROOT / NOT_RESTORED_DIR).resolve()
    for target in targets:
        resolved = target.resolve()
        if resolved == folder or resolved in folder.parents or folder in resolved.parents:
            result.status = "ERROR"
            result.message = (
                f"cannot be replayed safely: it writes into {target.relative_to(REPO_ROOT)}, which "
                f"holds the not-restored record folder {NOT_RESTORED_DIR}; restoring it would "
                "delete the record. Nothing was run."
            )
            return result
    # Refuse before anything is copied, so a full disk cannot cut a backup or a restore
    # short (#2253).
    # Measured where the copies will be made: the backups' volume, and beside each
    # target's real folder, which a link may place on another volume (#2265).
    needed = required_free_bytes(targets)
    locations = [REPO_ROOT, BACKUP_ROOT]
    locations += [parent for parent in (target.resolve().parent for target in targets) if parent not in locations]
    for location in locations:
        available = free_bytes(location)
        if available < needed:
            raise StepRefused(
                f"not enough free space on the volume of {location}: "
                f"{available // 2**20} MiB free, {needed // 2**20} MiB needed for the "
                f"backup and restore copies of {step.activity_id}. Nothing was run or copied."
            )
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)

    # Snapshot pre-replay copies of the expected outputs (for tolerance comparison)
    baselines: dict[str, Path] = {}
    for eid in expected:
        p = entities[eid].get("path")
        if p and (REPO_ROOT / p).exists():
            dest = backup_dir / "_baseline" / Path(p).name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / p, dest)
            baselines[eid] = dest

    saved: list[tuple[Path, Path]] = []
    for t in targets:
        if t.exists():
            dest = backup_dir / t.relative_to(REPO_ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(t, dest, dirs_exist_ok=True)
            # Resolved now, once: a target that is a link has its real folder restored.
            # A link that the command puts there later is replaced, not followed (#2267).
            saved.append((t.resolve() if t.is_symlink() else t, dest))

    # The checksum block an analysis appends goes to a scratch log in this step's backup
    # directory, never to the shared data/checksums.txt (#2225). Restoring the shared log
    # afterwards would erase blocks other processes append meanwhile (#2231), and its
    # default path follows the installed package, not this checkout (#2233). The file must
    # not exist yet: the appender refuses an existing file that is not a checksum log.
    checksum_log = backup_dir / "checksum_log" / "checksums.txt"
    checksum_log.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, CHECKSUM_MANIFEST_ENV: str(checksum_log)}

    # The #403 vacuous-pass guard: pre-run mtimes of every expected output. A
    # command that exits 0 but writes DIFFERENTLY-NAMED files leaves the
    # recorded artifact untouched; hashing the untouched file then "verifies"
    # it against its own recorded sha — which is how act:r2_clustering_nd's
    # impossible replay command earned a BYTEWISE stamp (PR #402 review), and
    # the restore below deleted the stray files that were the evidence. A path
    # whose mtime is unchanged after the command was not produced BY the
    # command, whatever its bytes say.
    #
    # Assumptions, stated (#414/L1): a command that PLACES outputs via
    # mtime-preserving copy (cp -p / shutil.copy2 of an unchanged source)
    # would false-positive here — no recorded replay does (grep-verified;
    # 27-VERIFIED full-closure canary corroborates). Coarse-mtime filesystems
    # (FAT 2 s) could miss fast rewrites; this repo's replays run on ns-mtime
    # filesystems. The symmetric residual is accepted: a command that merely
    # touches an output without rewriting content still verifies vacuously —
    # mtime proves the command wrote the path, bytes prove what it wrote;
    # touch forges the former but cannot forge new content.
    pre_mtimes: dict[str, Optional[int]] = {}
    for eid in expected:
        p = entities[eid].get("path")
        if p:
            full = REPO_ROOT / p
            pre_mtimes[eid] = full.stat().st_mtime_ns if full.exists() else None

    # From here until every target is restored, the checkout records that this step is
    # not restored. Written by temporary file and rename, so it is whole or absent, and
    # immediately before the `try` whose `finally` restores and removes it; an interrupt
    # or a kill leaves it. A step that cannot write it does not run (#2263, #2266).
    record_text = (
        f"activity: {step.activity_id}\n"
        f"backup: {backup_dir}\n"
        f"pid: {os.getpid()}\n"
        f"host: {socket.gethostname()}\n"
        + "".join(f"target: {original}  <-  {backup}\n" for original, backup in saved)
        + f"started: {time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n"
    )
    try:
        _write_record(record, record_text + (
            "state: the replay started and its write targets are not confirmed restored. If no "
            "replay is running, restore each target from its backup by hand, then remove this file.\n"))
    except OSError as exc:
        raise StepRefused(
            f"cannot write the not-restored record {record}: {exc}. Nothing was run."
        ) from exc

    start = time.time()
    try:
        proc = subprocess.run(
            step.command, shell=True, cwd=REPO_ROOT, env=env,
            capture_output=True, text=True, timeout=timeout,
        )
        result.exit_code = proc.returncode
        result.duration_s = round(time.time() - start, 1)

        if proc.returncode != 0:
            result.status = "ERROR"
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()
            result.message = "command failed: " + (tail[-1][:300] if tail else "no output")
        else:
            for eid in expected:
                ent = entities[eid]
                p = ent.get("path")
                if not p:
                    continue
                full = REPO_ROOT / p
                pre = pre_mtimes.get(eid)
                if full.exists() and pre is not None and full.stat().st_mtime_ns == pre:
                    result.outputs.append(
                        OutputComparison(
                            eid, str(full), step.comparison_method, "UNTOUCHED",
                            "command exited 0 but did not write this path "
                            "(mtime unchanged) — the recorded command does not "
                            "produce the recorded artifact (#403)",
                        )
                    )
                    continue
                if eid in exclusions:
                    result.outputs.append(
                        compare_with_key_exclusion(
                            eid, full, exclusions[eid]["recorded_sha256"], baselines.get(eid),
                            step.comparison_method, list(exclusions[eid]["keys"]),
                        )
                    )
                    continue
                result.outputs.append(
                    compare_output(
                        eid, full, ent.get("sha256"), baselines.get(eid),
                        step.comparison_method,
                        replay.get("relative_tolerance") or 1e-6,
                        replay.get("absolute_tolerance") or 1e-9,
                    )
                )
            if not result.outputs:
                result.status = "SKIPPED"
                result.message = "no expected_outputs with recorded paths"
            elif all(o.status == "MATCH" for o in result.outputs):
                result.status = "VERIFIED"
            else:
                result.status = "FAILED"
                result.message = "; ".join(
                    f"{Path(o.path).name if o.path else o.entity_id}: {o.detail}"
                    for o in result.outputs if o.status != "MATCH"
                )
    except subprocess.TimeoutExpired:
        result.status = "ERROR"
        result.duration_s = round(time.time() - start, 1)
        result.message = f"timed out after {timeout}s"
    except Exception as exc:  # noqa: BLE001
        result.status = "ERROR"
        result.message = f"harness error: {exc}"
    finally:
        # Restore unconditionally — the working tree must end as it began. Every target
        # is attempted. A failure leaves the not-restored record in place and stops the
        # run; so does an interrupt, which skips the last line here.
        failures: list[RestoreFailed] = []
        for original, backup in saved:
            try:
                restore_target(original, backup)
            except RestoreFailed as failure:
                failures.append(failure)
        if failures:
            try:  # the whole record again, in case something removed it during the step
                _write_record(record, record_text + "state: RESTORE FAILED\n"
                              + "".join(f"{failure}\n" for failure in failures))
            except OSError as exc:  # a full disk can refuse this too; the earlier record stays
                print(f"    could not add the failure to {record}: {exc}", file=sys.stderr)
            failures[0].result = result
            raise failures[0]
        record.unlink(missing_ok=True)

    return result


def _report_unrestored() -> int:
    """Print the steps recorded as not restored; RESTORE_FAILED_EXIT if there are any, else 0."""
    unrestored = unrestored_steps()
    if not unrestored:
        return 0
    running = {name: text for name, text in unrestored.items() if replay_record_is_running(text)}
    stopped = {name: text for name, text in unrestored.items() if name not in running}
    print("\n" + "!" * 74)
    if running:
        print(f"REPLAY RUNNING — a replay is running for {len(running)} step(s) of this checkout "
              "(the process that wrote the record is alive).\nWait for it to finish; do not "
              "restore anything or remove its record.")
        for activity_id, text in running.items():
            print(f"\n[{activity_id}]\n{text.rstrip()}")
    if stopped:
        print(f"NOT RESTORED — {len(stopped)} step(s) of this checkout have write targets that "
              "are not confirmed restored, and the process that wrote the record is gone.\nNo replay runs and "
              "nothing should be rebuilt until each is restored by hand and its file under "
              f"{NOT_RESTORED_DIR} is removed.")
        for activity_id, text in stopped.items():
            print(f"\n[{activity_id}]\n{text.rstrip()}")
    print("!" * 74)
    return RESTORE_FAILED_EXIT


def _write_results(path: Path, results: dict[str, Any]) -> None:
    """Replace the receipts file by temporary file and rename, so a failed write leaves the old one."""
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(results, indent=2, sort_keys=True))
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifests", nargs="*", type=Path,
                    default=[MANIFEST_DIR / "round0_manifest.yaml", MANIFEST_DIR / "round1_manifest.yaml", MANIFEST_DIR / "round2_manifest.yaml"])
    ap.add_argument("--only", nargs="*", default=None, help="activity ids to run")
    ap.add_argument("--skip", nargs="*", default=[], help="activity ids to skip")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--output", type=Path, default=RESULTS_PATH)
    ap.add_argument("--status", action="store_true",
                    help="print each replay's verification stamp as a build would give it now; "
                         "runs no replay and writes nothing")
    args = ap.parse_args()

    if args.status:
        from microgrowagents.provenance import builder
        from microgrowagents.provenance.builder.runtime import read_only_hash_cache

        with read_only_hash_cache():  # a status must not write the hash cache under data/
            status = print_status(builder.build_all())
        return _report_unrestored() or status

    # Nothing starts while a step of this checkout is not restored: a later step may
    # read the changed files, and the recipe would rebuild the manifests from them.
    if not args.dry_run and _report_unrestored():
        return RESTORE_FAILED_EXIT

    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    all_results: dict[str, Any] = {}
    restore_failure: Optional[RestoreFailed] = None
    refusal: Optional[StepRefused] = None

    for mpath in args.manifests:
        if restore_failure is not None or refusal is not None:
            break
        manifest = load_manifest(mpath)
        entities = {e["entity_id"]: e for e in manifest["entities"]}
        activities = {a["activity_id"]: a for a in manifest["activities"]}
        plan = build_replay_plan(manifest)

        print(f"\n{'='*74}\n{mpath.name}: {len(plan)} steps in the deterministic closure\n{'='*74}")
        for step in plan:
            if args.only and step.activity_id not in args.only:
                continue
            if step.activity_id in args.skip:
                print(f"  SKIP      {step.activity_id}")
                continue
            print(f"  RUN       {step.activity_id}  ({step.comparison_method})")
            replay = activities[step.activity_id].get("replay", {})
            try:
                res = run_step(step, entities, replay, args.timeout, args.dry_run)
            except StepRefused as refused:
                # Not a replay result: nothing ran, so the step's receipt is left as it
                # was. Stop; what refused this step will refuse the next (#2262).
                refusal = refused
                print(f"    -> REFUSED  {refused}")
                break
            except RestoreFailed as failure:
                # Stop here: later steps may read or write the target that is not restored.
                restore_failure = failure
                res = failure.result or StepResult(
                    activity_id=step.activity_id, label=step.label, command=step.command,
                    comparison_method=step.comparison_method, status="ERROR",
                )
                res.status = "ERROR"
                res.message = f"restore failed: {failure.reason}"
            icon = {"VERIFIED": "PASS", "FAILED": "FAIL", "ERROR": "ERR ", "SKIPPED": "skip"}[res.status]
            print(f"    -> {icon}  {res.duration_s}s  {res.message[:160]}")
            for o in res.outputs:
                if o.status != "MATCH":
                    print(f"       - {Path(o.path).name if o.path else o.entity_id}: {o.status} ({o.detail[:110]})")
            res.code_sha256 = command_code_sha256(step.command, REPO_ROOT)
            all_results[step.activity_id] = asdict(res)
            if restore_failure is not None:
                break
        if restore_failure is not None or refusal is not None:
            break

        # Boundary activities stay outside the deterministic closure. Their
        # recorded decisions are audited locally, with no billed model calls.
        for activity_id, activity in activities.items():
            if not activity.get("llm_activity") or (args.only and activity_id not in args.only) or activity_id in args.skip:
                continue
            print(f"  AUDIT     {activity_id}  (DECISION_CONCORDANCE)")
            if args.dry_run:
                continue
            spec = LLMActivitySpec.from_mapping(activity["llm_activity"])
            result = verify_concordance(spec, REPO_ROOT)
            all_results[activity_id] = result
            print(f"    -> {result['status']}: {len(result['models'])} model groups")

    # First, so that it is printed whatever happens to the receipts file below (#2262).
    if restore_failure is not None:
        print(f"\n{'!'*74}\nRESTORE FAILED — the run stopped and no later step was started.\n"
              f"{restore_failure}\n{'!'*74}")
    # Merge rather than replace: a partial run (--only/--skip) must not erase
    # results recorded for steps it did not execute this time. Dry runs are not
    # recorded AT ALL (#414/M1): a --dry-run used to merge its SKIPPED results
    # over real outcomes, silently downgrading a VERIFIED stamp to
    # NOT_ATTEMPTED on the next manifest build — a free-mode canary must never
    # overwrite the record it exists to protect.
    if args.dry_run:
        print("\n  (dry run: results NOT recorded)")
    else:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            merged: dict[str, Any] = {}
            if args.output.exists():
                try:
                    merged = json.loads(args.output.read_text())
                except json.JSONDecodeError:
                    merged = {}
            replaced = sorted(set(merged) & set(all_results))
            merged.update(all_results)
            _write_results(args.output, merged)
            if replaced:
                print(f"  updated {len(replaced)} previously-recorded step(s); "
                      f"{len(merged) - len(all_results)} carried forward untouched")
        except OSError as exc:
            # After a failed restore or a refusal the exit code must not depend on this
            # write: exit 1 would send the recipe on to rebuild (#2262, #2267).
            if restore_failure is None and refusal is None:
                raise
            print(f"  could not record the results in {args.output}: {exc}", file=sys.stderr)

    counts: dict[str, int] = {}
    for r in all_results.values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"\n{'='*74}\nSUMMARY: {counts}")
    try:
        shown = args.output.relative_to(REPO_ROOT)
    except ValueError:
        shown = args.output
    print(f"results -> {shown}")
    if restore_failure is not None:
        return RESTORE_FAILED_EXIT
    if refusal is not None:
        print(f"REFUSED — the run stopped: {refusal}")
        return REFUSED_EXIT
    print("Restored from backups: each step's declared write targets. Checksum blocks went "
          f"to scratch logs under {BACKUP_ROOT}, not to data/checksums.txt; any other write "
          "outside the targets is not undone.")
    # FAILED counts too. This tested only ERROR, so a replay whose outputs DISAGREED with
    # the recorded checksums exited 0 — and `just verify-provenance-replay` then went on to
    # rebuild the manifests, re-recording the mismatched artifact and blessing it. A
    # bytewise comparison that cannot fail the build is not a gate. Found by an open-ended
    # review of the gap register on 2026-07-29.
    bad = counts.get("ERROR", 0) + counts.get("FAILED", 0) + counts.get("INCOMPLETE", 0)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

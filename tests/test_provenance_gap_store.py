"""Tests for the tracked provenance gap store (``provenance/gaps/``).

Issue #219: gap records used to live as ~2,300 lines of Python string literals
inside ``scripts/build_provenance_manifest.py`` — 32% of the file — which made
prose edits syntax-sensitive, diffs large, and let the two rounds' copies of a
shared gap drift until an assembly-time heuristic ("longest prose, worst
severity") papered over the divergence.

The store inverts that: one canonical YAML file per gap under
``provenance/gaps/``, ordered per-round membership lists under
``provenance/rounds/``, and a loader in the builder that assembles each round's
gap list from those files. A shared gap cannot drift because there is exactly
one body of text for it.

These tests pin the contract:

- every gap file parses, is named after its ``gap_id``, and carries the fields
  the LinkML schema requires, with enum values the schema permits;
- the round membership lists and the files agree exactly (no dangling ids, no
  orphan files, no duplicates);
- the loader preserves the round lists' order, returns independent copies per
  call, and normalizes YAML dates to ISO strings;
- the builder itself contains no gap prose and no reconciliation heuristic —
  the failure mode #219 removed cannot quietly return.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
GAPS_DIR = REPO_ROOT / "provenance" / "gaps"
ROUNDS_DIR = REPO_ROOT / "provenance" / "rounds"
BUILDER_DIR = REPO_ROOT / "src/microgrowagents/provenance/builder"
SCHEMA_PATH = REPO_ROOT / "src" / "microgrowagents" / "schema" / "provenance_manifest.yaml"

ROUND_LIST_FILES = {
    "round0": ROUNDS_DIR / "round0_gaps.yaml",
    "round1": ROUNDS_DIR / "round1_gaps.yaml",
    "round2": ROUNDS_DIR / "round2_gaps.yaml",
}

#: Slots of the ProvenanceGap class the manifests may carry, straight from the schema.
#: The store may add file-local keys, but the loader must not leak them into manifests.
def _schema_gap_slots() -> set[str]:
    schema = yaml.safe_load(SCHEMA_PATH.read_text())
    return set(schema["classes"]["ProvenanceGap"]["attributes"])


def _schema_enum(name: str) -> set[str]:
    schema = yaml.safe_load(SCHEMA_PATH.read_text())
    return set(schema["enums"][name]["permissible_values"])


@pytest.fixture(scope="module")
def builder():
    """The shared runtime owns the tracked gap-store loader."""
    from microgrowagents.provenance.builder import runtime

    return runtime


@pytest.fixture(scope="module")
def gap_files() -> dict[str, dict]:
    """{gap_id: parsed record} for every file in the store."""
    files = sorted(GAPS_DIR.glob("*.yaml"))
    assert files, f"no gap files in {GAPS_DIR} — the store is the source of truth now"
    records = {}
    for path in files:
        record = yaml.safe_load(path.read_text())
        assert isinstance(record, dict), f"{path.name} does not parse to a mapping"
        records[record["gap_id"]] = record
    return records


@pytest.fixture(scope="module")
def round_lists() -> dict[str, list[str]]:
    lists = {}
    for round_name, path in ROUND_LIST_FILES.items():
        assert path.exists(), f"missing round membership list {path}"
        data = yaml.safe_load(path.read_text())
        assert isinstance(data, list) and all(isinstance(g, str) for g in data), (
            f"{path.name} must be a flat list of gap ids"
        )
        lists[round_name] = data
    return lists


# --------------------------------------------------------------------------
# Store integrity
# --------------------------------------------------------------------------


def test_gap_files_are_named_after_their_gap_id():
    """``gap:foo_bar`` lives in ``foo_bar.yaml`` — findable without grep."""
    for path in sorted(GAPS_DIR.glob("*.yaml")):
        record = yaml.safe_load(path.read_text())
        gap_id = record.get("gap_id", "")
        assert gap_id.startswith("gap:"), f"{path.name}: gap_id {gap_id!r} lacks the gap: prefix"
        assert path.stem == gap_id.removeprefix("gap:"), (
            f"{path.name} holds {gap_id!r}; the filename must be the id without the prefix"
        )


def test_gap_records_satisfy_the_schema_contract(gap_files):
    """Required ProvenanceGap fields present; enum values the schema permits."""
    slots = _schema_gap_slots()
    severities = _schema_enum("SeverityEnum")
    statuses = _schema_enum("GapStatusEnum")
    gap_types = _schema_enum("GapTypeEnum")
    for gap_id, record in gap_files.items():
        for required in ("gap_id", "gap_type", "description", "severity", "remediation", "status"):
            assert record.get(required), f"{gap_id}: missing required field {required!r}"
        assert record["severity"] in severities, f"{gap_id}: severity {record['severity']!r}"
        assert record["status"] in statuses, f"{gap_id}: status {record['status']!r}"
        assert record["gap_type"] in gap_types, f"{gap_id}: gap_type {record['gap_type']!r}"
        unknown = set(record) - slots
        assert not unknown, (
            f"{gap_id}: keys {sorted(unknown)} are not ProvenanceGap slots — either add "
            "them to the schema or drop them; the loader will not silently filter them"
        )


def test_round_lists_and_files_agree_exactly(gap_files, round_lists):
    """No dangling ids, no duplicates, no orphan files."""
    all_listed: set[str] = set()
    for round_name, listed in round_lists.items():
        assert len(listed) == len(set(listed)), f"{round_name}: duplicate gap ids in list"
        dangling = [g for g in listed if g not in gap_files]
        assert not dangling, f"{round_name} lists gaps with no file: {dangling}"
        all_listed.update(listed)
    orphans = sorted(set(gap_files) - all_listed)
    assert not orphans, (
        f"gap files not referenced by any round list: {orphans} — a record no round "
        "includes is invisible, which is the silent-hole failure the manifests exist to prevent"
    )


# --------------------------------------------------------------------------
# Loader semantics
# --------------------------------------------------------------------------


def test_loader_preserves_round_list_order(builder, round_lists):
    for round_name, listed in round_lists.items():
        loaded = builder.load_gap_records(round_name)
        assert [g["gap_id"] for g in loaded] == listed


def test_loader_rejects_unknown_round(builder):
    with pytest.raises(KeyError):
        builder.load_gap_records("round9")


def test_loader_returns_independent_copies(builder):
    """Mutating one round's records must not leak into another load.

    The retired ``reconcile_shared_gaps`` existed because two literals drifted;
    the replacement hazard is one shared mutable object aliased into both
    manifests, where a downstream mutation of round 1 silently edits round 2.
    """
    first = builder.load_gap_records("round1")
    second = builder.load_gap_records("round1")
    first[0]["description"] = "MUTATED"
    assert second[0]["description"] != "MUTATED"
    assert builder.load_gap_records("round1")[0]["description"] != "MUTATED"


def test_loader_normalizes_dates_to_iso_strings(builder):
    """YAML parses bare ``2026-07-24`` as datetime.date; manifests carry strings."""
    for round_name in ROUND_LIST_FILES:
        for record in builder.load_gap_records(round_name):
            value = record.get("identified_at")
            if value is not None:
                assert isinstance(value, str), (
                    f"{record['gap_id']}: identified_at is {type(value).__name__}, "
                    "expected an ISO date string"
                )
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)


def test_shared_gaps_are_identical_across_rounds_by_construction(builder, round_lists):
    """One file per gap means both rounds carry the same body of text, always."""
    shared = set(round_lists["round1"]) & set(round_lists["round2"])
    assert shared, "the campaign-wide gaps (environment, LLM, operator, instrument) are shared"
    round1 = {g["gap_id"]: g for g in builder.load_gap_records("round1")}
    round2 = {g["gap_id"]: g for g in builder.load_gap_records("round2")}
    for gap_id in shared:
        assert round1[gap_id] == round2[gap_id]


# --------------------------------------------------------------------------
# Loader failure paths (#315, #318)
#
# The store-integrity tests above check the COMMITTED store; these check the
# loader's own guards against a broken one. The distinction matters: the
# manifests are local-only and built from whatever the working tree holds, so
# the build-time raise is the only thing standing between a bad local edit and
# a gap silently dropping out of every manifest. Without these, deleting every
# `raise` from load_gap_records leaves the suite green.
# --------------------------------------------------------------------------


def _gap(gap_id: str, **overrides) -> dict:
    record = {
        "gap_id": gap_id,
        "gap_type": "MISSING_PARAMETER",
        "severity": "MINOR",
        "status": "OPEN",
        "description": "d",
        "remediation": "r",
    }
    record.update(overrides)
    return record


def _broken_store(tmp_path, monkeypatch, builder, gap_files: dict[str, dict],
                  rounds: dict[str, list[str]]) -> None:
    """Point the loader at a store under tmp_path holding exactly these records.

    ``gap_files`` maps FILENAME STEM -> record, so a test can put a record whose
    gap_id disagrees with its filename.
    """
    gaps_dir = tmp_path / "gaps"
    rounds_dir = tmp_path / "rounds"
    gaps_dir.mkdir()
    rounds_dir.mkdir()
    for stem, record in gap_files.items():
        (gaps_dir / f"{stem}.yaml").write_text(yaml.safe_dump(record, sort_keys=False))
    lists = {}
    for round_name, ids in rounds.items():
        path = rounds_dir / f"{round_name}_gaps.yaml"
        path.write_text(yaml.safe_dump(ids))
        lists[round_name] = path
    monkeypatch.setattr(builder, "GAP_STORE_DIR", gaps_dir)
    monkeypatch.setattr(builder, "GAP_ROUND_LISTS", lists)


def test_loader_raises_on_duplicate_id_in_a_round_list(tmp_path, monkeypatch, builder):
    _broken_store(
        tmp_path, monkeypatch, builder,
        {"a": _gap("gap:a")},
        {"round1": ["gap:a", "gap:a"], "round2": []},
    )
    with pytest.raises(ValueError, match="duplicate gap ids"):
        builder.load_gap_records("round1")


def test_loader_raises_on_dangling_id(tmp_path, monkeypatch, builder):
    _broken_store(
        tmp_path, monkeypatch, builder,
        {"a": _gap("gap:a")},
        {"round1": ["gap:a", "gap:vanished"], "round2": []},
    )
    with pytest.raises(ValueError, match="no file"):
        builder.load_gap_records("round1")


def test_loader_raises_on_orphan_file(tmp_path, monkeypatch, builder):
    """An orphan is the silent hole: a record that would vanish from every manifest."""
    _broken_store(
        tmp_path, monkeypatch, builder,
        {"a": _gap("gap:a"), "unlisted": _gap("gap:unlisted")},
        {"round1": ["gap:a"], "round2": []},
    )
    with pytest.raises(ValueError, match="no round list"):
        builder.load_gap_records("round1")


def test_loader_raises_on_gap_id_filename_mismatch(tmp_path, monkeypatch, builder):
    _broken_store(
        tmp_path, monkeypatch, builder,
        {"a": _gap("gap:b")},
        {"round1": ["gap:a"], "round2": []},
    )
    with pytest.raises(ValueError, match="declares gap_id"):
        builder.load_gap_records("round1")


def test_loader_validates_the_whole_store_not_only_the_requested_round(
    tmp_path, monkeypatch, builder
):
    """A defect in a round-2-only file must fail a round-1 load too (#318).

    The docstring promises whole-store validation; a single-round caller must
    not inherit a hole just because the broken file belongs to the other round.
    """
    _broken_store(
        tmp_path, monkeypatch, builder,
        {"x": _gap("gap:x"), "y": _gap("gap:z")},
        {"round1": ["gap:x"], "round2": ["gap:y"]},
    )
    with pytest.raises(ValueError, match="declares gap_id"):
        builder.load_gap_records("round1")


# --------------------------------------------------------------------------
# The builder no longer contains gap prose (the DONE WHEN of #219)
# --------------------------------------------------------------------------


def test_builder_contains_no_gap_record_literals():
    src = "\n".join(path.read_text() for path in sorted(BUILDER_DIR.glob("*.py")))
    assert '"gap_id":' not in src, (
        "a gap record literal is back in the builder — gap records belong in "
        "provenance/gaps/, one file per gap (#219)"
    )
    assert "gaps: list[dict[str, Any]] = [" not in src


def test_builder_has_no_reconciliation_heuristic():
    """'Longest prose, worst severity' is retired; nothing may reintroduce it.

    With one canonical file per shared gap there is nothing to reconcile, and
    the heuristic was actively wrong for this history: most edits are appended
    corrections, so the longest text is the most-edited, not the most current.
    """
    src = "\n".join(path.read_text() for path in sorted(BUILDER_DIR.glob("*.py")))
    assert "reconcile_shared_gaps" not in src

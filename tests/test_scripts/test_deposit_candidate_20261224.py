"""The 2026-12-24 deposit candidate (mga-deposit-2026-12-24), derived from the 2026-12-23 one.

Two changes (#2338). The deposit copies of the provenance manifests, their record and the masked
copy of one result file are built again, from manifests of record that hold a corrected gap text
(#2337). And one archive is added: the evaluation reports and receipts of the Codex units cohort
v1.1, which the cohort's execution account indexes. The preservation receipt is in it as a copy
with the user name of its home path masked, and the original is held. Every other entry is
carried as it was.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import pytest

from scripts.adhoc import prepare_deposit_candidate_20261224 as candidate
from tests.release_tree import unless_shipped

REPO_ROOT = Path(__file__).resolve().parents[2]
CURRENT = REPO_ROOT / candidate.OUTPUT
ADDITIONS = REPO_ROOT / candidate.ADDITIONS
VIEWS = REPO_ROOT / candidate.VIEWS_RECORD
needs_previous = unless_shipped(candidate.PREVIOUS, candidate.PREVIOUS_ADDITIONS)
needs_first_selection = unless_shipped(candidate.FIRST_SELECTION)
#: The selection's scan and the 2026-12-21 check of the carried rows leave the public tree.
needs_selection_tools = unless_shipped("scripts/adhoc/select_successor_additions_1778.py")

NEW_ENTRIES = {candidate.REPORTS_ARCHIVE}
RECEIPT_COPY = "outputs/913-completed-ladder-preservation-20260915T0546Z.masked.json"
#: Held: it carries a home path, and a copy with the user name masked ships in the views folder (#1778).
MASKED_SOURCE = "outputs/ablation_det_md/RESULTS.json"

#: Values of the candidates from 2026-12-01 to 2026-12-23, whose content this one carries.
#: Their scripts leave the public tree with them (#1713), so they are repeated here.
MODEL_OBJECTS = (
    "data/art_590_run/art_output/art.cpkl",
    "data/art_590_run/art_output/art_exploitation.cpkl",
    "data/art_590_run/art_output/art_exploration.cpkl",
)
MODEL_RECORD = "provenance/deposit/art_590_model_objects_2026-12-01.json"
MODELS_GROUP = "art_590_models"
SURVEYS_ARCHIVE = "outputs/fault_review/fault_review_surveys_2026-12-23.zip"
SURVEYS_RECORD = "provenance/deposit/fault_review_surveys_archive_2026-12-23.json"
SURVEYS_DECISIONS = "provenance/deposit/fault_review_surveys_decisions_2026-12-23.json"
V2 = "data/embeddings/DeepWalkSkipGramEnsmallen_degreenorm_embedding_512_v2_2026-04-25_20_44_08.tsv.gz"
EDGES = (
    "data/raw/kg_microbe_core/merged-kg_edges.tsv",
    "data/raw/kg_microbe_core/historical/merged-kg_edges.tsv",
)
TERMS = "provenance/deposit/operator_terms_2026-11-30.json"
KG_REVIEW = "provenance/deposit/kg_embeddings_terms_review_2026-11-29.json"
CURATED_AFTER = (
    "The data record lists every licence that applies, not one licence for the whole "
    "(owner decision of 2026-11-29, #1779)."
)
CACHE_RECORD = "data/cache/embeddings/metadata.json"
CACHE_NOTE_END = "it is kept as recorded (owner decision of 2026-12-01, #1843)"
ROLES = "data/processed/mp_medium_ingredient_properties_with_roles.csv"
ORIGINAL = "data/raw/mp_medium_ingredient_properties_original.csv"
METRIC = "outputs/round2_metric_sensitivity/metric_definitions.tsv"
RECORDS = "outputs/agentic_trial_records/codex_trial_records_2026-12-04.zip"
TERMS_ARCHIVE = "outputs/deposit_terms/ingredient_tables_terms_2026-12-21.zip"
LICENCE = "provenance/deposit/ingredient_tables_licence_2026-12-04.json"
LABEL = "provenance/deposit/ingredient_tables_label_2026-12-04.json"
MANIFEST_NAMES = (
    "campaign_index.yaml",
    "round0_manifest.yaml",
    "round1_manifest.yaml",
    "round2_manifest.yaml",
)


def _tracked() -> dict:
    return json.loads(CURRENT.read_text(encoding="utf-8"))


def _additions() -> dict:
    return json.loads(ADDITIONS.read_text(encoding="utf-8"))


def _previous() -> dict:
    return json.loads((REPO_ROOT / candidate.PREVIOUS).read_text(encoding="utf-8"))


def _reports() -> dict:
    return json.loads((REPO_ROOT / candidate.REPORTS_RECORD).read_text(encoding="utf-8"))


def _by_path(spec: dict) -> dict[str, dict]:
    return {item["repository_path"]: item for item in spec["payload_items"]}


def _select(previous: dict | None = None) -> dict:
    data = (REPO_ROOT / candidate.PREVIOUS_ADDITIONS).read_bytes()
    return candidate.select(previous or json.loads(data), data)


def _build(additions: dict, views: bytes | None = None, previous: dict | None = None) -> dict:
    data = (REPO_ROOT / candidate.PREVIOUS).read_bytes()
    views = VIEWS.read_bytes() if views is None else views
    commit = _tracked()["source_commit"]
    return candidate.build(previous or json.loads(data), data, additions, json.loads(views), views, commit)


# --- how the records were made ----------------------------------------------------------------


@needs_previous
def test_the_selection_record_regenerates_exactly() -> None:
    assert candidate.render(_select()) == ADDITIONS.read_text(encoding="utf-8")


@needs_previous
def test_the_candidate_regenerates_exactly() -> None:
    assert candidate.render(_build(_additions())) == CURRENT.read_text(encoding="utf-8")


@needs_previous
def test_only_the_stated_entries_differ_from_the_previous_candidate() -> None:
    """One entry is added and six are built again; the rest is carried."""
    previous, current = _by_path(_previous()), _by_path(_tracked())
    remade = {path for path, item in current.items() if candidate.from_views(item)}
    left = {path for path, item in previous.items() if candidate.from_views(item)}
    assert len(remade) == len(left) == 6 and not remade & left
    assert set(current) - set(previous) == NEW_ENTRIES | remade
    assert set(previous) - set(current) == left
    for path in set(current) & set(previous):
        now, before = dict(current[path]), dict(previous[path])
        for item in (now, before):
            del item["source_refs"]
        assert now == before, path
    # Each copy keeps its name, its group and how it was made; only its folder and bytes may change.
    for path in remade:
        (old,) = [
            before for before in left
            if Path(before).name == Path(path).name or (path, before) == (candidate.VIEWS_RECORD, candidate.PREVIOUS_VIEWS)
        ]
        for key in ("group", "identity_scope", "preparation_decision", "terms_profile"):
            assert current[path][key] == previous[old][key], path


@needs_previous
def test_the_masked_result_copy_has_the_bytes_it_had() -> None:
    """Its original did not change, so the copy in the new folder is the one of the earlier folder."""
    previous, current = _by_path(_previous()), _by_path(_tracked())
    name = "ablation_det_md_RESULTS.json"
    now, before = current[f"{candidate.VIEWS_DIR}/{name}"], previous[f"{candidate.PREVIOUS_VIEWS_DIR}/{name}"]
    assert (now["sha256"], now["size_bytes"]) == (before["sha256"], before["size_bytes"])


@needs_previous
def test_the_selection_changes_only_the_stated_rows() -> None:
    before = json.loads((REPO_ROOT / candidate.PREVIOUS_ADDITIONS).read_text(encoding="utf-8"))
    now = _additions()
    old = {row["path"]: row for row in [*before["files"], *before["derived"]]}
    new = {row["path"]: row for row in [*now["files"], *now["derived"]]}
    assert set(new) - set(old) == NEW_ENTRIES | {candidate.RECEIPT} and set(old) <= set(new)
    assert now["derived"] == before["derived"]
    # The one carried row that changes names the masked result copy's new folder.
    assert {path for path in old if old[path] != new[path]} == {MASKED_SOURCE}
    row = new[MASKED_SOURCE]
    assert {key for key in row if row[key] != old[MASKED_SOURCE][key]} == {"shipped_as"}
    assert row["shipped_as"] == f"{candidate.VIEWS_DIR}/ablation_det_md_RESULTS.json" and row["status"] == "held"
    assert now["decisions"] == {**before["decisions"], "evaluation reports": candidate.REPORTS_SELECTION}
    assert "2026-12-23" in candidate.REPORTS_SELECTION and "#2338" in candidate.REPORTS_SELECTION
    assert now["manifests_of_record"] == candidate.MANIFESTS_OF_RECORD
    assert before["manifests_of_record"] == candidate.PREVIOUS_MANIFESTS_OF_RECORD
    assert now["totals"]["by_status"] == {"held": 8, "selected": 64}
    assert now["totals"]["selected_bytes"] - before["totals"]["selected_bytes"] == (
        candidate.REPORTS_IDENTITY["size_bytes"]
    )
    for key in ("rule", "derived_rule", "scan_limits", "terms_record", "art_identities_searched"):
        assert now[key] == before[key], key
    assert now["totals"]["selected_with_open_items"] == before["totals"]["selected_with_open_items"]
    assert now["supersedes"] == candidate.PREVIOUS_ADDITIONS == now["derived_from"]["path"]
    assert now["derived_from"]["sha256"] == hashlib.sha256(
        (REPO_ROOT / candidate.PREVIOUS_ADDITIONS).read_bytes()
    ).hexdigest()


@needs_previous
def test_the_copies_builder_gets_every_entry_it_does_not_make() -> None:
    """The builder reads paths and identities; the records an entry cites are renamed afterwards."""

    def without_citations(item: dict) -> dict:
        return {key: value for key, value in item.items() if key != "source_refs"}

    planned = candidate.load_planned_members(REPO_ROOT)
    tracked = _by_path(_tracked())
    assert {item["repository_path"]: without_citations(item) for item in planned} == {
        path: without_citations(item) for path, item in tracked.items() if not candidate.from_views(item)
    }
    # The four copies of 2026-12-01 and the redacted workbook of Round 2; this candidate adds none.
    assert sum("original_path" in item for item in planned) == 5


@needs_previous
def test_build_refuses_other_manifests_of_record() -> None:
    additions = copy.deepcopy(_additions())
    additions["manifests_of_record"]["round0_manifest.yaml"] = "0" * 64
    with pytest.raises(ValueError, match="different manifests of record"):
        _build(additions)


@needs_previous
def test_build_refuses_copies_the_previous_candidate_does_not_carry() -> None:
    views = json.loads(VIEWS.read_bytes())
    views["copies"]["round3_manifest.yaml"] = views["copies"]["round2_manifest.yaml"]
    with pytest.raises(ValueError, match="not the ones the previous candidate carries"):
        _build(_additions(), json.dumps(views).encode("utf-8"))


@needs_previous
def test_build_refuses_a_decision_the_views_record_does_not_state(monkeypatch: pytest.MonkeyPatch) -> None:
    """The copies builder is given this module's decision; it must be the one the record states."""
    monkeypatch.setattr(candidate, "VIEW_DECISIONS", {"#1852": "the three model objects ship"})
    with pytest.raises(ValueError, match="#1852"):
        _build(_additions())


@needs_previous
def test_build_refuses_a_previous_candidate_that_carries_a_new_entry() -> None:
    previous = _previous()
    previous["payload_items"].append({**previous["payload_items"][0], "repository_path": candidate.REPORTS_ARCHIVE})
    with pytest.raises(ValueError, match="already carries"):
        _build(_additions(), previous=previous)


@needs_previous
def test_select_refuses_a_previous_record_with_a_row_for_a_new_entry() -> None:
    previous = json.loads((REPO_ROOT / candidate.PREVIOUS_ADDITIONS).read_text(encoding="utf-8"))
    previous["files"].append({"path": candidate.RECEIPT, "status": "held", "size_bytes": 1})
    with pytest.raises(ValueError, match="already has a row"):
        _select(previous)


@needs_previous
def test_select_refuses_a_previous_record_read_against_other_manifests() -> None:
    previous = json.loads((REPO_ROOT / candidate.PREVIOUS_ADDITIONS).read_text(encoding="utf-8"))
    previous["manifests_of_record"] = dict(candidate.MANIFESTS_OF_RECORD)
    with pytest.raises(ValueError, match="other manifests of record"):
        _select(previous)


def test_other_inputs_are_refused() -> None:
    with pytest.raises(ValueError, match="2026-12-23 candidate"):
        candidate.build({"candidate_id": "mga-deposit-2026-12-22"}, b"", {}, {}, b"", "0" * 40)
    with pytest.raises(ValueError, match="2026-12-23 selection"):
        candidate.select({}, b"")
    with pytest.raises(ValueError, match="replacements differ"):
        candidate.replaced({"a": ["x", "x"]}, {"x": ("y", 1)})


def test_main_refuses_an_existing_destination(tmp_path: Path) -> None:
    existing = tmp_path / "record.json"
    existing.write_text("{}", encoding="utf-8")
    for step in ("selection", "candidate"):
        with pytest.raises(FileExistsError):
            candidate.main([step, "--output", str(existing)])


# --- what is new in this candidate -------------------------------------------------------------


def test_the_new_entry_is_the_archive_its_record_describes() -> None:
    record = _reports()
    item = _by_path(_tracked())[candidate.REPORTS_ARCHIVE]
    assert record["archive"] == {
        "repository_path": item["repository_path"],
        "sha256": item["sha256"],
        "size_bytes": item["size_bytes"],
    }
    assert (item["sha256"], item["size_bytes"]) == tuple(candidate.REPORTS_IDENTITY.values())
    assert item["group"] == item["terms_profile"] == candidate.REPORTS_GROUP and "open_items" not in item
    assert item["identity_scope"] == "pinned_by_a_tracked_record"
    assert item["source_refs"] == [candidate.ADDITIONS, candidate.REPORTS_RECORD]
    assert "2026-12-24" in record["status"] and record["account"]["path"] == candidate.ACCOUNT
    assert record["totals"]["items"] == 6 and record["totals"]["files_the_account_indexes"] == 21
    assert _tracked()["member_counts"]["after"][candidate.REPORTS_GROUP] == 1


def test_the_receipt_is_held_and_its_masked_copy_is_in_the_archive() -> None:
    """Owner decision of 2026-12-23 (#2338): the receipt holds a home path, so a masked copy ships."""
    tracked = _tracked()
    assert candidate.RECEIPT not in _by_path(tracked)
    account = json.loads((REPO_ROOT / candidate.ACCOUNT).read_text(encoding="utf-8"))
    assert account["preservation_receipt"] == {
        "path": candidate.RECEIPT, "sha256": candidate.RECEIPT_IDENTITY["sha256"],
    }
    (masked,) = [item for item in _reports()["items"] if item["kind"] == "masked_copy"]
    assert masked["original"] == account["preservation_receipt"]
    assert masked["copy"]["name"] == RECEIPT_COPY and masked["copy"]["sha256"] != masked["original"]["sha256"]
    (excluded,) = [row for row in tracked["excluded_originals"] if row["repository_path"] == candidate.RECEIPT]
    assert excluded["disposition"] == "withheld" and excluded["sha256"] == candidate.RECEIPT_IDENTITY["sha256"]
    assert excluded["source_ref"] == candidate.REPORTS_RECORD and "#2338" in excluded["reason"]
    rows = {row["path"]: row for row in _additions()["files"]}
    held = rows[candidate.RECEIPT]
    assert held["status"] == "held" and held["scan"] == {"home_path": 1}
    assert held["shipped_as"] == candidate.REPORTS_ARCHIVE
    assert (held["sha256"], held["size_bytes"]) == tuple(candidate.RECEIPT_IDENTITY.values())
    assert held["pinned_by"] == f"preservation_receipt in {candidate.ACCOUNT}"
    assert "#2338" in held["held_because"] and "2026-12-23" in held["held_because"]
    selected = rows[candidate.REPORTS_ARCHIVE]
    assert selected["status"] == "selected" and "scan" not in selected and "found nothing" in selected["scan_note"]
    assert selected["pinned_by"] == candidate.REPORTS_RECORD


def test_the_evaluation_reports_carry_their_stated_terms() -> None:
    """Project-written reports carry CC BY 4.0; the factor selections they score are the models'."""
    tracked = _tracked()
    profile = tracked["terms_profiles"][candidate.REPORTS_GROUP]
    text = profile["recorded_terms"]
    assert "CC BY 4.0" in text and "written by AI" in text and "not covered by that licence" in text
    assert "owner decision of 2026-12-03" in text and "#2338" in text
    for record in (candidate.ADDITIONS, candidate.REPORTS_RECORD, candidate.CLEARANCE):
        assert record in profile["notice_sources"] and (REPO_ROOT / record).is_file()
    assert profile["required_action"] == "None."
    extension = tracked["candidate_extensions"][candidate.REPORTS_GROUP]
    assert "#2338" in extension and candidate.REPORTS_RECORD in extension and "one archive" in extension
    (scope, _) = tracked["release_scope"]["payload_items"].split(" The 2026-12-23 candidate kept ", 1)
    assert "#2337" in scope and "#2338" in scope and "evaluation reports and receipts" in scope


def _archive(text: bytes = b'{"status": "MEASURED"}\n') -> bytes:
    """An invented archive with one text file and one image."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("outputs/a/summary.json", text)
        archive.writestr("outputs/a/plot.png", b"\x89PNG\r\n\x1a\n\x00\x00")
    return buffer.getvalue()


@needs_selection_tools
def test_the_scan_reads_each_file_of_the_archive() -> None:
    assert candidate.scan_archive(_archive()) == {}
    home = ("/Users/" + "someone/file").encode("utf-8")
    assert candidate.scan_archive(_archive(b'{"root": "' + home + b'"}\n')) == {
        "outputs/a/summary.json": {"home_path": 1}
    }


@needs_selection_tools
def test_the_added_archive_must_have_the_recorded_bytes(tmp_path: Path) -> None:
    path = tmp_path / candidate.REPORTS_ARCHIVE
    path.parent.mkdir(parents=True)
    path.write_bytes(_archive())
    with pytest.raises(ValueError, match="not the recorded bytes"):
        candidate.check_added(tmp_path, tmp_path)


@needs_selection_tools
def test_an_added_archive_with_a_match_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = _archive(("/Users/" + "someone/file").encode("utf-8"))
    path = tmp_path / candidate.REPORTS_ARCHIVE
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    identity = {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}
    monkeypatch.setattr(candidate, "REPORTS_IDENTITY", identity)
    with pytest.raises(ValueError, match="the scan finds"):
        candidate.check_added(tmp_path, tmp_path)


@needs_selection_tools
def test_an_added_archive_that_its_record_does_not_describe_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = _archive()
    path = tmp_path / candidate.REPORTS_ARCHIVE
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    identity = {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}
    monkeypatch.setattr(candidate, "REPORTS_IDENTITY", identity)
    with pytest.raises(ValueError, match="not the archive"):
        candidate.check_added(tmp_path, tmp_path)


# --- the carried rows, read against this candidate's manifests of record -------------------------


def _carried_now() -> tuple[dict, dict]:
    """The 2026-12-01 record, and the rows a selection run reads now: two files have new bytes."""
    from scripts.adhoc import prepare_deposit_candidate_20261221 as earlier

    recorded = json.loads((REPO_ROOT / candidate.FIRST_SELECTION).read_text(encoding="utf-8"))
    now = copy.deepcopy(recorded)
    now["manifests_of_record"] = dict(candidate.MANIFESTS_OF_RECORD)
    for row in now["files"]:
        if row["path"] in earlier.REGENERATED:
            before, (sha256, size) = earlier.REGENERATED[row["path"]]
            if row["status"] == "selected":
                now["totals"]["selected_bytes"] += size - before[1]
            row["sha256"], row["size_bytes"] = sha256, size
    return recorded, now


@needs_first_selection
def test_the_carried_rows_are_the_first_selections_apart_from_the_regenerated_bytes() -> None:
    recorded, now = _carried_now()
    candidate.check_carried(now, recorded)
    row = next(row for row in now["files"] if row["status"] == "selected")
    row["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="differ from the 2026-12-01 record"):
        candidate.check_carried(now, recorded)


@needs_first_selection
def test_the_carried_rows_must_be_read_against_this_candidates_manifests() -> None:
    """#2318: rows read against other manifests of record are refused, even if they agree."""
    from scripts.adhoc import prepare_deposit_candidate_20261221 as earlier

    recorded, now = _carried_now()
    for other in (dict(recorded["manifests_of_record"]), dict(earlier.MANIFESTS_OF_RECORD), None):
        now["manifests_of_record"] = other
        with pytest.raises(ValueError, match="this candidate's manifests of record"):
            candidate.check_carried(now, recorded)


@needs_first_selection
def test_the_carried_step_reads_the_rows_from_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, now = _carried_now()
    rows = tmp_path / "carried.json"
    rows.write_text(json.dumps(now), encoding="utf-8")
    assert candidate.main(["carried", "--rows", str(rows)]) == 0
    assert "this candidate's manifests of record" in json.loads(capsys.readouterr().out)["carried files"]


def test_the_manifests_of_record_are_new_and_the_views_record_names_them() -> None:
    """A gap record's text was corrected (#2337), so the round manifests have other bytes."""
    views = json.loads(VIEWS.read_text(encoding="utf-8"))
    for name, sha256 in candidate.MANIFESTS_OF_RECORD.items():
        assert re.fullmatch(r"[0-9a-f]{64}", sha256)
        assert views["manifests_of_record"][name]["file_sha256"] == sha256
        assert sha256 != candidate.PREVIOUS_MANIFESTS_OF_RECORD[name]
    assert set(views["manifests_of_record"]) == set(MANIFEST_NAMES)
    assert views["decisions"]["#1852"] == candidate.VIEW_DECISIONS["#1852"]
    assert "left out" in candidate.VIEW_DECISIONS["#1852"]
    assert candidate.VIEWS_DIR.endswith("2026-12-24") and candidate.VIEWS_RECORD.endswith("2026-12-24.json")


# --- the candidate as a whole --------------------------------------------------------------------


def test_the_candidate_stays_within_zenodos_file_limit() -> None:
    """Zenodo takes at most 100 files in one record, so the 21 new files ship as one archive."""
    assert _tracked()["totals"]["file_count"] == 97 <= 100


def test_fields_stated_against_the_previous_candidate_are_this_ones() -> None:
    tracked = _tracked()
    assert tracked["candidate_id"] == "mga-deposit-2026-12-24"
    assert tracked["supersedes_candidate_id"] == tracked["derived_from"]["candidate_id"] == "mga-deposit-2026-12-23"
    assert tracked["generator"] == candidate.GENERATOR
    assert re.fullmatch(r"[0-9a-f]{40}", tracked["source_commit"])
    counts = tracked["member_counts"]
    removed = {group: row["payload_items"] for group, row in tracked["removed_from_previous"].items()}
    assert removed == {"provenance_manifests": 5, "cited_results": 1}
    assert "#2337" in tracked["removed_from_previous"]["provenance_manifests"]["decision"]
    changed = {group for group in counts["after"] if counts["after"][group] != counts["before"].get(group)}
    assert changed == {candidate.REPORTS_GROUP} and candidate.REPORTS_GROUP not in counts["before"]
    assert sum(counts["after"].values()) - sum(counts["before"].values()) == len(NEW_ENTRIES)
    assert tracked["replaced_from_previous"] == [] and tracked["renamed_from_previous"] == []
    text = json.dumps({key: value for key, value in tracked.items() if key != "derived_from"})
    for stale in ("successor_additions_2026-12-23", "DEPOSIT_CANDIDATE_20261223", "manifest_views_2026-12-22",
                  "deposit_views/2026-12-21", "scripts/adhoc/prepare_deposit_candidate_20261223.py"):
        assert stale not in text, stale


def test_the_registry_names_this_candidate_as_the_current_one() -> None:
    """The registry ships publicly, so it must agree with this candidate. Runs in the public tree."""
    registry = json.loads(
        (REPO_ROOT / "provenance/deposit/release_scope_2026-11-16.json").read_text(encoding="utf-8")
    )
    pointer = registry["deposit_candidate"]
    assert pointer["current"] == candidate.OUTPUT
    assert candidate.PREVIOUS in pointer["history_unchanged"]
    assert pointer["supersedes"].startswith(candidate.PREVIOUS)
    assert pointer["current_since"].startswith("2026-12-24")
    left_out = {rule["path"] for rule in registry["clean_tree"]["publication_exclusions"]}
    for path in (candidate.PREVIOUS, candidate.PREVIOUS_ADDITIONS, candidate.PREVIOUS_VIEWS, candidate.PREVIOUS_PAGE,
                 candidate.PREVIOUS_GENERATOR):
        assert path in left_out, path
    for path in (candidate.OUTPUT, candidate.ADDITIONS, candidate.VIEWS_RECORD, candidate.PAGE, candidate.CLEARANCE,
                 candidate.REPORTS_RECORD, candidate.ACCOUNT, candidate.GENERATOR,
                 SURVEYS_RECORD, SURVEYS_DECISIONS, MODEL_RECORD,
                 "scripts/adhoc/archive_evaluation_reports_20261224.py"):
        assert path not in left_out, path
        assert (REPO_ROOT / path).is_file(), path
    payload = _by_path(_tracked())
    for entry in [*registry["withheld"], *registry["in_deposit_payload_only"]]:
        assert entry["path"] not in payload, entry["path"]
    (model,) = registry["withheld"]
    assert "2026-12-22" in model["what"] and "#1852" in model["what"]


def test_the_operator_terms_record_says_the_model_objects_are_left_out() -> None:
    """It ships, and its note of 2026-11-30 says that the owner decided to deposit them."""
    amendments = json.loads((REPO_ROOT / TERMS).read_text(encoding="utf-8"))["amendments"]
    (latest,) = [row for row in amendments if row["issue"] == "#1852"]
    assert latest["on"] == "2026-12-22" and "left out" in latest["what"]


# --- the carried content -----------------------------------------------------------------------


def test_the_surveys_archive_is_the_one_its_record_describes() -> None:
    record = json.loads((REPO_ROOT / SURVEYS_RECORD).read_text(encoding="utf-8"))
    item = _by_path(_tracked())[SURVEYS_ARCHIVE]
    assert record["archive"] == {
        "repository_path": item["repository_path"],
        "sha256": item["sha256"],
        "size_bytes": item["size_bytes"],
    }
    assert item["group"] == item["terms_profile"] == "fault_review_surveys" and "open_items" not in item
    profile = _tracked()["terms_profiles"]["fault_review_surveys"]
    assert "written by AI models" in profile["recorded_terms"]
    for path in (candidate.ADDITIONS, SURVEYS_DECISIONS, SURVEYS_RECORD):
        assert path in profile["notice_sources"] and (REPO_ROOT / path).is_file()


def test_the_model_objects_stay_left_out_and_recorded() -> None:
    """Owner decision of 2026-12-22, which reverses those of 2026-11-30 and 2026-12-01 (#1852)."""
    tracked = _tracked()
    members = _by_path(tracked)
    assert not {*MODEL_OBJECTS, MODEL_RECORD} & set(members)
    record = json.loads((REPO_ROOT / MODEL_RECORD).read_text(encoding="utf-8"))
    identities = {member["path"]: member["sha256"] for member in record["members"]}
    assert set(identities) == set(MODEL_OBJECTS)
    excluded = {row["repository_path"]: row for row in tracked["excluded_originals"]}
    for path, sha256 in identities.items():
        row = excluded[path]
        assert (row["sha256"], row["source_ref"]) == (sha256, MODEL_RECORD)
        assert row["disposition"] == "not_deposited"
        assert "2026-12-22" in row["reason"] and "#1439" in row["reason"]
    assert MODELS_GROUP not in tracked["terms_profiles"]
    assert MODELS_GROUP not in tracked["candidate_extensions"]
    assert MODELS_GROUP not in tracked["member_counts"]["after"]
    rest = {key: value for key, value in tracked.items() if key != "excluded_originals"}
    assert ".cpkl" not in json.dumps(rest)
    assert any("three saved model objects are left out" in text for text in tracked["outside_candidate_scope"])


def test_the_two_ingredient_tables_carry_the_licence_of_its_record() -> None:
    tracked = _tracked()
    members = _by_path(tracked)
    licence = json.loads((REPO_ROOT / LICENCE).read_text(encoding="utf-8"))
    tables = {row["deposit_member"]: row["sha256"] for row in licence["applies_to"] if row["deposit_member"]}
    assert set(tables) == {ROLES, ORIGINAL}
    for path, sha256 in tables.items():
        assert members[path]["sha256"] == sha256 and members[path]["terms_profile"] == "ingredient_tables"
        assert "open_items" not in members[path]
    profile = tracked["terms_profiles"]["ingredient_tables"]
    assert "CC BY 4.0" in profile["recorded_terms"] and "drafted by an AI model" in profile["recorded_terms"]
    assert LICENCE in profile["notice_sources"] and LABEL in profile["notice_sources"]


def test_the_archive_of_terms_is_the_one_made_from_the_tracked_files() -> None:
    from scripts.adhoc import archive_ingredient_terms_20261221 as terms

    data = terms.pack(REPO_ROOT)
    item = _by_path(_tracked())[TERMS_ARCHIVE]
    assert (item["sha256"], item["size_bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))


def test_the_trial_records_are_labelled_and_cleared_by_the_owner() -> None:
    tracked = _tracked()
    item = _by_path(tracked)[RECORDS]
    profile = tracked["terms_profiles"][item["terms_profile"]]
    assert "written by an AI model" in profile["recorded_terms"]
    assert "not covered by the project's CC BY 4.0 data licence" in profile["recorded_terms"]
    assert candidate.CLEARANCE in profile["required_action"] and "open_items" not in item
    assert "upload_awaits_the_owners_go_ahead" in tracked["validation_disposition"]["deposit_authorization"]


def test_the_metric_tables_identity_is_the_one_the_terms_record_gives() -> None:
    from scripts.adhoc import amend_operator_terms_record_20261221 as amendment

    item = _by_path(_tracked())[METRIC]
    assert (item["sha256"], item["size_bytes"]) == amendment.AFTER


def test_the_known_limit_of_the_sidecar_note_is_recorded() -> None:
    """#2235: the stale clause stays in files of an archive that is not superseded."""
    (limit,) = _tracked()["known_limits"]
    assert limit["issue"] == "#2235" and (REPO_ROOT / limit["about"]).is_file()
    assert "not members of this deposit" in limit["limit"] and "not superseded" in limit["decision"]


def test_the_tracked_candidate_is_self_consistent() -> None:
    text = CURRENT.read_text(encoding="utf-8")
    tracked = json.loads(text)
    assert text == json.dumps(tracked, indent=2, sort_keys=True) + "\n"
    items = tracked["payload_items"]
    paths = [item["repository_path"] for item in items]
    assert paths == sorted(paths) and len(set(paths)) == len(paths)
    assert tracked["totals"] == {
        "file_count": len(items),
        "uncompressed_size_bytes": sum(item["size_bytes"] for item in items),
    }
    for item in items:
        assert item["deposit_path"] == "repository_files/" + item["repository_path"]
        assert item["terms_profile"] in tracked["terms_profiles"], item["repository_path"]
        assert re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
    used = {item["terms_profile"] for item in items}
    assert used == set(tracked["terms_profiles"])
    assert tracked["preparation_status"] == "specification_only"


def test_the_v2_embedding_and_the_original_edges_stay_out_and_are_recorded() -> None:
    tracked = _tracked()
    members = _by_path(tracked)
    assert V2 not in members and not set(EDGES) & set(members)
    excluded = {e["repository_path"]: e for e in tracked["excluded_originals"]}
    assert excluded[V2]["disposition"] == "not_deposited"
    for edge in EDGES:
        assert excluded[edge]["disposition"] == "replaced_by_a_cleaned_copy"


def test_each_derived_copy_carries_both_identities() -> None:
    """Each derivation record's copy and source are this candidate's (#1875, finding 7)."""
    tracked = _tracked()
    derived = [
        item
        for item in tracked["payload_items"]
        if "derivation_record" in item
        and item["preparation_decision"] == "selected_by_select_successor_additions_20261201"
    ]
    assert sorted(item["group"] for item in derived) == ["kg_sources"] * 2 + ["round1_data"] * 2
    members = _by_path(tracked)
    for item in derived:
        record = json.loads((REPO_ROOT / item["derivation_record"]).read_text(encoding="utf-8"))
        assert record["copy"] == {
            "path": item["repository_path"],
            "sha256": item["sha256"],
            "size_bytes": item["size_bytes"],
        }
        assert record["source"]["path"] == item["original_path"]
        assert record["source"]["sha256"] == item["original_sha256"]
        assert item["derivation_record"] in members and item["original_path"] not in members


@pytest.mark.parametrize(
    "profile",
    ["art_artifacts", "round2_delivered_collection", "round1_results", "round1_data", "art_590_run"],
)
def test_the_operator_covered_groups_carry_the_stated_terms(profile: str) -> None:
    text = _tracked()["terms_profiles"][profile]["recorded_terms"]
    assert "CC BY 4.0" in text and TERMS in text and "2026-11-30" in text


def test_the_kg_members_carry_the_review_terms_and_cite_every_source() -> None:
    profile = _tracked()["terms_profiles"]["kg_and_embeddings"]
    assert "CC BY-NC-SA 4.0" in profile["recorded_terms"]
    assert KG_REVIEW in profile["attribution"] and "#1842" in profile["recorded_terms"]
    assert "kg-microbe#1900" in profile["required_action"]


def test_the_curated_inputs_cite_1779_alone_for_the_data_records_licence() -> None:
    curated = _tracked()["terms_profiles"]["curated_inputs"]
    assert CURATED_AFTER in curated["recorded_terms"]
    assert "#1782" not in json.dumps(curated)


def test_the_open_terms_items_are_listed() -> None:
    unresolved = {u["repository_path"]: u for u in _tracked()["unresolved_items"]}
    assert "provenance/art_590_prediction_errors/inputs/" not in unresolved
    assert "outputs/round1_nd_surrogate_refit/" not in unresolved
    assert "#1411" in json.dumps(
        unresolved["data/experimental/plate_designs_v10_maxprooptblock_long__results/"]
    )


def test_the_embedding_gaps_coverage_follows_its_amendment() -> None:
    coverage = _tracked()["doi_gap_coverage"]["gap:r2_embedding_not_distributable"]
    assert "five-file" in coverage["cache_scope"] and "#1858" in coverage["scope"]
    assert "identified, not deposited" in coverage["scope"] and coverage["status"] == "not_satisfied"
    check = coverage["identity_check"]
    assert "hash_kg_artifacts.py verify --paths" in check
    assert "provenance/deposit/kg_edges_cleaned_2026-12-01/" in check


def test_no_entry_says_it_inherits_an_open_terms_item() -> None:
    """#1862, finding 5: the Round-2 collection has the operator's CC BY 4.0 and no open item."""
    for item in _tracked()["payload_items"]:
        assert all("inherits its open terms item" not in o for o in item.get("open_items", []))


def test_the_cache_record_says_what_it_describes() -> None:
    (note,) = _by_path(_tracked())[CACHE_RECORD]["open_items"]
    assert note.endswith(CACHE_NOTE_END) and "describes the 2026-04-25 v2 embedding's" in note


def test_the_record_holds_no_home_path_and_names_only_its_four_archives() -> None:
    text = CURRENT.read_text(encoding="utf-8")
    assert "/Users/" not in text and "/home/" not in text
    for archive in (RECORDS, TERMS_ARCHIVE, SURVEYS_ARCHIVE, candidate.REPORTS_ARCHIVE):
        text = text.replace(archive, "")
    assert ".zip" not in text


def test_the_tracked_candidate_lists_the_records_it_ships_with() -> None:
    tracked = _by_path(_tracked())
    views_raw = VIEWS.read_bytes()
    views = json.loads(views_raw)
    assert tracked[candidate.VIEWS_RECORD]["sha256"] == hashlib.sha256(views_raw).hexdigest()
    for name in MANIFEST_NAMES:
        assert tracked[f"{candidate.VIEWS_DIR}/{name}"]["sha256"] == views["copies"][name]["file_sha256"]
    (masked,) = views["masked_members"]
    assert tracked[f"{candidate.VIEWS_DIR}/{masked['copy']}"]["sha256"] == masked["copy_sha256"]
    assert masked["original_path"] == MASKED_SOURCE and MASKED_SOURCE not in tracked
    additions = _additions()
    chosen = {
        **{row["path"]: row for row in additions["files"] if row["status"] == "selected"},
        **{row["path"]: row for row in additions["derived"] if row["status"] == "selected"},
    }
    assert set(chosen) <= set(tracked)
    held = {row["path"] for row in [*additions["files"], *additions["derived"]] if row["status"] == "held"}
    assert {*MODEL_OBJECTS, MODEL_RECORD, candidate.RECEIPT, MASKED_SOURCE} <= held and not held & set(tracked)
    for path, row in chosen.items():
        assert tracked[path]["sha256"] == row["sha256"], path


def test_every_member_under_provenance_is_the_tracked_file() -> None:
    """A member that is also a tracked file reaches a reader twice; both copies must agree."""
    members = [
        item for item in _tracked()["payload_items"] if item["repository_path"].startswith("provenance/")
    ]
    assert len(members) == 12
    for item in members:
        data = (REPO_ROOT / item["repository_path"]).read_bytes()
        assert (len(data), hashlib.sha256(data).hexdigest()) == (
            item["size_bytes"],
            item["sha256"],
        ), item["repository_path"]


def test_every_record_the_copies_leave_checked_in_the_deposit_is_a_member() -> None:
    """What a copy tells a reader to look for in the deposit is in the deposit, with that hash."""
    members = _by_path(_tracked())
    views = json.loads(VIEWS.read_text(encoding="utf-8"))
    in_deposit = [
        row
        for copy_ in views["availability"]["by_copy"].values()
        for row in copy_["left_checked"]
        if row["in"] == "the deposit"
    ]
    assert in_deposit
    for row in in_deposit:
        assert row["path"] in members, row["entity"]
        assert members[row["path"]]["sha256"] == row["sha256"], row["entity"]
    checked = {row["path"]: row["sha256"] for row in in_deposit}
    assert checked[METRIC] == members[METRIC]["sha256"]


def test_the_tracked_candidate_carries_no_round3_data_recommendation_or_model_file() -> None:
    tracked = _tracked()
    paths = [item["repository_path"] for item in tracked["payload_items"]]
    for needle in ("data/experimental/dbtl2/", "recommendations_70", "ARTIFACTS_INDEX", ".cpkl", ".pkl", "art_output"):
        assert needle not in "".join(paths)


def test_the_page_gives_the_records_counts() -> None:
    """The page's figures are the records': totals, groups, the views and the stage scan."""
    page = (REPO_ROOT / candidate.PAGE).read_text(encoding="utf-8")
    flat = " ".join(page.split())
    tracked = _tracked()
    totals = tracked["totals"]
    assert (
        f"{totals['file_count']} payload entries, {totals['uncompressed_size_bytes']:,} bytes"
        in flat
    )
    sizes: dict[str, int] = {}
    for item in tracked["payload_items"]:
        sizes[item["group"]] = sizes.get(item["group"], 0) + item["size_bytes"]
    for group, count in tracked["member_counts"]["after"].items():
        assert f"| `{group}` | {count} | {sizes[group]:,} |" in page, group
    views = json.loads(VIEWS.read_text(encoding="utf-8"))
    for number, name in enumerate(MANIFEST_NAMES[1:]):
        row = views["availability"]["by_copy"][name]
        where = [entry["in"] for entry in row["left_checked"]]
        assert (
            f"| Round {number} | {row['marked']} | {where.count('the deposit')} | "
            f"{where.count('the public tree')} |"
        ) in page
    view = views["round2_release_view"]
    assert f"drops the {len(view['dropped_records'])} records" in flat
    assert f"The {len(view['pruned_references'])} references to them" in flat
    assert (
        f"lists the {len(view['art_prose_kept'])} fields of the Round-2 copy that say ART" in flat
    )
    masked = {name: copy_["masked"] for name, copy_ in views["copies"].items()}
    assert masked["round1_manifest.yaml"] == {"drive_ids": 2, "home_paths": 6}
    assert masked["round2_manifest.yaml"] == {"drive_ids": 2, "home_paths": 0}
    assert "two IDs and six paths in the Round-1 copy, two IDs in the Round-2 copy" in flat
    reviewed = json.loads(
        (REPO_ROOT / "provenance/deposit/private_strings_stage_mentions_20261224.json").read_text(
            encoding="utf-8"
        )
    )
    assert reviewed["candidate_id"] == candidate.CANDIDATE_ID
    assert f"read all {reviewed['members_scanned']} members" in flat
    assert tracked["source_commit"][:8] in page
    record = _reports()
    assert f"its {record['totals']['files_the_account_indexes']} files" in flat
    assert f"{record['archive']['size_bytes']:,} bytes" in flat


def test_the_page_lists_what_it_does_not_settle() -> None:
    """The open items are the ones still open; the settled ones are not listed."""
    page = (REPO_ROOT / candidate.PAGE).read_text(encoding="utf-8")
    unsettled = page.split("## What this page does not settle", 1)[1]
    assert "IUBMB" not in unsettled and "#1779" not in unsettled
    for issue in ("#1411", "#83"):
        assert issue in unsettled, issue
    for settled in ("#1602", "#2316", "#1852", "#1439", "#2334", "#2338", "#2337"):
        assert settled not in unsettled, settled

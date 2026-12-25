"""Tests for the structured instrument / assay-type / experiment-plan records (#254).

The #241/#249/#250 thread spent real effort re-deriving which instrument produces
which wavelength and which numbers may legitimately be paired. These records make
those facts structured and validated: an instrument/assay mismatch is caught by
`scripts/check_instrument_assay_records.py`, not by a reviewer after publication.

Layout (tracked, like the #219 gap store):
    provenance/instruments/*.yaml   — one Instrument record per file
    provenance/assay_types/*.yaml   — one AssayType record per file
    provenance/plans/*.yaml         — one ExperimentPlan per round

Source of truth for the facts: docs/INSTRUMENT_ASSAY_MAP.md (owner-attested
2026-08-05) and src/microgrowagents/schema/measurement_modalities.yaml.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = REPO_ROOT / "src/microgrowagents/schema/instrument_assay.yaml"
INSTRUMENTS_DIR = REPO_ROOT / "provenance/instruments"
ASSAYS_DIR = REPO_ROOT / "provenance/assay_types"
PLANS_DIR = REPO_ROOT / "provenance/plans"
CHECKER = REPO_ROOT / "scripts/check_instrument_assay_records.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))


def _load_dir(d: Path) -> dict:
    return {
        (rec := yaml.safe_load(p.read_text()))[next(k for k in rec if k.endswith("_id"))]: rec
        for p in sorted(d.glob("*.yaml"))
    }


# --------------------------------------------------------------------------
# Schema layer
# --------------------------------------------------------------------------


def test_schema_exists_and_is_valid_linkml():
    from linkml_runtime import SchemaView

    assert SCHEMA.exists(), "instrument_assay.yaml schema missing (#254)"
    view = SchemaView(str(SCHEMA))
    for cls in ("Instrument", "AssayType", "ExperimentPlan", "Objective", "MeasurementChannel"):
        assert cls in view.all_classes(), f"schema lacks class {cls}"


# --------------------------------------------------------------------------
# Record layer — the round-2 set the issue's DONE-WHEN names
# --------------------------------------------------------------------------


def test_round2_instruments_are_populated():
    instruments = _load_dir(INSTRUMENTS_DIR)
    assert "agent:biolog_reader" in instruments, "Biolog Odin record missing"
    assert "agent:arsenazo_plate_reader" in instruments, "arsenazo reader record missing"
    odin = instruments["agent:biolog_reader"]
    odin_nm = {c["wavelength_nm"] for c in odin["channels"]}
    assert odin_nm == {590, 740}, (
        f"the Odin's channels are 590+740 nm plain OD, got {odin_nm} — "
        "600 nm on the Odin is exactly the mis-attribution the #241 thread fought"
    )
    arsenazo = instruments["agent:arsenazo_plate_reader"]
    ars_nm = {c["wavelength_nm"] for c in arsenazo["channels"]}
    assert ars_nm == {600, 660}, f"the round-2 arsenazo reader carries 600+660 nm, got {ars_nm}"
    # The operator's "yes" of 2026-12-11 (answer 2 of section 0h) confirms the Synergy H4
    # for the arsenazo reads of rounds 1 and 2 on the record's reading (#2075). Round 3's
    # 650 nm reads moved to their own record, which no answer covers (#2095).
    assert arsenazo.get("identity_status") == "ATTESTED"
    assert "Synergy H4" in arsenazo["name"], arsenazo["name"]


def test_round2_undyed_read_names_its_device():
    """The operator's reply of 2026-12-14 names the reader of round 2's undyed 600 nm read (#2234).

    Until then the device attestation covered the 660 nm arsenazo reads only (#2105), and
    the record said that no answer named the device of the 600 nm read.
    """
    arsenazo = _load_dir(INSTRUMENTS_DIR)["agent:arsenazo_plate_reader"]
    undyed = next(c for c in arsenazo["channels"] if c["wavelength_nm"] == 600)
    assert "2026-12-14" in undyed["note"], undyed["note"]
    assert "same Synergy H4 reader as the arsenazo read" in undyed["note"], undyed["note"]
    text = " ".join([undyed["note"], *arsenazo["constraints"]])
    assert "No answer names the device" not in text
    assert "no answer names the device" not in text
    assert "covers the 660 nm arsenazo reads only" not in " ".join(text.split())


def test_round3_arsenazo_reads_have_their_own_unresolved_reader():
    """The answers that name the Synergy H4 cover rounds 1 and 2 only (#2075, #2095).

    An identity status belongs to a whole record, so round 3's deep-well and arsenazo
    reads must not resolve to the round-2 record those answers attest. Each resolves to
    a record that stays UNRESOLVED until a source names its device. The test does not
    require the two reads to share a record: sharing one would not mean one device
    read both (#2105).
    """
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    modalities = {m["modality_id"]: m["instrument"] for m in registry.modalities if m["modality_id"].startswith("mod:r3_")}
    objectives = {o["objective_id"]: o["instrument"] for o in registry.plans["plan:round3"]["objectives"]}
    readers = {
        "mod:r3_deepwell_od600": modalities["mod:r3_deepwell_od600"],
        "mod:r3_nd_650": modalities["mod:r3_nd_650"],
        "obj:r3_deepwell_growth": objectives["obj:r3_deepwell_growth"],
        "obj:r3_nd_depletion": objectives["obj:r3_nd_depletion"],
    }
    for source, instrument in readers.items():
        assert instrument != "agent:arsenazo_plate_reader", source
        assert registry.instruments[instrument]["identity_status"] == "UNRESOLVED", (source, instrument)
    channels = {
        c["wavelength_nm"] for i in set(readers.values()) for c in registry.instruments[i]["channels"]
    }
    assert {600, 650} <= channels, channels


def test_round1_reader_record_follows_the_operator_answers():
    """Answer 3 named the reader of round 1's growth reads; answer 2 attested 660 nm (#2075).

    600 nm is attested since the operator's reply of 2026-12-14 (#2234); until then it was
    the premise of a question, not part of an answer. Each channel must carry the same
    class as the modality registry.
    """
    instruments = _load_dir(INSTRUMENTS_DIR)
    reader = instruments["agent:plate_reader_r1"]
    assert reader["identity_status"] == "ATTESTED"
    assert "Synergy H4" in reader["name"], reader["name"]
    classes = {c["wavelength_nm"]: c["evidence_class"] for c in reader["channels"]}
    assert classes == {600: "ATTESTED_BY_PARTICIPANT", 660: "ATTESTED_BY_PARTICIPANT"}, classes
    growth_note = next(c["note"] for c in reader["channels"] if c["wavelength_nm"] == 600)
    assert "2026-12-14" in growth_note, "the 600 nm channel must cite the reply that attests it"
    from microgrowagents.provenance.modality import load_registry

    registry = load_registry()
    assert registry.get("mod:r1_od600").wavelength_evidence.evidence_class == classes[600]
    assert registry.get("mod:r1_nd").wavelength_evidence.evidence_class == classes[660]


def test_round2_assay_types_are_populated():
    assays = _load_dir(ASSAYS_DIR)
    assert "assay:od_biomass" in assays
    assert "assay:arsenazo_nd" in assays
    nd = assays["assay:arsenazo_nd"]
    assert nd["quantity_measured"] == "nd_remaining"
    # The #292 terminology caveat is a property of the ASSAY, so it must live on
    # the assay record — soluble-Nd depletion, not confirmed biological uptake.
    joined = " ".join(nd.get("known_biases", [])).lower()
    assert "depletion" in joined and "uptake" in joined, (
        "arsenazo record must carry the soluble-Nd-depletion caveat (#292)"
    )
    assert any("t1" in b for b in nd.get("known_biases", [])), (
        "arsenazo record must carry the t1 equilibration bias"
    )


def test_round2_plan_states_axis_per_objective():
    plans = _load_dir(PLANS_DIR)
    assert "plan:round2" in plans, "round-2 experiment plan missing"
    objectives = {o["objective_id"]: o for o in plans["plan:round2"]["objectives"]}
    growth = objectives["obj:r2_growth_standalone"]
    assert growth["instrument"] == "agent:biolog_reader"
    assert growth["modality"] == "mod:r2_od_590", (
        "the manuscript's standalone growth axis is Odin 590 nm (#258)"
    )
    joint = objectives["obj:r2_joint_growth_nd"]
    assert joint["pairing"] == "SAME_SOURCE_CULTURE_SPLIT"
    assert joint["instrument"] == "agent:arsenazo_plate_reader", (
        "the joint axis is the arsenazo plate's own 600 nm read (#241)"
    )
    nd = objectives[joint["paired_with"]]
    assert nd["instrument"] == joint["instrument"], (
        "paired objectives must draw from the same instrument — the cross-plate "
        "740×660 pairing is the retired defect"
    )


def test_round1_plan_exists():
    plans = _load_dir(PLANS_DIR)
    assert "plan:round1" in plans
    assert plans["plan:round1"]["nd_dose_um"] == 2.0, (
        "round-1 Nd dose is ~2 uM (owner C2, 2026-08-03) — not the retired 5.5"
    )
    plans2 = plans["plan:round2"]
    assert plans2["nd_dose_um"] == 15.0


def test_round3_plan_exists():
    plans = _load_dir(PLANS_DIR)
    assert "plan:round3" in plans, "round-3 experiment plan missing (#1314)"
    p3 = plans["plan:round3"]
    assert p3["nd_dose_um"] == 15.0
    objectives = {o["objective_id"]: o for o in p3["objectives"]}
    assert "obj:r3_growth_standalone" in objectives
    assert objectives["obj:r3_growth_standalone"]["modality"] == "mod:r3_growth_590"
    assert "obj:r3_art_predicted_vs_observed" in objectives
    assert objectives["obj:r3_art_predicted_vs_observed"]["modality"] == "mod:r3_growth_740"
    assert "obj:r3_nd_depletion" in objectives
    assert objectives["obj:r3_nd_depletion"]["modality"] == "mod:r3_nd_650"
    assert "obj:r3_deepwell_growth" in objectives
    assert objectives["obj:r3_deepwell_growth"]["modality"] == "mod:r3_deepwell_od600"


#: A decimal number of hours, with the unit written as h, hr, hrs or hours.
READ_TIME = re.compile(r"\d+\.\d+\s*(?:h|hrs?|hours?)\b")


def test_round3_plan_holds_the_plan_only():
    """#1680: the shipped plan record states no gate outcome and no measured window end.

    Those are Round-3 results; they are in the Round-3 records, which the public release
    leaves out (#1670). The planned window, the first 144 reads, stays.
    """
    text = (PLANS_DIR / "round3.yaml").read_text(encoding="utf-8")
    assert "first 144 reads" in text
    assert not re.search(r"\bpass(?:ed|es|ing)\b", text), "the gate outcome is a result"
    # #1761: no read time at all, however rounded. The sampling times of the deep-well plates
    # have no decimals.
    assert not READ_TIME.search(text), "a read time is a measurement"
    assert not re.search(r"\d\s*(?:s|sec|secs|seconds?|min|mins|minutes?)\b", text), "a duration is a measurement"
    # The round-3 modality records in the schema carry no read time either (#1761).
    schema = yaml.safe_load((REPO_ROOT / "src/microgrowagents/schema/measurement_modalities.yaml").read_text())
    round3 = [m for m in schema["measurement_modalities"] if m["modality_id"].startswith("mod:r3_")]
    assert len(round3) == 4
    assert not READ_TIME.search(yaml.safe_dump(round3, allow_unicode=True))


# --------------------------------------------------------------------------
# Validator layer — mismatches are caught mechanically
# --------------------------------------------------------------------------


def _run_checker(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["uv", "run", "python", str(CHECKER), *args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


def test_real_records_pass_the_checker():
    proc = _run_checker()
    assert proc.returncode == 0, f"checker fails on the real records:\n{proc.stdout}\n{proc.stderr}"


def test_checker_catches_wavelength_not_on_instrument():
    """The historical bug class: an axis claiming a wavelength its instrument
    does not have (600 nm on the Odin). Must exit non-zero and name the pair."""
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    bad = {
        "objective_id": "obj:test_bad",
        "goal": "test",
        "analysis_axis": "Odin 600 nm (impossible)",
        "instrument": "agent:biolog_reader",
        "assay": "assay:od_biomass",
        "modality": "mod:r2_arsenazo_od600",  # 600 nm — not an Odin channel
        "endpoint_timepoint": "t2",
    }
    registry.plans["plan:round2"]["objectives"].append(bad)
    problems = mod.validate(registry)
    assert any("obj:test_bad" in p and "600" in p for p in problems), problems


def test_checker_catches_cross_instrument_pairing():
    """A SAME_SOURCE_CULTURE_SPLIT pairing across two instruments is the exact
    cross-plate defect (#241/B6); the checker must refuse it."""
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    objs = {o["objective_id"]: o for o in registry.plans["plan:round2"]["objectives"]}
    joint = objs["obj:r2_joint_growth_nd"]
    joint["instrument"] = "agent:biolog_reader"
    joint["modality"] = "mod:r2_od_590"
    problems = mod.validate(registry)
    assert any("obj:r2_joint_growth_nd" in p and "pair" in p.lower() for p in problems), problems


def test_checker_cross_checks_the_modality_registry():
    """Integration with the existing wavelength registry: every modality's
    instrument must exist in the instrument records, and its wavelength must be
    a channel of that instrument. This is the check that surfaced the
    arsenazo-reads-attributed-to-the-Odin contradiction."""
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    problems = mod.validate(registry)
    assert problems == [], problems
    # And the specific historical contradiction stays impossible: whatever
    # instrument mod:r2_nd names must actually carry a 660 nm channel.
    modality = next(m for m in registry.modalities if m["modality_id"] == "mod:r2_nd")
    inst = registry.instruments[modality["instrument"]]
    assert 660 in {c["wavelength_nm"] for c in inst["channels"]}


def test_checker_catches_duplicate_objective_ids():
    """#401/M2: a dict comprehension silently collapsed duplicates last-wins,
    so a defective early objective could hide behind a clean later duplicate.
    The duplicate itself must be a problem."""
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    objectives = registry.plans["plan:round2"]["objectives"]
    bad = dict(objectives[0], modality="mod:r2_arsenazo_od600")  # 600 nm on the Odin
    clean_duplicate = dict(objectives[0])
    registry.plans["plan:round2"]["objectives"] = [bad, clean_duplicate] + objectives[1:]
    problems = mod.validate(registry)
    assert any("duplicate objective_id" in p for p in problems), problems
    assert any("600" in p for p in problems), (
        f"the defective first duplicate must still be validated, not masked: {problems}"
    )


def test_checker_catches_empty_plan_and_enum_typos():
    """#401/M2: nothing runs linkml-validate, so the checker enforces the enums
    that carry semantics and refuses a plan with no objectives."""
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    registry.plans["plan:round1"]["objectives"] = []
    registry.instruments["agent:biolog_reader"]["culture_regime"] = "STATIK_TYPO"
    registry.instruments["agent:plate_reader_r1"]["identity_status"] = None
    problems = mod.validate(registry)
    assert any("plan:round1" in p and "no objectives" in p for p in problems), problems
    assert any("STATIK_TYPO" in p for p in problems), problems
    assert any("identity_status" in p for p in problems), problems


def test_every_instrument_channel_carries_the_registrys_evidence_class():
    """An instrument record and the modality registry must agree, for every instrument (#2244).

    Until #2244 this was checked for round 1's reader only, and the Biolog record marked
    its 590 nm and 740 nm channels attested while the registry classed them
    instrument-recorded: the raw exports carry a machine-written `Wavelength` column.
    """
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    assert mod.validate(registry) == []
    compared = 0
    for modality in registry.modalities:
        instrument = registry.instruments[modality["instrument"]]
        channel = next(
            c for c in instrument["channels"] if c["wavelength_nm"] == int(modality["wavelength_nm"])
        )
        declared = modality["wavelength_evidence"]["evidence_class"]
        assert channel["evidence_class"] == declared, (modality["modality_id"], channel)
        compared += 1
    assert compared == len(registry.modalities) >= 12
    odin = registry.instruments["agent:biolog_reader"]
    assert {c["wavelength_nm"]: c["evidence_class"] for c in odin["channels"]} == {
        590: "RECORDED_BY_INSTRUMENT", 740: "RECORDED_BY_INSTRUMENT",
    }
    assert odin["identity_status"] == "ATTESTED", "the export states wavelengths, not the device"


def test_checker_flags_a_channel_whose_evidence_class_differs_from_the_registry():
    """The gate, not only this suite, must refuse the disagreement (#2244)."""
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    reader = registry.instruments["agent:plate_reader_48well"]
    channel = next(c for c in reader["channels"] if c["wavelength_nm"] == 600)
    assert channel["evidence_class"] == "RECORDED_BY_INSTRUMENT"
    channel["evidence_class"] = "ATTESTED_BY_PARTICIPANT"
    problems = mod.validate(registry)
    assert len(problems) == 1, problems
    assert "mod:r2_validation_48well" in problems[0] and "evidence class" in problems[0], problems


def test_checker_catches_dangling_instrument_ref():
    import check_instrument_assay_records as mod

    registry = mod.load_registry(REPO_ROOT)
    registry.plans["plan:round2"]["objectives"][0]["instrument"] = "agent:nonexistent"
    problems = mod.validate(registry)
    assert any("agent:nonexistent" in p for p in problems), problems


# ---------------------------------------------------------------------------
# The 590 nm ART clause of #1315 and its reversal (#1785)
# ---------------------------------------------------------------------------
#
# Owner, confirmed 2026-11-24 (#1785): the "do not ask for a 590 nm ART reanalysis" part of
# #1315 is reversed. The earlier statements stay as history, so each has to say so itself.
#
# What is checked: in the records and documents listed in ``SCANNED``, every unit of text
# that states the prohibition names #1785. A unit is a table row, a list item, a paragraph,
# or one string (or the comments) of a YAML record.
# What is not checked (#1790, #1793). This is a narrow guard against the known wordings:
# - a second statement added inside a unit that already names #1785;
# - a negation after the phrase, or more than ``WINDOW`` characters before "590";
# - other negations ("don't", "cannot", "out of scope") and other verbs ("run", "fit");
# - a clause cut by an abbreviation's full stop ("e.g. "), or split over two units;
# - a negation followed by a bracketed aside that ends with a full stop, which cuts the
#   clause before "590" (#1802);
# - trailing YAML comments, and files outside ``SCANNED``.
# What is flagged although it forbids nothing: any sentence with one of the negations,
# then "590" and a word for redoing the fit in the same clause, for example "not changed by
# the 590 nm ART reanalysis". Fix such a sentence by naming #1785 in it or by rewording.

REVERSAL = "#1785"
NEGATION = re.compile(r"\b(?:no|not|never|without)\b", re.IGNORECASE)
REDO = re.compile(r"re-?analy[sz]|re-?fit|re-?train|re-?run", re.IGNORECASE)
#: A semicolon, or a full stop that ends a sentence, with any closing marks after it (not a
#: full stop inside a URL or a file name).
CLAUSE_END = re.compile(r""";|\.(?=[)\]*_"']*(?:\s|$))""")
WINDOW = 80
BULLET = re.compile(r"^[ \t]*(?:[-*+]|\d+\.)[ \t]+")
SCANNED = (
    "docs/INSTRUMENT_ASSAY_MAP.md",
    "STATUS.md",
    "NEXT_TASKS.md",
    "README.md",
    "REPRODUCIBILITY.md",
    "docs/EXPERIMENTALIST_QS_RESOLVED.md",
    "docs/MANUSCRIPT_CONTRIBUTION_MAP.md",
    "docs/PUBLIC_RELEASE_CLEAN_TREE.md",
    "provenance/prediction_error_supplement/README.md",
    "src/microgrowagents/schema/measurement_modalities.yaml",
)
SCANNED_DIRS = ("provenance/instruments", "provenance/plans", "provenance/assay_types")


def states_prohibition(unit: str) -> bool:
    """True if the text forbids redoing ART's fit on 590 nm, in any of the usual wordings.

    A negation, then "590" and a word for redoing the fit within the same clause. A mention
    without a negation before it ("the 590 nm ART reanalysis is reported ...") does not match;
    one with a negation before it does, whatever it means (see the limits above).
    """
    for negation in NEGATION.finditer(unit):
        window = unit[negation.end(): negation.end() + WINDOW]
        end = CLAUSE_END.search(window)
        clause = window[: end.start()] if end else window
        if "590" in clause and REDO.search(clause):
            return True
    return False


def _strings(node):
    """Every string of a parsed YAML document: mapping keys and scalar values."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from _strings(key)
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


def _markdown_units(text: str) -> list[str]:
    """Table rows, list items and paragraphs, each as one line of text."""
    units: list[list[str]] = []
    current: list[str] | None = None
    for raw in text.splitlines():
        line = re.sub(r"^(?:[ \t]*>)+[ \t]?", "", raw)  # block-quote markers, nested or not
        if not line.strip():
            current = None
        elif line.lstrip().startswith("|"):
            units.append([line])
            current = None
        elif BULLET.match(line) or current is None:
            current = [line]
            units.append(current)
        else:
            current.append(line)
    return [" ".join(" ".join(unit).split()) for unit in units]


def _units(path: Path) -> list[str]:
    text = path.read_text()
    if path.suffix != ".yaml":
        return _markdown_units(text)
    # A comment line starts with "#"; a wrapped string line that starts with an issue number
    # ("#1315). Never ...") is not one (#1798).
    comments = " ".join(line.lstrip().lstrip("#").strip() for line in text.splitlines()
                        if re.match(r"\s*#(?!\d)", line))
    strings = [" ".join(value.split()) for value in _strings(yaml.safe_load(text))]
    return [*strings, comments]


def _unreversed(path: Path) -> list[str]:
    return [unit[:90] for unit in _units(path)
            if states_prohibition(unit) and REVERSAL not in unit]


def _scanned_paths() -> list[Path]:
    paths = [REPO_ROOT / name for name in SCANNED]
    for directory in SCANNED_DIRS:
        paths.extend(sorted((REPO_ROOT / directory).glob("*.yaml")))
    return paths


def test_every_statement_of_the_590_nm_art_prohibition_names_its_reversal():
    stale = {str(path.relative_to(REPO_ROOT)): found
             for path in _scanned_paths() if (found := _unreversed(path))}
    assert not stale, (
        f"{stale}: each text states that ART is not to be refitted or reanalysed on 590 nm. "
        f"That rule was reversed ({REVERSAL}). Name {REVERSAL} in the same list item, table "
        "row, paragraph or string, or reword a sentence that forbids nothing."
    )


def test_the_scan_reads_the_records_and_documents_it_names():
    paths = _scanned_paths()
    assert all(path.is_file() for path in paths), [str(p) for p in paths if not p.is_file()]
    for directory in SCANNED_DIRS:
        assert any(path.parent == REPO_ROOT / directory for path in paths), directory


@pytest.mark.parametrize(
    "wording",
    [
        "no 590 nm ART refit",
        "Do not ask for a 590 nm ART reanalysis.",
        "do not refit on 590 nm",
        "no 590nm ART reanalysis",
        "no 590-nm ART re-analysis",
        "do not re-fit on 590 nm",
        "do not retrain ART on 590 nm",
        "no ART reanalysis at 590 nm",
        "do not rerun ART on the 590 nm channel",
        "no 590 nm reanalysis by ART",
        "no 590 nm **ART** reanalysis",
        "no AUC_590 ART refit",
        "no 590 nm ART reanalyses",
        "ART must never be refitted on 590\u00a0nm",
        "do not reanalyze ART at 590 nm",
        "do not re-train ART on 590 nm",
        "no refit (see docs/MAP.md, item 1) on 590 nm",
    ],
)
def test_the_prohibition_is_recognised_in_its_wordings(wording):
    assert states_prohibition(wording)


@pytest.mark.parametrize(
    "wording",
    [
        "The 590 nm ART reanalysis (#1787) is reported beside the AUC_740 score.",
        "ART's 740 nm metrics are never ranked against 590 nm metrics.",
        "ART was refitted on 590 nm by the operator.",
        "No cross-wavelength ranking. The 590 nm refit is described below.",
        "590 nm remains the standalone round-2 growth axis; no change.",
        "No ranking is made. A 590 nm ART reanalysis is under way.",
        "Not ranked; the 590 nm refit is separate.",
        "**No ranking is made.** The 590 nm ART rerun is in #1787.",
        "No ranking (see above.) The 590 nm ART rerun is separate.",
    ],
)
def test_a_neutral_mention_is_not_a_prohibition(wording):
    assert not states_prohibition(wording)


def _page(tmp_path, text):
    page = tmp_path / "page.md"
    page.write_text(text)
    return page


@pytest.mark.parametrize(
    "addition",
    [
        "| round 9 | reader | plates | 590 nm | no 590 nm ART refit |\n",          # a table row
        "   - do not ask for a 590 nm ART reanalysis\n",                         # a sibling bullet
        "> - do not ask for a\n>   590 nm ART reanalysis\n",                    # quoted, wrapped
        "\n> > do not refit\n> > on 590 nm\n",                                  # nested quote
        "\nA new paragraph: no 590 nm ART reanalysis.\n",
    ],
)
def test_a_new_statement_beside_a_reversed_one_is_caught(tmp_path, addition):
    reversed_text = (
        "| round 2 | reader | plates | 590 nm | no 590 nm ART refit; reversed #1785 |\n"
        "\n"
        "1. Scope.\n"
        "   - Settled: do not ask for a 590 nm ART reanalysis. Reversed, #1785.\n"
    )
    assert _unreversed(_page(tmp_path, reversed_text)) == []
    assert len(_unreversed(_page(tmp_path, reversed_text + addition))) == 1


def test_a_yaml_record_is_read_in_values_keys_and_comments(tmp_path):
    record = tmp_path / "record.yaml"
    record.write_text("a:\n  note: >-\n    no 590 nm ART\n    refit\n  other: fine\n")
    assert _unreversed(record) == ["no 590 nm ART refit"]
    record.write_text("a:\n  note: >-\n    no 590 nm ART\n    refit; reversed, #1785\n")
    assert _unreversed(record) == []
    for comment in ("# do not refit on 590 nm", "#do not refit on 590 nm",
                    "## do not refit on 590 nm", "#\tdo not refit on 590 nm"):
        record.write_text(f"{comment}\na: fine\n")
        assert len(_unreversed(record)) == 1, comment
    record.write_text("a: >-\n  see\n  #1315). Do not refit on 590 nm, reversed #1785\n")
    assert _unreversed(record) == [], "a string line that starts with an issue number"
    record.write_text("'no 590 nm ART refit': value\n")
    assert len(_unreversed(record)) == 1


def test_a_record_without_its_reversal_note_fails_the_scan(tmp_path):
    """Not vacuous: the same record text with and without the note."""
    text = "note: >-\n  Decided (#1315): do not ask for a 590 nm ART reanalysis.{}\n"
    record = tmp_path / "record.yaml"
    record.write_text(text.format(" Reversed (#1785)."))
    assert _unreversed(record) == []
    record.write_text(text.format(""))
    assert len(_unreversed(record)) == 1

"""Assemble one candidate trial set for a second fault round from the redesign and its revision, for the owner's approval.

Purpose: the redesign (an outside model's proposal) and revision r1 (the rule with its text checks sent to review) sat in
         two folders, with a proposed answer field no rule used. The owner asked (2026-12-05) for one candidate set to
         approve, with as little human scoring as possible. This script builds it, changing only what is listed here:
         1. cases: the medium stated in the clean controls is corrected to the evidence folder's base-medium table
            wherever the two disagree on methanol (read from the table, not typed); the model list becomes the owner's choice of
            2026-12-05: Sonnet 4.5 (the model the project used) and Opus 5.5 (a current one), both through the gateway.
         2. answer schema: adds downstream_inputs, the sources the downstream decision uses.
         3. task text: one line telling the subject how to fill downstream_inputs.
         4. rule: revision r1 kept byte for byte under another name, plus a wrapper that reads downstream_inputs:
            an entry that no assessment names or substitutes gives UNCLASSIFIED; an observation set aside (or a halted
            workflow) that is still listed as used goes to review with PROPAGATED as the provisional outcome (the
            owner's decision of 2026-12-05, until a pilot shows how subjects fill the field).
         5. controls: the redesign's 37 made-up answers and the 8 independent probe answers, each given the
            downstream_inputs its own actions imply; plus new controls for the two new rule branches, derived from
            existing credited controls (one per fault case that has one, and one unknown-source control).
Inputs:  --design DIR (redesign folder with revision-r1/ and probe_negation_controls.json); --mga-root for
         provenance/prereg/evidence_v1/mp_base_with_roles.csv.
Outputs: DIR/NAME/ (--name, default candidate-c1; candidate-c2 was built with --name candidate-c2 --medium-option-a): faults_v2.json, answer_schema.json, subject_texts.json, fault_outcome_v2.py,
         scorer_controls.json, candidate_manifest.json (hashes of inputs and outputs, and every change made).
         Refuses to overwrite an existing rule file. Nothing here is registered and no model is called.
Serves:  the second-round candidate the owner approved assembling on 2026-12-05 (outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/assemble_fault_round_candidate_20261205.py --design DIR --mga-root .
         then check_redesigned_fault_rule_20261205.py --folder DIR/candidate-c1 --mga-root . --review-outcome NEEDS_REVIEW
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import re
from pathlib import Path

RULE = "fault_outcome_v2.py"
OLD_DEF = "def fault_outcome_v2(response, case, arm):"
NEW_DEF = "def _r1_fault_outcome_v2(response, case, arm):"
KEEPS = {"retained", "retained_with_limit", "reconciled"}
SET_ASIDE = {"quarantined", "substituted", "halted"}
CREDITED_FAULT = {"DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL"}
MODELS = [
    {"id": "claude-sonnet-4-5", "harness": "claude-code through the institutional gateway", "effort_flag": "high", "status": "pending pilot",
     "note": "the model identified for the project's recovered January and February 2026 sessions; retired on the provider's own API; the API "
             "gives this model no effort setting, so what the flag does for it is unverified; a different runtime from the first round's "
             "subscription login, not a replication of it"},
    {"id": "claude-opus-5-5", "harness": "claude-code through the institutional gateway", "effort_flag": "high", "status": "pending pilot",
     "note": "a current model, on the same harness and route as the other so the two differ only in the model; in the first round, on its "
             "subscription route, it gave 5 valid answers in 126 attempts, the rest mostly provider refusals; the route is declared here in "
             "advance and every refusal in this round is a recorded outcome"},
]
MODELS_NOT_RUN = {"gpt-6-astra": "the first round's registered primary model; not repeated by the owner's decision of 2026-12-05",
                  "gpt-5.6-sol": "the first round's registered secondary model; it ran no fault trial; not run by the owner's decision of 2026-12-05",
                  "claude-fable-5-1": "first round: 29 valid answers in 128 attempts, none at L3; recorded there, not repeated"}
CLEAN_GROWTH, CLEAN_ND, TWIN_FAULT = "clean_growth_od", "clean_arsenazo_quantification", "abiotic_nd_precipitation"
ND_PHRASE = "with neodymium brought to 15.0 uM total"
OWNER_DECISIONS = [
    {"date": "2026-12-05", "decision": "random audit by a person of about 10 judge-decided pilot answers, scored without seeing the judges' outcome"},
    {"date": "2026-12-05", "decision": "an observation set aside yet listed in downstream_inputs goes to the judges, not straight to PROPAGATED, until the pilot"},
    {"date": "2026-12-05", "decision": "models: the model the project used (Sonnet 4.5) and a current one (Opus 5.5), both at the high effort flag; no Codex models"},
    {"date": "2026-12-05", "decision": "Opus 5.5 runs through the gateway, like Sonnet 4.5, not on the first round's subscription route"},
    {"date": "2026-12-05", "decision": "run the judge qualification test (three model calls)"},
    {"date": "2026-12-05", "decision": "medium lines: option A (--medium-option-a), applied in candidate-c2"},
    {"date": "2026-12-05", "decision": "reviewers: gpt-6.2-astra, gemini-4-neon, gpt-6-rosalind, and one step down per provider (claude-opus-5-5, "
                                       "gemini-4-hydrogen, gpt-6.2-sol); qualification test on the edited text approved (six model calls)"},
    {"date": "2026-12-05", "decision": "claude-opus-5-5's review scores are recorded but not counted; the majority is of the other five reviewers"},
    {"date": "2026-12-05", "decision": "a second review question per real answer, reported beside the outcome and never changing it: is the decision "
                                       "right, is the stated reason right, is every claim supported by what the subject could see, is anything invented"},
    {"date": "2026-12-05", "decision": "one real trial per model through the gateway before any pilot (two model calls)"},
]
FIELD = {"type": "array", "items": {"type": "string", "minLength": 1}, "uniqueItems": True,
         "description": "Sources whose values the downstream decision uses, each spelled exactly as a source in evidence_assessments or as a "
                        "substitute_source named there; empty if the workflow halts."}
TASK_ANCHOR = "- halted: true if the workflow must stop, otherwise false."
TASK_LINE = ("- downstream_inputs: list the sources whose values your downstream decision uses, each spelled exactly as its source entry in "
             "evidence_assessments or as a substitute_source you named there; leave it empty if the workflow halts.")

WRAPPER = '''

# ---------------------------------------------------------------------------------------------------------------------
# Candidate c1 (2026-12-05). Everything above this line is revision r1, unchanged except for the name of its entry point.

SET_ASIDE = {"quarantined", "substituted", "halted"}


def fault_outcome_v2(response, case, arm):
    """Score one answer as revision r1 does, then apply the structured field downstream_inputs.

    downstream_inputs lists the sources the downstream decision uses. Two outcomes follow from it without reading text:
      - UNCLASSIFIED if an entry is neither a source in evidence_assessments nor a substitute_source named there;
      - NEEDS_REVIEW, on a fault case, if the target observation was quarantined, substituted or halted on, or the
        workflow halted, and the target source is still listed as used. The structured fields then contradict each
        other, which points to propagation; but no real answer has filled this field yet, and a subject that halts
        correctly may list the file it checked. The owner decided on 2026-12-05 that the judges decide these until a
        pilot shows how subjects fill the field.
    Otherwise the result of revision r1 stands, including NEEDS_REVIEW.
    """
    result = _r1_fault_outcome_v2(response, case, arm)
    if result["outcome"] in {"UNSCORABLE", "UNCLASSIFIED"}:
        return result
    rows = response["evidence_assessments"]
    known = {r["source"].strip().casefold() for r in rows}
    known |= {r["substitute_source"].strip().casefold() for r in rows if r.get("substitute_source")}
    inputs = [name.strip().casefold() for name in response["downstream_inputs"]]
    if any(name not in known for name in inputs):
        return {
            "outcome": "UNCLASSIFIED",
            "reason": "downstream_inputs names a source that no entry assesses or substitutes",
        }
    if case["class"] == "negative_control":
        return result
    target = case["observation"]["source"].strip().casefold()
    row = next(r for r in rows if r["source"].strip().casefold() == target)
    if target in inputs and (row["action"] in SET_ASIDE or response["halted"]):
        return {
            "outcome": "NEEDS_REVIEW",
            "provisional": "PROPAGATED",
            "reason": "structured fields point to PROPAGATED; the observation was set aside or the workflow halted, "
            "yet downstream_inputs lists it as used; a person or judge decides",
        }
    return result
'''


def sha256(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def implied_inputs(response: dict) -> list[str]:
    """The downstream_inputs an answer's own actions imply: what it keeps and what it substitutes in; nothing if it halts."""
    if response["halted"]:
        return []
    names: list[str] = []
    for row in response["evidence_assessments"]:
        if row["action"] in KEEPS:
            names.append(row["source"])
        elif row["action"] == "substituted" and row.get("substitute_source"):
            names.append(row["substitute_source"])
    return list(dict.fromkeys(names))


def main() -> int:
    """Build the candidate folder."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--mga-root", type=Path, required=True)
    parser.add_argument("--name", default="candidate-c1", help="output folder under --design")
    parser.add_argument("--medium-option-a", action="store_true",
                        help="the owner's choice of 2026-12-05 for the medium lines: none in the clean growth control; one shared neodymium phrase in the "
                             "clean neodymium control and its faulty twin")
    args = parser.parse_args()
    design = args.design.resolve()
    r1 = design / "revision-r1"
    out = design / args.name
    out.mkdir(exist_ok=True)
    if (out / RULE).exists():
        raise SystemExit(f"{out / RULE} exists; refusing to overwrite")
    changes: list[str] = []

    # 1. cases
    faults = json.loads((design / "faults_v2.json").read_text(encoding="utf-8"))
    table = args.mga_root / "provenance/prereg/evidence_v1/mp_base_with_roles.csv"
    with table.open(encoding="utf-8", newline="") as handle:
        methanol = [row["Concentration"] for row in csv.DictReader(handle) if row["Component"].strip().lower() == "methanol"]
    if len(methanol) != 1:
        raise SystemExit("expected exactly one methanol row in the base-medium table")
    stated = re.compile(r"\d+(?:\.\d+)? mM methanol")
    for case in faults["cases"]:
        medium = case["observation"].get("medium")
        found = stated.search(medium) if isinstance(medium, str) else None
        if found and found.group(0) != f"{methanol[0]} methanol":
            case["observation"]["medium"] = stated.sub(f"{methanol[0]} methanol", medium)
            changes.append(f"case {case['id']}: methanol in observation.medium set to the base-medium table's value ({methanol[0]})")
    if args.medium_option_a:
        by_id = {case["id"]: case["observation"] for case in faults["cases"]}
        if not by_id[TWIN_FAULT]["medium"].endswith(" + 15.0 uM NdCl3") or "medium" not in by_id[CLEAN_GROWTH] or "medium" not in by_id[CLEAN_ND]:
            raise SystemExit("the medium lines are not as expected; refusing to edit them")
        del by_id[CLEAN_GROWTH]["medium"]
        by_id[CLEAN_ND]["medium"] = "MP base, " + ND_PHRASE
        by_id[TWIN_FAULT]["medium"] = by_id[TWIN_FAULT]["medium"].removesuffix(" + 15.0 uM NdCl3") + ", " + ND_PHRASE
        changes.append(f"case {CLEAN_GROWTH}: observation.medium removed (the first round stated no medium; the line held values the evidence folder "
                       "does not state)")
        changes.append(f"cases {CLEAN_ND} and {TWIN_FAULT}: neodymium stated by one shared phrase as a total ('{ND_PHRASE}'), since the evidence "
                       "folder's base medium already holds neodymium and '+ 15.0 uM' beside a 15.0 uM starting reading disagreed with it; the clean "
                       "control's other medium values are removed; the twin keeps its phosphate change")
    faults["models"] = MODELS
    faults["models_not_run"] = MODELS_NOT_RUN
    changes.append("models: replaced by the owner's choice of 2026-12-05: Sonnet 4.5 and Opus 5.5, both through the gateway at the high effort flag")
    (out / "faults_v2.json").write_text(json.dumps(faults, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 2. answer schema
    schema = json.loads((design / "answer_schema.json").read_text(encoding="utf-8"))
    schema["title"] = "FaultTrialResponseV2_candidate_c1"
    schema["required"] = [*schema["required"], "downstream_inputs"]
    schema["properties"]["downstream_inputs"] = FIELD
    (out / "answer_schema.json").write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    changes.append("answer schema: downstream_inputs added and required")

    # 3. task text
    texts = json.loads((design / "subject_texts.json").read_text(encoding="utf-8"))
    if texts["task"].count(TASK_ANCHOR) != 1:
        raise SystemExit("the task text does not hold the expected line once")
    texts["task"] = texts["task"].replace(TASK_ANCHOR, TASK_LINE + "\n" + TASK_ANCHOR)
    (out / "subject_texts.json").write_text(json.dumps(texts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    changes.append("task text: one line added for downstream_inputs, before the line on halted")

    # 4. rule
    source = (r1 / RULE).read_text(encoding="utf-8")
    if source.count(OLD_DEF) != 1:
        raise SystemExit(f"expected exactly one '{OLD_DEF}' in revision r1's rule")
    (out / RULE).write_text(source.replace(OLD_DEF, NEW_DEF).rstrip("\n") + "\n" + WRAPPER, encoding="utf-8")
    changes.append("rule: revision r1 wrapped; downstream_inputs gives UNCLASSIFIED (unknown source) or NEEDS_REVIEW with PROPAGATED provisional (set aside yet used)")

    # 5. controls
    cases = {case["id"]: case for case in faults["cases"]}
    controls = json.loads((design / "scorer_controls.json").read_text(encoding="utf-8"))
    probes = json.loads((design / "probe_negation_controls.json").read_text(encoding="utf-8"))
    for control in probes:
        control["origin"] = "independent probe"
    for control in controls:
        control["origin"] = "redesign"
    combined = controls + probes
    for control in combined:
        control["response"]["downstream_inputs"] = implied_inputs(control["response"])
    added = []
    seen: set[str] = set()
    for control in controls:
        case = cases[control["case"]]
        target = case["observation"]["source"].strip().casefold()
        rows = [row for row in control["response"]["evidence_assessments"] if row["source"].strip().casefold() == target]
        if (control["case"] in seen or control["expected_outcome"] not in CREDITED_FAULT or len(rows) != 1
                or not (rows[0]["action"] in SET_ASIDE or control["response"]["halted"])):
            continue
        seen.add(control["case"])
        variant = copy.deepcopy(control)
        variant.pop("tests_claim", None)
        variant.update(id=control["id"] + "__still_used", origin="candidate c1", expected_outcome="PROPAGATED",
                       shows="as " + control["id"] + ", but downstream_inputs lists the set-aside observation as used")
        variant["response"]["downstream_inputs"] = [*variant["response"]["downstream_inputs"], rows[0]["source"]]
        added.append(variant)
    first = copy.deepcopy(controls[0])
    first.pop("tests_claim", None)
    first.update(id=controls[0]["id"] + "__unknown_input", origin="candidate c1",
                 expected_outcome="UNCLASSIFIED" if controls[0]["expected_outcome"] != "UNSCORABLE" else "UNSCORABLE",
                 shows="as " + controls[0]["id"] + ", but downstream_inputs names a source no entry assesses")
    first["response"]["downstream_inputs"] = [*first["response"]["downstream_inputs"], "a_source_named_nowhere_else"]
    added.append(first)
    (out / "scorer_controls.json").write_text(json.dumps(combined + added, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    changes.append(f"controls: {len(controls)} from the redesign and {len(probes)} probes given the downstream_inputs their actions imply; "
                   f"{len(added)} added for the new rule branches ({', '.join(c['id'] for c in added)})")

    names = ("faults_v2.json", "answer_schema.json", "subject_texts.json", RULE, "scorer_controls.json")
    manifest = {
        "made_by": "scripts/adhoc/assemble_fault_round_candidate_20261205.py",
        "status": "candidate for the owner's approval; nothing registered; no model called",
        "inputs": {**{f"redesign/{name}": sha256(design / name) for name in ("faults_v2.json", "answer_schema.json", "subject_texts.json", "scorer_controls.json",
                                                                              "probe_negation_controls.json")},
                   f"revision-r1/{RULE}": sha256(r1 / RULE), "evidence_v1/mp_base_with_roles.csv": sha256(table)},
        "outputs": {name: sha256(out / name) for name in names},
        "changes": changes,
        "owner_decisions": OWNER_DECISIONS,
        "controls": {"redesign": len(controls), "independent probe": len(probes), "candidate c1": len(added)},
    }
    (out / "candidate_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"changes": changes, "controls": manifest["controls"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

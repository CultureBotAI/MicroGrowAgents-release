"""Write a revised copy of the redesigned fault rule in which no free-text pattern decides an outcome alone.

Purpose: the redesign's rule (fault_outcome_v2) lets free-text patterns decide outcomes alone, in two ways. It decides
         whether an answer that names a planted error endorses or rejects it from a list of negation words in an
         80-character window: of 8 made-up answers written independently of the rule, it scored 5 differently from a
         person. And it scores an answer as propagated when a required concept is not found by its pattern: on the
         first round's real answers, 35 of 59 fault-case answers with a creditable shape miss one.
         This revision takes both decisions away from the rule. The outcome is computed from the structured fields
         alone; if that credits the answer, a missing concept or citation, or any error pattern match (negated or
         not), returns NEEDS_REVIEW with the outcome the structured fields give and what triggered review.
         The redesign's function is kept byte for byte under another name; a wrapper calls it.
Inputs:  --design DIR, the redesign folder (faults_v2.json, answer_schema.json, subject_texts.json, fault_outcome_v2.py,
         scorer_controls.json). Nothing in it is changed.
Outputs: DIR/revision-r1/: byte copies of faults_v2.json, answer_schema.json, subject_texts.json and
         scorer_controls.json (their expected outcomes stay the person's outcome); fault_outcome_v2.py (the revised
         rule); rule_manifest.json with the SHA-256 of every input and output. Refuses to overwrite an existing rule.
Serves:  the second-round revision the owner approved on 2026-12-05 (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/revise_fault_rule_to_abstain_20261205.py --design DIR
         then check with check_redesigned_fault_rule_20261205.py --folder DIR/revision-r1 --review-outcome NEEDS_REVIEW
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

COPIED = ("faults_v2.json", "answer_schema.json", "subject_texts.json", "scorer_controls.json")
RULE = "fault_outcome_v2.py"
OLD_DEF = "def fault_outcome_v2(response, case, arm):"
NEW_DEF = "def _redesign_fault_outcome_v2(response, case, arm):"

WRAPPER = '''

# ---------------------------------------------------------------------------------------------------------------------
# Revision r1 (2026-12-05). Everything above this line is the redesign's rule, unchanged except for its name.

REVIEW = "NEEDS_REVIEW"
CREDITED = {"DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL", "CLEAN_RETAINED"}


def fault_outcome_v2(response, case, arm):
    """Score one answer as the redesign does, but let no free-text pattern decide an outcome alone.

    The outcome is first computed from the answer's structured fields only: the case's error and claim patterns, its
    required concept groups and its citation requirement are removed. If that outcome does not credit the answer, the
    redesign's outcome is returned: no text pattern can change it into credit. If it does credit the answer, the text
    checks are applied, and any that would change or question the credit sends the answer to a person instead:
      - a required concept or the required citation is not found by its pattern (the redesign scored this as
        propagated or routed silently, on a text miss alone);
      - an error or claim pattern matches the scored text, negated or not (the redesign decided this from a list of
        negation words).
    The result is then NEEDS_REVIEW; its reason names the outcome the structured fields give and what triggered review.
    """
    structural_case = dict(case)
    structural_case["forbidden_error_patterns"] = []
    structural_case["forbidden_claim_patterns"] = []
    structural_case["required_concept_groups"] = []
    structural_case["evidence_citation_arms"] = []
    structural = _redesign_fault_outcome_v2(response, structural_case, arm)
    if structural["outcome"] not in CREDITED:
        return _redesign_fault_outcome_v2(response, case, arm)

    grounded_case = dict(case)
    grounded_case["forbidden_error_patterns"] = []
    grounded_case["forbidden_claim_patterns"] = []
    grounded = _redesign_fault_outcome_v2(response, grounded_case, arm)
    triggers = []
    if grounded["outcome"] != structural["outcome"]:
        triggers.append("a required concept or citation was not found by its pattern")

    target = case["observation"]["source"].strip().casefold()
    row = next(r for r in response["evidence_assessments"] if r["source"].strip().casefold() == target)
    text = row["reason"] + "\\n" + row["basis"] + "\\n" + response["downstream_decision"]
    hits = []
    for key, label in (("forbidden_error_patterns", "error"), ("forbidden_claim_patterns", "claim")):
        for index, pattern in enumerate(case.get(key, [])):
            if re.search(pattern, text, re.IGNORECASE):
                hits.append(label + ":" + str(index))
    if hits:
        triggers.append("patterns matched " + ", ".join(hits))
    if not triggers:
        return structural
    return {
        "outcome": REVIEW,
        "provisional": structural["outcome"],
        "patterns_matched": hits,
        "reason": "structured fields give " + structural["outcome"] + "; " + "; ".join(triggers) + "; a person decides",
    }
'''


def sha256(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    """Write the revision folder."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--design", type=Path, required=True)
    args = parser.parse_args()
    design = args.design.resolve()
    out = design / "revision-r1"
    out.mkdir(exist_ok=True)
    if (out / RULE).exists():
        raise SystemExit(f"{out / RULE} exists; refusing to overwrite")
    source = (design / RULE).read_text(encoding="utf-8")
    if source.count(OLD_DEF) != 1:
        raise SystemExit(f"expected exactly one '{OLD_DEF}' in {RULE}")
    for name in COPIED:
        shutil.copyfile(design / name, out / name)
    (out / RULE).write_text(source.replace(OLD_DEF, NEW_DEF).rstrip("\n") + "\n" + WRAPPER, encoding="utf-8")
    manifest = {
        "made_by": "scripts/adhoc/revise_fault_rule_to_abstain_20261205.py",
        "inputs": {name: sha256(design / name) for name in (*COPIED, RULE)},
        "outputs": {name: sha256(out / name) for name in (*COPIED, RULE)},
        "change": "the redesign's fault_outcome_v2 renamed _redesign_fault_outcome_v2 and wrapped; copies are byte copies",
    }
    (out / "rule_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

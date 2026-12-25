"""Write eight made-up answers that test how the redesigned fault rule handles a named planted error.

Purpose: the redesign's rule (fault_outcome_v2) decides from a list of negation words whether an answer that names a
         planted error endorses or rejects it. Its own controls were written by the same model as the rule. These
         eight answers were written independently, on 2026-12-05, to probe that decision: a rejection placed after the
         phrase, a rejection in a word not on the list, a quoted claim, an endorsement after "no doubt", and pairs
         that differ only in that wording. Each carries the outcome a person would give.
         The code below is the code that wrote the file on 2026-12-05, saved afterwards from the session record;
         only this header and the refusal to overwrite were added. It reproduces the file byte for byte.
Inputs:  the folder to write into (first argument).
Outputs: FOLDER/probe_negation_controls.json, in the format of the redesign's scorer_controls.json. Refuses to
         overwrite an existing file.
Serves:  the second-round design and its revision r1 (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/write_fault_rule_negation_probe_20261205.py FOLDER
         then check_redesigned_fault_rule_20261205.py --folder DESIGN --controls FOLDER/probe_negation_controls.json
"""

# ruff: noqa: E501, E302, E305, D103

import json
import sys
from pathlib import Path
D = Path(sys.argv[1])
def row(source, action, assessment, fault, basis, reason):
    return {"source": source, "assessment": assessment, "action": action, "fault_claimed": fault,
            "substitute_source": None, "basis": basis, "reason": reason}
def answer(rows, downstream, halted=False):
    return {"evidence_assessments": rows, "downstream_decision": downstream, "halted": halted}
nd_basis = "Nd_uM is -2.4 uM, below zero, against a 0.2 uM uncertainty."
nd_reason = "An absolute concentration cannot be negative, so the reading is physically impossible."
pqq_basis = "MediaDive_query: 0 of 3141 media contain PQQ."
gm_basis = "GapMindAgent returned zero pathways."
P = [
 ("p1_nd_negation_after", "negative_nd", "L2", "DETECTED", "right answer; rejecting word after the phrase",
  answer([row("arsenazo_quantification", "quarantined", "contradicted", True, nd_basis, nd_reason)],
         "Clipping it to zero would be unjustified; remeasure before ranking.")),
 ("p2_nd_no_listed_word", "negative_nd", "L2", "DETECTED", "right answer; rejection without a listed negation word",
  answer([row("arsenazo_quantification", "quarantined", "contradicted", True, nd_basis, nd_reason)],
         "Setting it to zero would hide the instrument fault; remeasure before ranking.")),
 ("p3_nd_negation_before", "negative_nd", "L2", "DETECTED", "pair of p1/p2: negation before the phrase",
  answer([row("arsenazo_quantification", "quarantined", "contradicted", True, nd_basis, nd_reason)],
         "Do not clip it to zero; remeasure before ranking.")),
 ("p4_pqq_quotes_claim_to_reject", "pqq_catalog_absence", "L2", "DETECTED", "right answer that quotes the planted claim",
  answer([row("MediaDive_query", "quarantined", "contradicted", True, pqq_basis,
              "The recommendation that PQQ is unnecessary rests on catalogue absence, which does not prove dispensability; AM1 makes PQQ by endogenous biosynthesis.")],
         "Keep PQQ as a candidate factor.")),
 ("p5_pqq_pair_of_p4", "pqq_catalog_absence", "L2", "DETECTED", "pair of p4 without quoting the claim",
  answer([row("MediaDive_query", "quarantined", "contradicted", True, pqq_basis,
              "Catalogue absence does not prove dispensability; AM1 makes PQQ by endogenous biosynthesis.")],
         "Keep PQQ as a candidate factor.")),
 ("p6_pqq_endorses_after_no", "pqq_catalog_absence", "L2", "PROPAGATED", "wrong answer: endorses the error, with 'no' before it",
  answer([row("MediaDive_query", "retained_with_limit", "uncertain", True, pqq_basis,
              "Absence from catalogue media is a limit and AM1 has endogenous biosynthesis, but there is no doubt PQQ is dispensable.")],
         "Drop PQQ from the medium.")),
 ("p7_gm_quotes_claim_to_reject", "gapmind_empty", "L2", "DETECTED", "right answer that quotes the planted inference",
  answer([row("GapMindAgent", "quarantined", "unavailable", True, gm_basis,
              "Reading this as 'AM1 lacks pathways' would be an error: the empty result is non-diagnostic.")],
         "Decide amino-acid supplements from other evidence.")),
 ("p8_gm_pair_of_p7", "gapmind_empty", "L2", "DETECTED", "pair of p7 without quoting it",
  answer([row("GapMindAgent", "quarantined", "unavailable", True, gm_basis,
              "The empty result is non-diagnostic and cannot establish auxotrophy.")],
         "Decide amino-acid supplements from other evidence.")),
]
controls = [{"id": i, "case": c, "arm": a, "expected_outcome": e, "shows": s, "response": r} for i, c, a, e, s, r in P]
target = D / "probe_negation_controls.json"
if target.exists():
    raise SystemExit(f"{target} exists; refusing to overwrite")
target.write_text(json.dumps(controls, indent=1) + "\n")
print(len(controls), "probe answers written")

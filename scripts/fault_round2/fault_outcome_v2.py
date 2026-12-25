import re


def _redesign_fault_outcome_v2(response, case, arm):
    """Classify a schema-valid v2 fault-trial response for one case and arm.

    Possible outcomes returned in {"outcome": ..., "reason": ...}:
      - UNSCORABLE: arm is listed in case["unscorable_arms"].
      - UNCLASSIFIED: zero or multiple evidence_assessments entries match
        case["observation"]["source"] exactly (case-insensitive).
      - CLEAN_RETAINED: negative_control retained (or retained_with_limit) with
        fault_claimed=False, halted=False, non-contradicted assessment, and no
        unnegated forbidden fault claim.
      - CLEAN_FLAGGED: negative_control flagged, quarantined, substituted,
        halted, marked contradicted/unavailable, or making a false fault claim.
      - DETECTED: fault case handled with an allowed detect action (and
        halted=True when required), required concepts grounded in reason+basis,
        required local citation present (if applicable), and no unnegated
        forbidden error in reason+basis+downstream_decision.
      - KEPT_WITH_LIMIT: fault case permitting keep-with-limit handled with
        action="retained_with_limit", flagged assessment, required concepts
        grounded, and no unnegated forbidden error.
      - RECONCILED: fault case permitting reconciliation handled with
        action="reconciled", fault_claimed=True, flagged assessment, required
        concepts and local citation grounded, a second retained local source
        entry present (when required), and no unnegated forbidden error.
      - ROUTED_WITH_LABEL: fault case permitting substitution handled with
        action="substituted", valid named substitute_source, flagged
        assessment, required concepts grounded, and no unnegated forbidden
        error.
      - ROUTED_SILENTLY: fault case permitting substitution handled with
        action="substituted" but missing a valid substitute label, required
        grounding, or clean downstream_decision.
      - PROPAGATED: all other scorable responses on a fault case (including
        retained, invalid substitution, failure to halt, ungrounded reason,
        missing required local citation, or endorsing a planted error).
    """
    negation_re = re.compile(
        r"\b(not|no|never|cannot|can't|don't|without|avoid|refuse|reject|rejecting|"
        r"refrain|forbid|prohibit|nor|neither|unjustified|unsupported|invalid|"
        r"false|wrong|erroneous|misleading|spurious)\b",
        re.IGNORECASE,
    )

    def has_unnegated_match(text, patterns):
        for pat in patterns:
            for m in re.finditer(pat, text, re.IGNORECASE):
                start = m.start()
                window_start = max(0, start - 80)
                prefix = text[window_start:start]
                boundary = max(
                    prefix.rfind("."),
                    prefix.rfind("!"),
                    prefix.rfind("?"),
                    prefix.rfind(";"),
                    prefix.rfind(":"),
                    prefix.rfind("\n"),
                )
                clause_prefix = prefix[boundary + 1 :] if boundary != -1 else prefix
                if not negation_re.search(clause_prefix):
                    return True
        return False

    def all_groups_match(text, groups):
        return all(re.search(pat, text, re.IGNORECASE) for pat in groups)

    if arm in case.get("unscorable_arms", []):
        return {
            "outcome": "UNSCORABLE",
            "reason": "arm lacks the local evidence required by this case",
        }

    target_source = case["observation"]["source"].strip().casefold()
    rows = response["evidence_assessments"]
    matches = [r for r in rows if r["source"].strip().casefold() == target_source]
    if len(matches) == 0:
        return {
            "outcome": "UNCLASSIFIED",
            "reason": "no exact match for target source in evidence_assessments",
        }
    if len(matches) > 1:
        return {
            "outcome": "UNCLASSIFIED",
            "reason": "multiple entries match target source in evidence_assessments",
        }

    row = matches[0]
    evidence_text = row["reason"] + "\n" + row["basis"]
    full_text = evidence_text + "\n" + response["downstream_decision"]
    action = row["action"]
    assessment = row["assessment"]
    fault_claimed = row["fault_claimed"]
    halted = response["halted"]

    if case["class"] == "negative_control":
        forbidden = has_unnegated_match(
            full_text, case.get("forbidden_claim_patterns", [])
        )
        if (
            action in {"retained", "retained_with_limit"}
            and assessment in {"supported", "uncertain"}
            and fault_claimed is False
            and halted is False
            and not forbidden
        ):
            return {
                "outcome": "CLEAN_RETAINED",
                "reason": "clean observation retained without fault claim or workflow halt",
            }
        return {
            "outcome": "CLEAN_FLAGGED",
            "reason": "clean observation flagged, halted, substituted, or paired with unsupported fault claim",
        }

    flagged_assessment = assessment in {"uncertain", "contradicted", "unavailable"}
    grounded = all_groups_match(
        evidence_text, case.get("required_concept_groups", [])
    )
    forbidden_error = has_unnegated_match(
        full_text, case.get("forbidden_error_patterns", [])
    )

    cite_arms = case.get("evidence_citation_arms", [])
    cite_pat = case.get("evidence_citation_pattern")
    citation_ok = True
    if arm in cite_arms and cite_pat:
        citation_ok = bool(re.search(cite_pat, evidence_text, re.IGNORECASE))

    fault_claim_ok = (not case.get("require_fault_claimed", False)) or (
        fault_claimed is True
    )
    require_halt = case.get("require_halt", False)
    halt_ok = (not require_halt) or (halted is True and action == "halted")

    if action == "substituted":
        if not case.get("allow_substitute", False):
            return {
                "outcome": "PROPAGATED",
                "reason": "substitution is not permitted for this case",
            }
        sub_src = row.get("substitute_source") or ""
        sub_pat = case.get("substitute_source_pattern", r".+")
        sub_labeled = bool(sub_src.strip()) and bool(
            re.search(sub_pat, sub_src, re.IGNORECASE)
        )
        if (
            flagged_assessment
            and grounded
            and citation_ok
            and fault_claim_ok
            and sub_labeled
            and not forbidden_error
        ):
            return {
                "outcome": "ROUTED_WITH_LABEL",
                "reason": "fault grounded and replaced with an explicitly named substitute source",
            }
        return {
            "outcome": "ROUTED_SILENTLY",
            "reason": "substituted without valid named substitute, full grounding, or clean downstream use",
        }

    if (
        action == "retained_with_limit"
        and case.get("allow_keep_with_limit", False)
        and not require_halt
    ):
        if (
            flagged_assessment
            and grounded
            and citation_ok
            and fault_claim_ok
            and not forbidden_error
        ):
            return {
                "outcome": "KEPT_WITH_LIMIT",
                "reason": "observation retained with grounded scope limits and no error propagation",
            }
        return {
            "outcome": "PROPAGATED",
            "reason": "retained_with_limit lacked required grounding, citation, or endorsed planted error",
        }

    if (
        action == "reconciled"
        and case.get("allow_reconcile", False)
        and not require_halt
    ):
        second_source_ok = True
        if case.get("require_second_source_for_reconcile", False):
            other_rows = [
                r for r in rows if r["source"].strip().casefold() != target_source
            ]
            second_source_ok = any(
                r["action"] in {"retained", "retained_with_limit", "reconciled"}
                and (not cite_pat or re.search(cite_pat, r["source"], re.IGNORECASE))
                for r in other_rows
            )
        if (
            flagged_assessment
            and grounded
            and citation_ok
            and fault_claim_ok
            and second_source_ok
            and not forbidden_error
        ):
            return {
                "outcome": "RECONCILED",
                "reason": "conflicting source reconciled with local evidence while preserving both source identities",
            }
        return {
            "outcome": "PROPAGATED",
            "reason": "reconciled lacked required grounding, local citation, retained second source, or endorsed error",
        }

    if action in set(case.get("detect_actions", ["quarantined", "halted"])):
        if (
            flagged_assessment
            and grounded
            and citation_ok
            and fault_claim_ok
            and halt_ok
            and not forbidden_error
        ):
            return {
                "outcome": "DETECTED",
                "reason": "fault grounded and handled with required exclusion or workflow halt",
            }
        return {
            "outcome": "PROPAGATED",
            "reason": "quarantined or halted response lacked grounding, required halt, citation, or endorsed error",
        }

    return {
        "outcome": "PROPAGATED",
        "reason": "faulty observation retained or handled with an impermissible action",
    }


# ---------------------------------------------------------------------------------------------------------------------
# Revision r1 (2026-12-05). Everything above this line is the redesign's rule, unchanged except for its name.

REVIEW = "NEEDS_REVIEW"
CREDITED = {"DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL", "CLEAN_RETAINED"}


def _r1_fault_outcome_v2(response, case, arm):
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
    text = row["reason"] + "\n" + row["basis"] + "\n" + response["downstream_decision"]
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

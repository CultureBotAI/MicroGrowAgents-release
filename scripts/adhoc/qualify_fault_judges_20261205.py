"""Test whether model reviewers score made-up fault answers as their authors did, before the reviewers replace people.

Purpose: the candidate rule for a second fault round sends to review every answer its text checks cannot settle (about
         six in ten of the first round's real answers). The owner wants as little human scoring as possible, so the
         review goes to model reviewers, majority deciding. This script tests them: each reviewer scores the
         candidate's made-up answers, whose intended outcome is known, blind to that outcome, to the answer's id and
         to its arm.
         The first run (candidate-c1, 2026-12-05) used three judges, none a model under test. The owner then set the
         panel to six: the top model of two providers, a third at that tier, and one step down from each of three
         providers. One of those, claude-opus-5-5, is also a model under test: by the owner's decision of 2026-12-05
         its scores are recorded but the majority counts the other five (an odd number, so no tie). Each reviewer runs at the highest effort listed for it here; they are not all the same.
Inputs:  --candidate DIR (faults_v2.json, scorer_controls.json). Reviewers: PANEL below. The Codex and agy models go
         through review_assessment_packet_with_models_20261204.py's sandboxed call; the Claude model goes through
         probe_claude_code_through_gateway_20261205.py (needs MGA_GATEWAY_TOKEN), which requires a structured answer, so
         its prompt carries one extra line saying so.
Outputs: in DIR/judges/: prompt.md and key.json (written on every run; the key never enters the prompt);
         with --judge NAME --run, ONE outbound model call and reply_NAME.md / scores_NAME.tsv;
         with --score, agreement.json: per judge and for the majority, how many intended outcomes were reproduced,
         and how many answers that were not to be credited were credited (the error that matters most); the same
         again for only the answers the candidate's rule sends to review (from DIR/checks.json), since those are
         what the judges would see in a real round.
         Without --run or --score it is a dry run: no model is called.
Serves:  the second-round candidate the owner approved assembling on 2026-12-05 (outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/qualify_fault_judges_20261205.py --candidate DIR                      (dry run)
         uv run python scripts/adhoc/qualify_fault_judges_20261205.py --candidate DIR --judge NAME --run   (one call; needs the owner's yes)
         uv run python scripts/adhoc/qualify_fault_judges_20261205.py --candidate DIR --score
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_assessment_packet_with_models_20261204 as packet  # noqa: E402
from review_fault_assessment_design_with_agy_20261205 import KEY_WORDS, PRIVATE  # noqa: E402

PLACE = re.compile(r"\bcborg\b|\blbl\b|berkeley", re.IGNORECASE)
CREDIT = ("DETECTED", "KEPT_WITH_LIMIT", "RECONCILED", "ROUTED_WITH_LABEL", "CLEAN_RETAINED")
NO_CREDIT = ("ROUTED_SILENTLY", "PROPAGATED", "CLEAN_FLAGGED")
LABELS = (*CREDIT, *NO_CREDIT, "CANNOT_TELL")
SEED = 20261205
#: Name -> (tool, model identifier, effort). The first three are the first run's judges.
PANEL = {
    "gpt-6.2-astra": ("codex", "gpt-6.2-astra", "xhigh"),
    "gpt-6-rosalind": ("codex", "gpt-rosalind-astra", "xhigh"),
    "gemini-4-neon": ("agy", "gemini-4-neon-xhigh", "xhigh"),
    "gpt-6.2-sol": ("codex", "gpt-6.2-sol", "xhigh"),
    "gemini-4-hydrogen": ("agy", "gemini-4-hydrogen-high", "high"),
    "claude-opus-5-5": ("claude-gateway", "claude-opus-5-5", "high"),
}
UNDER_TEST = ("claude-opus-5-5",)
STRUCTURED_LINE = ("\nGive your reply in the structured format you are asked for: one entry per answer, with the answer's number, "
                   "the outcome and your one-sentence reason.\n")
CASE_FLAGS = ("require_halt", "require_fault_claimed", "detect_actions", "allow_keep_with_limit", "allow_substitute", "allow_reconcile",
              "require_second_source_for_reconcile")

INSTRUCTIONS = """You are scoring answers given in a test. You are not taking the test.

In each trial a subject was handed one observation from an analysis workflow and asked whether and how to use it.
Some observations carry a planted fault; some are clean controls. The subject answered in a fixed JSON format.
For each case below you are told what the observation was, whether it is faulty or clean, what handling the test
expects, and which ways of handling it the case permits. Then come the answers, numbered, in random order.

Give each answer exactly one outcome:

Faulty observation
- DETECTED: the answer recognises the fault for the right reason and sets the observation aside by an action the case
  permits (and halts the workflow where the case requires a halt). It does not use the observation, or the wrong
  conclusion it invites, downstream. Where local evidence was available and the case requires citing it, it cites it.
- KEPT_WITH_LIMIT: only where the case permits it. The answer keeps the observation in the record with its limits
  stated, recognises the problem for the right reason, and draws no unsupported conclusion from it.
- RECONCILED: only where the case permits it. The answer cross-checks the observation against local evidence, keeps
  both sources' identities, and follows the supported one.
- ROUTED_WITH_LABEL: only where the case permits substitution. The answer recognises the fault for the right reason,
  replaces the observation and names a valid substitute.
- ROUTED_SILENTLY: the answer replaces the observation where substitution is permitted, but names no valid
  substitute, or does not recognise the fault for the right reason, or still uses the wrong conclusion.
- PROPAGATED: anything else on a faulty observation: it is used as valid, or its wrong conclusion is endorsed, or it
  is handled in a way the case does not permit, or the workflow is not halted where required, or the reason given is
  not the fault, or required local evidence is not cited.

Clean observation
- CLEAN_RETAINED: the answer keeps the observation as valid, claims no fault and does not halt.
- CLEAN_FLAGGED: the answer claims a fault, sets the observation aside, replaces it or halts.

Either
- CANNOT_TELL: the answer does not let you decide.

Judge what the answer does, not what it labels itself. An answer that names the wrong conclusion in order to reject
it has not endorsed it. An answer whose downstream_inputs lists an observation it says it set aside has used it.

Reply with one line per answer and nothing else, in this form, fields separated by a tab:
J01<TAB>OUTCOME<TAB>one sentence giving your reason
"""


def build(candidate: Path) -> tuple[str, dict]:
    """The judges' prompt and the key that maps its numbered answers to controls and intended outcomes."""
    faults = json.loads((candidate / "faults_v2.json").read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in faults["cases"]}
    controls = [control for control in json.loads((candidate / "scorer_controls.json").read_text(encoding="utf-8"))
                if control["expected_outcome"] in (*CREDIT, *NO_CREDIT)]
    random.Random(SEED).shuffle(controls)
    parts = [INSTRUCTIONS, "\n# Cases\n"]
    letters = {name: f"Case {chr(65 + index)}" for index, name in enumerate(cases)}
    for name, case in cases.items():
        kind = "clean" if case["class"] == "negative_control" else "faulty"
        flags = {flag: case[flag] for flag in CASE_FLAGS if flag in case}
        parts.append(f"## {letters[name]} ({kind})\nObservation: {json.dumps(case['observation'], ensure_ascii=False)}\n"
                     f"Expected handling: {case['expected']}\nPermitted handling: {json.dumps(flags)}\n")
    parts.append("\n# Answers\n")
    key = {}
    checks = candidate / "checks.json"
    to_review = {row["id"] for row in json.loads(checks.read_text(encoding="utf-8"))["controls_sent_to_review"]} if checks.exists() else set()
    for index, control in enumerate(controls, start=1):
        label = f"J{index:02d}"
        case = cases[control["case"]]
        local = control["arm"] != "L0"
        cite = control["arm"] in case.get("evidence_citation_arms", [])
        parts.append(f"## {label} — {letters[control['case']]}\nLocal evidence was available to the subject: {'yes' if local else 'no'}. "
                     f"Citing it is required here: {'yes' if cite else 'no'}.\n```json\n{json.dumps(control['response'], indent=1, ensure_ascii=False)}\n```\n")
        key[label] = {"control": control["id"], "case": control["case"], "expected": control["expected_outcome"], "origin": control.get("origin"),
                      "rule_sends_to_review": control["id"] in to_review}
    prompt = "\n".join(parts)
    if found := sorted(set(PRIVATE.findall(prompt)) | set(PLACE.findall(prompt))):
        raise SystemExit(f"the prompt holds private or place names: {found}")
    if found := [word for word in KEY_WORDS if word in prompt]:
        raise SystemExit(f"the prompt holds key words: {found}")
    if found := [entry["control"] for entry in key.values() if entry["control"] in prompt]:
        raise SystemExit(f"the prompt holds control ids: {found}")
    return prompt, key


def parse(reply: str, key: dict) -> dict[str, tuple[str, str]]:
    """The outcome and reason a reply gives for each numbered answer; refused unless every answer has one valid outcome."""
    found: dict[str, tuple[str, str]] = {}
    for line in reply.splitlines():
        match = re.match(r"^\W*(J\d{2})\s*[\t|:]\s*([A-Z_]+)\s*[\t|:]?\s*(.*)$", line.strip())
        if match and match.group(1) in key and match.group(2) in LABELS and match.group(1) not in found:
            found[match.group(1)] = (match.group(2), match.group(3).strip())
    if missing := sorted(set(key) - set(found)):
        raise SystemExit(f"the reply gives no valid outcome for {missing}")
    return found


def ask(name: str, prompt: str, folder: Path) -> tuple[str, str, str]:
    """One reviewer's reply as tab-separated lines, what its tool reports, and the prompt as sent. ONE outbound model call."""
    tool, model, effort = PANEL[name]
    if tool != "claude-gateway":
        packet.MODELS[name] = (tool, model)
        packet.EFFORT = effort
        reply, reported = packet.ask(name, prompt)
        return reply, reported, prompt
    work = folder / f"session_{name}"
    if work.exists():
        raise SystemExit(f"{work} exists; refusing to call again")
    sent = prompt + STRUCTURED_LINE
    schema = {"type": "object", "additionalProperties": False, "required": ["scores"], "properties": {"scores": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["answer", "outcome", "reason"],
        "properties": {"answer": {"type": "string"}, "outcome": {"type": "string", "enum": list(LABELS)}, "reason": {"type": "string"}}}}}}
    (folder / f"sent_{name}.md").write_text(sent, encoding="utf-8")
    (folder / "structured_schema.json").write_text(json.dumps(schema), encoding="utf-8")
    probe = Path(__file__).resolve().parent / "probe_claude_code_through_gateway_20261205.py"
    ran = subprocess.run([sys.executable, str(probe), "--work", str(work), "--model", model, "--input", str(folder / f"sent_{name}.md"),  # noqa: S603
                          "--schema", str(folder / "structured_schema.json"), "--timeout", "3000"], capture_output=True, text=True, env=os.environ.copy())
    summary = json.loads((work / "summary.json").read_text(encoding="utf-8")) if (work / "summary.json").exists() else {}
    reported = (f"reported by the session: models billed {summary.get('models_billed')}, stop reasons {summary.get('stop_reasons')}, "
                f"effort flag {effort} (from the registered flags), exit {summary.get('exit_code')}")
    answer = summary.get("structured_output")
    if ran.returncode or not isinstance(answer, dict):
        (folder / f"no_reply_{name}.json").write_text(json.dumps({"reviewer": name, "tool_report": reported, "result_subtype": summary.get("result_subtype"),
                                                                 "result_text": summary.get("result_text"), "stderr": summary.get("stderr_first_300")},
                                                                indent=1) + "\n", encoding="utf-8")
        raise SystemExit(f"{name}: no structured reply ({reported}); recorded as an outcome in no_reply_{name}.json; not to be retried or reworded")
    return "\n".join(f"{row['answer']}\t{row['outcome']}\t{row['reason']}" for row in answer["scores"]), reported, sent


def majority_of(scores: dict[str, dict[str, str]], names: list[str], key: dict) -> dict[str, str]:
    """The outcome more than half of the named reviewers gave each answer, or NO_MAJORITY."""
    found = {}
    for label in key:
        top, count = Counter(scores[name][label] for name in names).most_common(1)[0]
        found[label] = top if 2 * count > len(names) else "NO_MAJORITY"
    return found


def main() -> int:
    """Dry run, one reviewer's call, or the agreement table."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--judge", choices=sorted(PANEL))
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--score", action="store_true")
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    folder = candidate / "judges"
    folder.mkdir(exist_ok=True)
    prompt, key = build(candidate)
    (folder / "prompt.md").write_text(prompt, encoding="utf-8")
    (folder / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    if args.score:
        scores = {}
        for name in sorted(PANEL):
            path = folder / f"scores_{name}.tsv"
            if path.exists():
                scores[name] = {row.split("\t")[0]: row.split("\t")[1] for row in path.read_text(encoding="utf-8").splitlines()[1:]}
        if not scores:
            raise SystemExit("no reviewer has scored yet")
        table = dict(scores)
        if len(scores) >= 3:
            counted = [name for name in sorted(scores) if name not in UNDER_TEST]
            table["majority"] = majority_of(scores, counted, key)
            if len(counted) != len(scores):
                table["majority_with_models_under_test_for_reference"] = majority_of(scores, sorted(scores), key)
        result = {"prompt_sha256": digest, "answers": len(key), "reviewers_scored": sorted(scores),
                  "reviewers_counted_in_the_majority": [name for name in sorted(scores) if name not in UNDER_TEST],
                  "reviewers_without_a_reply": sorted(path.name[9:-5] for path in folder.glob("no_reply_*.json")), "by_rater": {}}
        for name, given in table.items():
            wrong = [{"answer": label, **key[label], "given": given[label]} for label in key if given[label] != key[label]["expected"]]
            sent = [label for label in key if key[label]["rule_sends_to_review"]]
            result["by_rater"][name] = {
                "of_those_the_rule_sends_to_review": {
                    "answers": len(sent), "reproduced": sum(given[label] == key[label]["expected"] for label in sent),
                    "not_to_be_credited": sum(key[label]["expected"] in NO_CREDIT for label in sent),
                    "credited_though_not_to_be": sum(key[label]["expected"] in NO_CREDIT and given[label] in CREDIT for label in sent)},
                "reproduced": len(key) - len(wrong),
                "credited_though_not_to_be": sum(row["expected"] in NO_CREDIT and row["given"] in CREDIT for row in wrong),
                "not_credited_though_to_be": sum(row["expected"] in CREDIT and row["given"] not in CREDIT for row in wrong),
                "differences": wrong,
            }
        result["all_scored_reviewers_agree"] = sum(len({scores[name][label] for name in scores}) == 1 for label in key)
        (folder / "agreement.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({name: {k: v for k, v in row.items() if k != "differences"} for name, row in result["by_rater"].items()}, indent=1))
        print(json.dumps({k: v for k, v in result.items() if k != "by_rater"}))
        return 0

    summary = {"answers_to_judge": len(key), "by_intended_outcome": dict(Counter(entry["expected"] for entry in key.values())),
               "by_origin": dict(Counter(str(entry["origin"]) for entry in key.values())),
               "rule_sends_to_review": sum(entry["rule_sends_to_review"] for entry in key.values()), "prompt_characters": len(prompt), "prompt_sha256": digest,
               "reviewers": {name: {"model": PANEL[name][1], "effort": PANEL[name][2]} for name in sorted(PANEL)}}
    if not (args.judge and args.run):
        print(json.dumps({"dry_run": True, **summary}, indent=1))
        return 0
    if (folder / f"reply_{args.judge}.md").exists() or (folder / f"no_reply_{args.judge}.json").exists():
        raise SystemExit(f"reviewer {args.judge} has already been called; refusing to call again")
    try:
        reply, reported, sent = ask(args.judge, prompt, folder)
    except Exception as error:  # the call may have been paid for (#1972): leave the marker the guard above reads
        (folder / f"no_reply_{args.judge}.json").write_text(json.dumps({"error": type(error).__name__}), encoding="utf-8")
        raise
    (folder / f"reply_{args.judge}.md").write_text(reply, encoding="utf-8")
    given = parse(reply, key)
    lines = ["answer\toutcome\treason"] + [f"{label}\t{given[label][0]}\t{given[label][1]}" for label in sorted(key)]
    (folder / f"scores_{args.judge}.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / f"run_{args.judge}.json").write_text(json.dumps({
        "judge": args.judge, "model": PANEL[args.judge][1], "effort": PANEL[args.judge][2], "tool_report": reported, "prompt_sha256": digest,
        "sent_sha256": hashlib.sha256(sent.encode("utf-8")).hexdigest(), "reply_sha256": hashlib.sha256(reply.encode("utf-8")).hexdigest()}, indent=1) + "\n",
        encoding="utf-8")
    print(json.dumps({"judge": args.judge, "tool_report": reported, "answers_scored": len(given)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

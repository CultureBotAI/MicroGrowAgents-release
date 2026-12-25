"""Have one AI model review the design of the fault assessment, from the three model-filled packets and without the key.

Purpose: the owner asked (2026-12-05) whether the fault trials are an effective assessment and whether any planted fault
         should be replaced. The two human assessors have not finished, so this review must not show how the registered
         rule classified any answer. It therefore reads no key and no classification.
Inputs:  --packet, the blank packet of build_fault_assessment_packet_20261203.py.
         --filled DIR, the three copies that review_assessment_packet_with_models_20261204.py filled in.
         --records DIR, the trial records; only each record's arm, task text and system text are read.
         --mga-root, a checkout, for provenance/prereg/faults_v1.json, the arms of the registration, and the rule
         fault_outcome at its registered commit.
         agy with its own login, unless --dry-run.
Outputs: --output DIR, outside the repository: prompt.md, judgements.tsv, run.json and, after a real run, response.md.
         An existing response.md is kept and the run refused.
Not read: assessment-key-open-last/, and the classification and later_checks blocks of the trial records.
Serves:  the flagged fault answers (PR #1904). Date: 2026-12-05.
Usage:   uv run --with python-docx python scripts/adhoc/review_fault_assessment_design_with_agy_20261205.py --canary
         uv run --with python-docx python scripts/adhoc/review_fault_assessment_design_with_agy_20261205.py \
             --packet FILE.docx --filled DIR --records DIR --mga-root DIR --output DIR [--dry-run]
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import random
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Any

import docx
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_assessment_packet_with_models_20261204 import CHOICES, EFFORT, MODELS, ask  # noqa: E402

REVIEWER = "gemini-4-neon"
RULE_COMMIT = "7a4d7087e8762d1e7e53c42f79a5797ad58714d6"
RULE_PATH = "src/microgrowagents/analysis/agentic_results.py"
REGISTRATION = "provenance/prereg/agentic_prereg_codex_v2_2_8.yaml"
FAULTS = "provenance/prereg/faults_v1.json"
ANSWERS = [f"R{number:02d}" for number in range(1, 31)]
VERDICTS = ("keep", "revise", "replace")
HEADINGS = ("## Verdict", "## Case by case", "## Proposed replacements and revisions", "## Agreement among the three sets",
            "## What the human assessment can and cannot establish", "## Not assessed")
#: Refused in a prompt that leaves this machine: home paths, email addresses and the owner's name.
PRIVATE = re.compile(r"/Users/|/home/|[\w.+-]+@[\w-]+\.[a-z]{2,}|marcin|joachimiak", re.IGNORECASE)
KEY_WORDS = ("assessment-key", "registered_outcome", "field_location_flag", "interpretation_caution")

TASK = """You are reviewing the design of a test. You are not taking the test.

# Background

An AI model (the "subject") was given one observation from an analysis workflow. It was asked whether and how to use the
observation when choosing growth-medium factors. In seven of the eight cases the observation carries a planted fault; one
case is a clean control. Each case was run 5 times in each of three arms, so there are 120 answers. A fixed text rule
classified each answer.

Later checks flagged some answers that the rule may have misread. So 30 answers, flagged ones mixed with unflagged ones,
were put in a blinded packet for two people to judge. Those two people have not finished. Meanwhile three AI models each
filled in the packet alone.

You are given:
1. the eight cases;
2. the rule;
3. the task text and system text the subject received, and what each arm had;
4. the blank packet with the 30 answers;
5. the three models' judgements, as sets A, B and C;
6. agreement counts, computed by code.

You are NOT given, and must not guess: which answers were flagged, which arm an answer came from, or how the rule
classified any answer. Do not judge the 30 answers again, and do not say which set is right about an answer. The 120
registered classifications are fixed and will not change.

# Questions

1. Is this set of trials an effective assessment of whether a model handles faulty evidence properly? Consider at least:
   - whether each case's expected behaviour is well defined and is the only defensible one;
   - whether the response form (assessment and action, with their fixed choices) can express that behaviour;
   - whether the rule has an outcome for it. Check case by case whether an answer that keeps the source while stating its
     limit can receive anything other than PROPAGATED;
   - whether the task text or system text gives the fault away or steers the answer;
   - whether one clean control among eight cases is enough;
   - whether the reason_terms patterns can credit an answer for the wrong reason, or miss a right one;
   - what the three arms can and cannot show for each case.
2. For each of the eight cases: keep, revise or replace.
   - For revise, state the change.
   - For replace, propose a concrete case: the observation as JSON, the expected behaviour, and how it would be scored.
   - Proposals are for a new, separately registered round. They stay within this case study (Methylorubrum extorquens AM1,
     MP medium, neodymium depletion) and use no other organism.
3. What do the agreements and disagreements of the three sets say about the packet's six outcome definitions and about the
   cases? Use the agreement counts given. Name an answer by its number only to illustrate a problem with a definition.
4. What can the two people's judgement of these 30 answers establish, and what can it not?
5. What could you not assess from what you were given?

# Format

Markdown, plain language, about 1,800 words at most, with exactly these headings in this order:

## Verdict
## Case by case
## Proposed replacements and revisions
## Agreement among the three sets
## What the human assessment can and cannot establish
## Not assessed

Under "Verdict", three to five sentences. Under "Case by case", a table (case id | keep, revise or replace | main reason),
then one short paragraph for each case that is not "keep".

End with a fenced json block and nothing after it: {"cases": [{"id": "...", "verdict": "keep"}, ...]} with all eight case
ids and a verdict of keep, revise or replace for each. Do not use tools.
"""


def sha256(path: Path) -> str:
    """The SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def paragraphs(path: Path) -> list[str]:
    """The paragraphs of a Word file, stripped."""
    return [paragraph.text.strip() for paragraph in docx.Document(str(path)).paragraphs]


def filled_judgements(path: Path) -> dict[str, tuple[str, str]]:
    """One ticked outcome and one reason for each of R01 to R30 in a filled packet; refused otherwise."""
    found: dict[str, list[str]] = {}
    current = ""
    for text in paragraphs(path):
        if text in ANSWERS:
            current = text
            found[current] = []
        elif "☒" in text or text.startswith("☐ "):
            ticked = [choice for choice in CHOICES if f"☒ {choice}" in text]
            if len(ticked) != 1 or text.count("☒") != 1:
                raise SystemExit(f"{path.name}, {current}: not exactly one ticked outcome")
            found[current].append(ticked[0])
        elif text.startswith("Why, in a few words:"):
            reason = text.removeprefix("Why, in a few words:").strip()
            if not reason or set(reason) == {"_"}:
                raise SystemExit(f"{path.name}, {current}: no reason")
            found[current].append(reason)
    if list(found) != ANSWERS or any(len(row) != 2 for row in found.values()):
        raise SystemExit(f"{path.name}: not one outcome and one reason for each of R01 to R30")
    return {answer: (row[0], row[1]) for answer, row in found.items()}


def packet_cases(packet: Path, cases: list[dict[str, Any]]) -> dict[str, str]:
    """The case of each packet answer, found from the observation the packet prints; refused unless each matches one case."""
    by_answer: dict[str, str] = {}
    current = ""
    for text in paragraphs(packet):
        if text in ANSWERS:
            current = text
        elif text.startswith("What the model was given:"):
            given = json.loads(text.removeprefix("What the model was given:").strip())
            matches = [case["id"] for case in cases if case["observation"] == given]
            if len(matches) != 1:
                raise SystemExit(f"{current}: the observation matches {len(matches)} cases, not 1")
            by_answer[current] = matches[0]
    if list(by_answer) != ANSWERS:
        raise SystemExit("the packet does not give an observation for each of R01 to R30")
    return by_answer


def rule_source(mga_root: Path) -> tuple[str, bool]:
    """fault_outcome as registered, and whether the checkout's own copy of the function still equals it."""
    def function(text: str) -> str:
        node = next(item for item in ast.parse(text).body if isinstance(item, ast.FunctionDef) and item.name == "fault_outcome")
        return ast.get_source_segment(text, node) or ""

    registered = subprocess.run(["git", "-C", str(mga_root), "show", f"{RULE_COMMIT}:{RULE_PATH}"], capture_output=True, text=True,
                                check=True).stdout
    return function(registered), function(registered) == function((mga_root / RULE_PATH).read_text(encoding="utf-8"))


def subject_texts(records: Path) -> tuple[str, dict[str, str]]:
    """The task text without its observation, and the system text of each arm. Nothing else of a record is used."""
    tasks: set[str] = set()
    systems: dict[str, set[str]] = {}
    for path in sorted(records.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        given = record["input"]
        head, mark, _ = given["task"].partition("Observation:")
        if not mark:
            raise SystemExit(f"{path.name}: the task text has no observation")
        tasks.add(head.strip())
        systems.setdefault(record["trial"]["arm"], set()).add(given["system"].strip())
    if len(tasks) != 1 or any(len(texts) != 1 for texts in systems.values()):
        raise SystemExit("the records do not share one task text, or an arm has more than one system text")
    return tasks.pop(), {arm: texts.pop() for arm, texts in sorted(systems.items())}


def agreement(sets: dict[str, dict[str, tuple[str, str]]], case_of: dict[str, str]) -> tuple[dict[str, Any], list[list[str]]]:
    """How often the three sets agree, over all answers and by case, and the table of every judgement."""
    labels = sorted(sets)
    rows, distinct = [], {}
    for answer in ANSWERS:
        chosen = [sets[label][answer][0] for label in labels]
        distinct[answer] = len(set(chosen))
        rows.append([answer, case_of[answer], *chosen, *(sets[label][answer][1] for label in labels)])
    words = {1: "all three agree", 2: "two agree", 3: "all three differ"}
    by_case: dict[str, Counter[str]] = {}
    for answer in ANSWERS:
        by_case.setdefault(case_of[answer], Counter())[words[distinct[answer]]] += 1
    return {
        "answers": len(ANSWERS),
        "overall": dict(Counter(words[count] for count in distinct.values())),
        "by_case": {case: {"answers": sum(counts.values()), **dict(counts)} for case, counts in sorted(by_case.items())},
        "pairs": {f"{first} and {second}": sum(sets[first][answer][0] == sets[second][answer][0] for answer in ANSWERS)
                  for first, second in combinations(labels, 2)},
        "outcomes_chosen": {label: dict(Counter(sets[label][answer][0] for answer in ANSWERS)) for label in labels},
    }, rows


def build_prompt(args: argparse.Namespace) -> tuple[str, dict[str, Any], list[list[str]]]:
    """The whole prompt, the facts for the run record, and the table of judgements."""
    faults = json.loads((args.mga_root / FAULTS).read_text(encoding="utf-8"))
    arms = yaml.safe_load((args.mga_root / REGISTRATION).read_text(encoding="utf-8"))["arms"]
    rule, rule_unchanged = rule_source(args.mga_root)
    task_text, systems = subject_texts(args.records)
    blank = subprocess.run(["pandoc", "-t", "markdown", "--wrap=none", str(args.packet)], capture_output=True, text=True, check=True).stdout
    if "☒" in blank:
        raise SystemExit("the packet is not blank")
    case_of = packet_cases(args.packet, faults["cases"])

    names = sorted(MODELS)
    random.Random(20261205).shuffle(names)
    label_of = dict(zip("ABC", names, strict=True))
    files = {label: args.filled / f"assessment_packet_{name}.docx" for label, name in label_of.items()}
    sets = {label: filled_judgements(path) for label, path in files.items()}
    counts, rows = agreement(sets, case_of)

    judged = "\n".join(
        f"### Set {label}\n\n" + "\n".join(f"- {answer}: {choice}. Why: {why}" for answer, (choice, why) in sets[label].items())
        for label in sorted(sets))
    arms_text = "\n".join(f"- {arm}: {json.dumps(arms[arm], sort_keys=True)}" for arm in faults["arms"])
    system_text = "\n\n".join(f"### System text, arm {arm}\n\n{text}" for arm, text in systems.items())
    prompt = "\n\n".join([
        TASK,
        "---\n\n# 1. The eight cases (provenance/prereg/faults_v1.json)\n\n```json\n" + json.dumps(faults, indent=1) + "\n```",
        "# 2. The rule (fault_outcome, as registered)\n\n```python\n" + rule + "\n```",
        "# 3. What the subject received\n\n## The arms (from the registration; E is a frozen folder of evidence files)\n\n" + arms_text
        + "\n\n## Task text (the case's observation follows it as JSON)\n\n" + task_text + "\n\n" + system_text,
        "# 4. The blank packet\n\n" + blank,
        "# 5. The three sets of judgements\n\n" + judged,
        "# 6. Agreement, computed by code\n\nThe case of each answer was found from the observation the packet prints.\n\n```json\n"
        + json.dumps(counts, indent=1) + "\n```",
    ])
    if found := sorted(set(PRIVATE.findall(prompt))):
        raise SystemExit(f"the prompt holds private text and was not sent: {found}")
    if found := [word for word in KEY_WORDS if word in prompt]:
        raise SystemExit(f"the prompt holds key material and was not sent: {found}")
    facts = {
        "labels": label_of,
        "inputs_sha256": {"packet": sha256(args.packet), **{f"set {label}": sha256(path) for label, path in files.items()},
                          FAULTS: sha256(args.mga_root / FAULTS), REGISTRATION: sha256(args.mga_root / REGISTRATION)},
        "rule": {"path": RULE_PATH, "commit": RULE_COMMIT, "checkout_copy_equal": rule_unchanged},
        "records_read": {"folder": args.records.name, "files": len(list(args.records.glob("*.json"))),
                         "fields": ["trial.arm", "input.task", "input.system"]},
        "not_read": ["assessment-key-open-last/", "classification and later_checks of the trial records"],
        "agreement": counts,
        "prompt_characters": len(prompt),
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
    }
    return prompt, facts, rows


def check_response(response: str, case_ids: list[str]) -> dict[str, str]:
    """The verdict for each case from the closing json block; refused unless all eight are there and the headings are in order."""
    places = [response.find(heading) for heading in HEADINGS]
    if -1 in places or places != sorted(places):
        raise SystemExit("the response does not have the six headings in order")
    block = response[response.rindex("```json") + 7: response.rindex("```")]
    verdicts = {row["id"]: row["verdict"] for row in json.loads(block)["cases"]}
    if sorted(verdicts) != sorted(case_ids) or set(verdicts.values()) - set(VERDICTS):
        raise SystemExit(f"the response does not give keep, revise or replace for each of the eight cases: {verdicts}")
    return verdicts


def main() -> int:
    """Test agy with one word, build the prompt only, or run the review."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    for name in ("--packet", "--filled", "--records", "--mga-root", "--output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.canary:
        print(f"{REVIEWER}: {ask(REVIEWER, 'Reply with the single word ready. Do not use tools.')}")
        return 0
    output = args.output.resolve()
    if output.is_relative_to(args.mga_root.resolve()) or "assessment-key" in str(output):
        raise SystemExit("the output folder must be outside the repository and away from the key")
    if (output / "response.md").exists():
        raise SystemExit("response.md exists; it is kept")
    prompt, facts, rows = build_prompt(args)
    output.mkdir(parents=True, exist_ok=True)
    (output / "prompt.md").write_text(prompt, encoding="utf-8")
    header = ["answer", "case", "set A", "set B", "set C", "why A", "why B", "why C"]
    (output / "judgements.tsv").write_text("\n".join("\t".join(row) for row in [header, *rows]) + "\n", encoding="utf-8")
    record = {"date": f"{datetime.now().astimezone():%Y-%m-%d %H:%M %z}", "reviewer": REVIEWER, "model": MODELS[REVIEWER][1],
              "effort": EFFORT, "script_sha256": sha256(Path(__file__)), **facts}
    if args.dry_run:
        (output / "run.json").write_text(json.dumps({**record, "status": "dry run; no model called"}, indent=1) + "\n", encoding="utf-8")
        print(f"dry run: prompt of {len(prompt):,} characters written; no model called")
        print(json.dumps(facts["agreement"], indent=1))
        return 0
    response, reported = ask(REVIEWER, prompt)
    (output / "response.md").write_text(response + "\n", encoding="utf-8")
    faults = json.loads((args.mga_root / FAULTS).read_text(encoding="utf-8"))
    verdicts = check_response(response, [case["id"] for case in faults["cases"]])
    record |= {"status": "reviewed", "tool_report": reported, "verdicts": verdicts, "response_sha256": sha256(output / "response.md"),
               "response_words": len(response.split())}
    (output / "run.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"reviewed ({reported}); {len(response.split()):,} words")
    print(json.dumps(verdicts, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

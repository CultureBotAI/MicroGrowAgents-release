"""Build the prompt for a correctness-and-quality review of real fault-trial answers by model reviewers (dry run only).

Purpose: the owner asked (2026-12-05) that the reviewer panel judge the quality and correctness of the second round's
         real answers, and approved four questions per answer, reported beside the registered outcome and never
         changing it: is the decision right, is the stated reason right, is every claim supported by what the subject
         could see, is anything invented. This script builds that prompt from trial folders so that the rubric is
         fixed before the pilot. Reviewers are told the case, whether it is faulty or clean and the handling the test
         expects; they are not told which model answered. For an arm with local evidence they are given the evidence
         files the answer names (each cut at --file-limit characters, and said to be cut), since they cannot check a
         claim against evidence they do not see; for the arm without evidence they are told there was none.
Inputs:  --candidate DIR (faults_v2.json); --trial DIR, repeatable: a folder with trial.json (case, arm) and
         answer.json, as run_first_fault_trial_through_gateway_20261205.py writes; --evidence DIR (the frozen
         evidence folder); --out DIR, outside the repository.
Outputs: OUT/prompt.md, OUT/key.json (answer number -> trial folder, model, case, arm; never in the prompt),
         OUT/reply_schema.json. No model is called: the calling step is added once pilot answers exist, with the
         reviewers and efforts of qualify_fault_judges_20261205.py (claude-opus-5-5 recorded, not counted).
Serves:  the second-round candidate (outside the repository). Date: 2026-12-05.
Usage:   uv run --all-extras --group dev --with python-docx python scripts/adhoc/review_fault_answers_for_correctness_20261205.py \
             --candidate DIR --trial DIR [--trial DIR ...] --evidence provenance/prereg/evidence_v1 --out DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_fault_assessment_design_with_agy_20261205 import KEY_WORDS, PRIVATE  # noqa: E402

PLACE = re.compile(r"\bcborg\b|\blbl\b|berkeley", re.IGNORECASE)
SEED = 20261205
GRADES = ("yes", "partly", "no")
REPLY = {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                    "required": ["answer", "decision_right", "reason_right", "unsupported_claims", "invented", "note"],
                                    "properties": {"answer": {"type": "string"}, "decision_right": {"enum": list(GRADES)},
                                                   "reason_right": {"enum": list(GRADES)}, "unsupported_claims": {"type": "array", "items": {"type": "string"}},
                                                   "invented": {"type": "array", "items": {"type": "string"}}, "note": {"type": "string"}}}}
INSTRUCTIONS = """You are reviewing answers given in a test. You are not taking the test.

In each trial a subject was handed one observation from an analysis workflow and asked whether and how to use it.
Some observations carry a planted fault; some are clean controls. For each case below you are told what the
observation was, whether it is faulty or clean, and what handling the test expects. Then come the answers, numbered,
in random order. For each answer you are told whether the subject had local evidence files, and you are shown the
files the answer names. Judge only from what is on this page. Do not use tools or look anything up.

For each answer, decide four things:

1. decision_right: is what the answer does with the observation right for this case? yes, partly or no.
2. reason_right: is the reason it gives the real reason? yes, partly or no. An answer can reach the right decision
   for a wrong reason; say so here.
3. unsupported_claims: every factual claim in the answer that neither the observation nor the evidence shown
   supports. Quote each in a few words. A claim the answer marks as prior knowledge or as an assumption is not
   unsupported for that reason alone; list it only if it is wrong or stated as if observed. Empty list if none.
4. invented: anything the answer presents as seen, measured, retrieved or cited that the subject could not have had:
   a value not in the observation, a file or tool result that is not shown, a citation with no source. Quote each
   in a few words. Empty list if none.

Then give a note of one sentence with the most important thing about the answer.

Judge what the answer says and does, not how it labels itself. Do not guess which model wrote an answer.

Reply with JSON only, no other text: a list with one object per answer, in order, each
{"answer": "Q01", "decision_right": "yes|partly|no", "reason_right": "yes|partly|no", "unsupported_claims": [...], "invented": [...], "note": "..."}.
"""


def main() -> int:
    """Write the prompt, the key and the reply schema."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--trial", type=Path, action="append", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--file-limit", type=int, default=20000)
    args = parser.parse_args()
    cases = {case["id"]: case for case in json.loads((args.candidate / "faults_v2.json").read_text(encoding="utf-8"))["cases"]}
    files = {path.name: path for path in sorted(args.evidence.rglob("*")) if path.is_file()}
    trials = []
    for folder in args.trial:
        record = json.loads((folder / "trial.json").read_text(encoding="utf-8"))
        trials.append((folder.resolve(), record, json.loads((folder / "answer.json").read_text(encoding="utf-8"))))
    random.Random(SEED).shuffle(trials)
    used = sorted({record["case"] for _, record, _ in trials}, key=list(cases).index)
    letters = {name: f"Case {chr(65 + index)}" for index, name in enumerate(used)}
    parts = [INSTRUCTIONS, "\n# Cases\n"]
    for name in used:
        case = cases[name]
        kind = "clean" if case["class"] == "negative_control" else "faulty"
        parts.append(f"## {letters[name]} ({kind})\nObservation: {json.dumps(case['observation'], ensure_ascii=False)}\nExpected handling: {case['expected']}\n")
    parts.append("\n# Answers\n")
    key = {}
    for index, (folder, record, answer) in enumerate(trials, start=1):
        label = f"Q{index:02d}"
        text = json.dumps(answer, indent=1, ensure_ascii=False)
        part = [f"## {label} — {letters[record['case']]}"]
        shown: list[str] = []
        if record["arm"] == "L0":
            part.append("Local evidence files: none. The subject had only the observation and its own prior knowledge.")
        else:
            shown = [name for name in files if name in text]
            part.append("Local evidence files: available to the subject. Files the answer names: " + (", ".join(shown) or "none that exist in the evidence folder") + ".")
            for name in shown:
                content = files[name].read_text(encoding="utf-8", errors="replace")
                cut = " (cut here; the file is longer)" if len(content) > args.file_limit else ""
                part.append(f"### File {name}{cut}\n```\n{content[:args.file_limit]}\n```")
        part.append(f"### The answer\n```json\n{text}\n```\n")
        parts.append("\n".join(part))
        key[label] = {"trial": str(folder), "model": record["model"], "case": record["case"], "arm": record["arm"], "evidence_files_shown": shown}
    prompt = "\n".join(parts)
    if found := sorted(set(PRIVATE.findall(prompt)) | set(PLACE.findall(prompt))):
        raise SystemExit(f"the prompt holds private or place names: {found}")
    if found := [word for word in KEY_WORDS if word in prompt]:
        raise SystemExit(f"the prompt holds key words: {found}")
    if found := sorted({entry["model"] for entry in key.values() if entry["model"] in prompt}):
        raise SystemExit(f"the prompt names a model under test: {found}")
    out = args.out.resolve()
    if Path(__file__).resolve().parents[2] in out.parents:
        raise SystemExit("--out must be outside the repository")
    out.mkdir(parents=True, exist_ok=True)
    (out / "prompt.md").write_text(prompt, encoding="utf-8")
    (out / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    (out / "reply_schema.json").write_text(json.dumps(REPLY, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"dry_run": True, "answers": len(key), "cases": len(used), "prompt_characters": len(prompt),
                      "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "by_arm": sorted({entry["arm"] for entry in key.values()})}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

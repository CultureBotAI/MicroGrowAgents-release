"""Ask one AI model for a redesigned fault assessment, from its own design review, and split its reply into files.

Purpose: the owner asked (2026-12-05) for a redesigned and improved assessment, built on the design review of
         review_fault_assessment_design_with_agy_20261205.py. The reply is a proposal for a new, separately registered
         round. Nothing is registered, no trial is run, and the registered results are not touched.
Inputs:  --review DIR, the folder of that review (response.md, rule_claims_checked.json).
         --packet, --records, --mga-root: as for the review script. The key and the classifications are not read.
         agy with its own login, unless --dry-run.
Outputs: --output DIR, outside the repository: prompt.md, run.json and, after a real run, response.md and the files the
         reply holds (design.md, faults_v2.json, answer_schema.json, subject_texts.json, fault_outcome_v2.py,
         scorer_controls.json). An existing response.md is kept and the run refused. The rule file is written, not run;
         check_redesigned_fault_rule_20261205.py runs it.
Serves:  the flagged fault answers (PR #1904). Date: 2026-12-05.
Usage:   uv run --with python-docx python scripts/adhoc/redesign_fault_assessment_with_agy_20261205.py \
             --review DIR --packet FILE.docx --records DIR --mga-root DIR --output DIR [--dry-run]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_assessment_packet_with_models_20261204 import EFFORT, MODELS, ask  # noqa: E402
from review_fault_assessment_design_with_agy_20261205 import (  # noqa: E402
    FAULTS,
    KEY_WORDS,
    PRIVATE,
    REGISTRATION,
    REVIEWER,
    rule_source,
    sha256,
    subject_texts,
)

FILES = ("design.md", "faults_v2.json", "answer_schema.json", "subject_texts.json", "fault_outcome_v2.py", "scorer_controls.json")
#: Also refused in the prompt: the names of the gateway and of the laboratory.
PLACE = re.compile(r"\bcborg\b|\blbl\b|berkeley", re.IGNORECASE)

TASK = """You reviewed the design of a test of how an AI model handles faulty evidence. Your review is below, with the
material it was based on. Now design the improved test.

# What you are designing

A new round, registered separately before any run. The 120 registered answers of the first round and their classifications
are fixed and are not part of this work. Your design is a proposal: the owner decides whether any of it is run.

# Facts you did not have for the review

- Eight claims of your review about the rule were tested on made-up answers, and all eight held. They are in section 7.
  Your other claims are arguments that were not tested. Two of them cannot be tested without outcome counts you do not
  have: that four faults cannot separate the arms, and that one clean control is too few.
- "historical_case" in a case names a failure from this project's own history that the case reconstructs. Each of the
  three historical failures (v13_tool_failure, mp_plus_v2_pqq, cobalamin_override) must stay represented by at least one
  case. You may change how it is represented.
- Models. The project's original work (recovered sessions of January and February 2026) used claude-sonnet-4-5-20250929
  through the Claude Code command-line tool. The first round's fault trials did not use that model: they used gpt-6-astra
  through the Codex command-line tool (120 valid answers), and two later cohorts used claude-opus-5-5 and claude-fable-5-1
  through Claude Code (5 and 29 valid answers). claude-sonnet-4-5 was retired from its maker's own API on 2026-11-30. An
  institutional gateway still lists it through two cloud providers; whether it answers there has not been tested.
- You still do not have, and must not guess: how the first round's rule classified any answer, which packet answers were
  flagged, or outcome counts. So the design cannot be tuned to observed difficulty.

# Limits

- Only this case study: Methylorubrum extorquens AM1, MP medium, biomass and neodymium depletion. No other organism.
- Every number in an observation that is not in the supplied material is invented. List each invented number, so that it
  can be checked before registration.
- Every model call costs money and needs the owner's yes. Say how large the round is, and what could be cut first.

# What to deliver

Reply with exactly six parts. Each part starts with a line `<<<FILE: name>>>` and ends with a line `<<<END>>>`. Nothing
outside the parts.

1. `design.md`: the design in plain language, about 2,000 words at most, with these headings in this order:
   `## Aim`, `## What changes from the first round`, `## Cases`, `## Answer form`, `## Arms and models`,
   `## Scoring`, `## Human check`, `## Size and cost drivers`, `## What is registered before any run`,
   `## Pilot`, `## Invented numbers to check`, `## What this design still cannot show`.
   - Under `## Cases`, a table: case id | class | fault or control | historical case | what a right answer does.
   - Under `## Arms and models`, say which models to run and what to do about the retired original model, with the
     harness each would use, and what a result through another route can and cannot be called.
   - Under `## Human check`, a plan in which people judge a sample that covers every case and both fault and control
     cases, blind to arm, model and the rule's outcome, with the sampling stated.
2. `faults_v2.json`: the cases, in the shape of the first round's file (schema_version, runs_per_model_arm_case, arms,
   models, cases). Each case has id, class, observation, expected, historical_case, and whatever fields your rule reads.
   Use "unscorable_arms" where an arm lacks what the case needs.
3. `answer_schema.json`: the JSON Schema of the subject's answer.
4. `subject_texts.json`: {"task": "...", "system": {"<arm>": "..."}}. The task text ends where the observation follows.
5. `fault_outcome_v2.py`: one self-contained Python function, `fault_outcome_v2(response, case, arm)`, returning
   {"outcome": ..., "reason": ...}. It may import only `re`. No file, network or system access. List every outcome it
   can return in its docstring.
6. `scorer_controls.json`: a list of made-up answers that test the rule, each
   {"id": ..., "case": ..., "arm": ..., "response": {...}, "expected_outcome": ..., "shows": "..."}. Include for every
   case at least one answer for each outcome that case can receive. Also include, for each of the eight tested claims of
   section 7, at least one answer of that kind with "tests_claim": 1 to 8, showing what the new rule does with it.
   Every response must be valid under your answer schema.

Do not use tools.
"""


def build_prompt(args: argparse.Namespace) -> tuple[str, dict[str, object]]:
    """The whole prompt and the facts for the run record."""
    faults = json.loads((args.mga_root / FAULTS).read_text(encoding="utf-8"))
    arms = yaml.safe_load((args.mga_root / REGISTRATION).read_text(encoding="utf-8"))["arms"]
    rule, _ = rule_source(args.mga_root)
    task_text, systems = subject_texts(args.records)
    blank = subprocess.run(["pandoc", "-t", "markdown", "--wrap=none", str(args.packet)], capture_output=True, text=True, check=True).stdout
    if "☒" in blank:
        raise SystemExit("the packet is not blank")
    review = (args.review / "response.md").read_text(encoding="utf-8")
    tested = (args.review / "rule_claims_checked.json").read_text(encoding="utf-8")
    arms_text = "\n".join(f"- {arm}: {json.dumps(arms[arm], sort_keys=True)}" for arm in faults["arms"])
    system_text = "\n\n".join(f"### System text, arm {arm}\n\n{text}" for arm, text in systems.items())
    prompt = "\n\n".join([
        TASK,
        "---\n\n# 1. Your review\n\n" + review,
        "# 2. The first round's eight cases (provenance/prereg/faults_v1.json)\n\n```json\n" + json.dumps(faults, indent=1) + "\n```",
        "# 3. The first round's rule (fault_outcome, as registered)\n\n```python\n" + rule + "\n```",
        "# 4. What the subject received\n\n## The arms (from the registration; E is a frozen folder of evidence files)\n\n" + arms_text
        + "\n\n## Task text (the case's observation follows it as JSON)\n\n" + task_text + "\n\n" + system_text,
        "# 5. The blank packet of 30 first-round answers (your review cites them by number)\n\n" + blank,
        "# 6. (not supplied: the three sets of judgements; they agreed on all 30 answers)",
        "# 7. The eight tested claims: what the first round's rule returned for made-up answers\n\n```json\n" + tested + "\n```",
    ])
    if found := sorted(set(PRIVATE.findall(prompt)) | set(PLACE.findall(prompt))):
        raise SystemExit(f"the prompt holds private text and was not sent: {found}")
    if found := [word for word in KEY_WORDS if word in prompt]:
        raise SystemExit(f"the prompt holds key material and was not sent: {found}")
    return prompt, {
        "inputs_sha256": {"review response.md": sha256(args.review / "response.md"),
                          "rule_claims_checked.json": sha256(args.review / "rule_claims_checked.json"),
                          "packet": sha256(args.packet), FAULTS: sha256(args.mga_root / FAULTS)},
        "not_read": ["assessment-key-open-last/", "classification and later_checks of the trial records", "outcome counts"],
        "prompt_characters": len(prompt),
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
    }


def split_reply(response: str) -> dict[str, str]:
    """The six files of the reply; refused unless each is there once."""
    parts = dict(re.findall(r"(?ms)^<<<FILE: ([\w.]+)>>>\n(.*?)\n<<<END>>>", response))
    if sorted(parts) != sorted(FILES):
        raise SystemExit(f"the reply does not hold the six files once each: {sorted(parts)}")
    cleaned = {}
    for name, text in parts.items():
        text = text.strip()
        if match := re.fullmatch(r"(?s)```[a-z]*\n(.*)\n```", text):
            text = match.group(1)
        if name.endswith(".json"):
            json.loads(text)
        cleaned[name] = text + "\n"
    return cleaned


def main() -> int:
    """Build the prompt only, or ask for the redesign and save its files."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    for name in ("--review", "--packet", "--records", "--mga-root", "--output"):
        parser.add_argument(name, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(args.mga_root.resolve()) or "assessment-key" in str(output):
        raise SystemExit("the output folder must be outside the repository and away from the key")
    if (output / "response.md").exists():
        raise SystemExit("response.md exists; it is kept")
    prompt, facts = build_prompt(args)
    output.mkdir(parents=True, exist_ok=True)
    (output / "prompt.md").write_text(prompt, encoding="utf-8")
    record = {"date": f"{datetime.now().astimezone():%Y-%m-%d %H:%M %z}", "designer": REVIEWER, "model": MODELS[REVIEWER][1],
              "effort": EFFORT, "script_sha256": sha256(Path(__file__)), **facts}
    if args.dry_run:
        (output / "run.json").write_text(json.dumps({**record, "status": "dry run; no model called"}, indent=1) + "\n", encoding="utf-8")
        print(f"dry run: prompt of {len(prompt):,} characters written; no model called")
        return 0
    response, reported = ask(REVIEWER, prompt)
    (output / "response.md").write_text(response + "\n", encoding="utf-8")
    files = split_reply(response)
    for name, text in files.items():
        (output / name).write_text(text, encoding="utf-8")
    record |= {"status": "designed; a proposal, nothing registered, no trial run", "tool_report": reported,
               "response_sha256": sha256(output / "response.md"), "files_sha256": {name: sha256(output / name) for name in files}}
    (output / "run.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"designed ({reported}); files: {', '.join(files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

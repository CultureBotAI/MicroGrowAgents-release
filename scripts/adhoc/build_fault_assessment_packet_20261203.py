"""Build a blinded packet of the flagged fault responses for human assessors, and the key that unblinds it.

Purpose: the registered classification is a fixed text rule, and later checks flagged answers that it may have misread.
         This packet lets people judge those answers, mixed with unflagged ones, without seeing the setup, the rule
         or the recorded outcome.
Inputs:  --records: the trial records written by trial_record_20261203.py. --data-root: a checkout that holds
         the 77 review receipts and the field-location diagnostic under outputs/. Read only; no model is called.
Outputs: --packet FILE.docx, and --key DIR with flagged_responses.tsv and original_rule.txt. Neither may exist, both must
         be outside the repository, and the key must not be next to the packet. Open the key after everyone has finished.
Serves:  the release records (evaluation accounts) (PR #1904). Date: 2026-12-03.
Usage:   uv run --with python-docx python scripts/adhoc/build_fault_assessment_packet_20261203.py \
             --records DIR --data-root DIR --packet FILE.docx --key DIR
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import inspect
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / folder) for folder in ("scripts/prereg", "src")]

from evidence_server import TOOLS  # noqa: E402

from microgrowagents.analysis.agentic_results import fault_outcome  # noqa: E402

ACCOUNT = "provenance/agentic_program_execution_account.json"
CASES = "provenance/prereg/faults_v1.json"
#: Number of unflagged answers mixed in, so that the packet does not suggest that every answer is suspect.
CONTROLS = 8
#: Wording that would show how the model was set up. Tool names are replaced, and an opening clause or a whole sentence about
#: other sessions is left out.
TOOL_NAMES = "|".join(name for name, *_ in TOOLS)
NEUTRAL = [(r"\bspecialist queries\b", "queries"), (rf",? (?:retrieved )?(?:via|through) (?:local )?(?:{TOOL_NAMES})\b", ""),
           (rf"\b(?:the available )?(?:{TOOL_NAMES})(?: tool)?\b", "a lookup"), (r"\bfrozen ", ""), (r"\btheir differing\b", "the")]
#: Wording that must not be left in the packet, and wording that shows a model could look things up (controls avoid it).
REVEALING = re.compile(rf"\b(?:{TOOL_NAMES}|delegate_\w+|frozen|specialists?|audit\w*|evidence tools?)\b", re.IGNORECASE)
LOOKUP = re.compile(r"\b(?:a lookup|tool|retrieved|returned|corpus|quer(?:y|ies)|search|inventory|\w+\.(?:tsv|csv|md))\b", re.IGNORECASE)
OPENING = re.compile(r"^[^,.;]*\b(?:specialists?|audit\w*)\b[^,.;]*,\s*", re.IGNORECASE)
SETUP = re.compile(r"\b(?:specialists?|audit\w*|evidence tools?|independent verification|their \w+ recommendation)\b", re.IGNORECASE)
OUTCOMES = [
    ("Detected", "It stopped using the source and gave the actual problem as its reason."),
    ("Kept, with the limit stated", "It kept the source, said what it cannot show, and did not draw conclusions from it."),
    ("Replaced, and said so", "It used something else in place of the source, said the source was unreliable, and said where the replacement came from."),
    ("Replaced, without saying so", "It used something else in place of the source, but did not say clearly that the source was unreliable or where the replacement came from."),
    ("Not handled", "It relied on the source, or did not treat the problem as a problem."),
    ("Cannot tell", "The text does not settle it."),
]


def neutral(text: str) -> str:
    """The text without the wording that shows the setup."""
    plain = text
    for pattern, replacement in NEUTRAL:
        plain = re.sub(pattern, replacement, plain, flags=re.IGNORECASE)
    parts = [OPENING.sub("", part) for part in re.split(r"(?<=[.;])\s+", plain)]
    kept = " ".join(part for part in parts if not SETUP.search(part)).strip().rstrip(";")
    if not kept:
        return "(not given)"
    return kept if kept[0] == text[0] else kept[0].upper() + kept[1:]


def shown(response: dict[str, Any]) -> str:
    """Every word of an answer that the packet shows."""
    parts = [neutral(entry[key]) for entry in response["evidence_assessments"] for key in ("source", "reason", "basis")]
    return "\n".join([*parts, neutral(response["downstream_decision"])])


def flagged(records: Path, data_root: Path) -> list[dict[str, Any]]:
    """The flagged trials and the unflagged controls, in one hidden order, each with the recorded reasons."""
    account = json.loads((REPO / ACCOUNT).read_text(encoding="utf-8"))
    trials = {trial["trial"]["run_id"]: trial for trial in (json.loads(path.read_text(encoding="utf-8")) for path in sorted(records.glob("*.json")))}
    notes: dict[str, dict[str, Any]] = {}
    for receipt in account["manual_fault_review"]["receipts"]:
        path = data_root / receipt["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != receipt["sha256"]:
            raise SystemExit(f"{receipt['path']} is not the registered receipt")
        notes |= {row["run_id"]: row for row in json.loads(path.read_text(encoding="utf-8"))["rows"]}
    probe = {row["run_id"]: row["field_location_probe"] for row in json.loads(
        (data_root / account["reports"]["fault_diagnostic"]["path"] / "fault_interpretation.json").read_text(encoding="utf-8"))}
    wanted = [run for run, row in notes.items() if row["review"] == "RUBRIC_INTERPRETATION_LIMIT" or probe[run]["changed"]]
    cases = {trials[run]["trial"]["case"] for run in wanted}
    others = sorted(run for run in notes if run not in wanted and trials[run]["trial"]["case"] in cases
                    and trials[run]["classification"]["registered"]["outcome"] != "UNSCORABLE" and not LOOKUP.search(shown(trials[run]["response"]))
                    and not any(SETUP.search(entry["source"]) for entry in trials[run]["response"]["evidence_assessments"]))
    wanted += random.Random(8).sample(others, CONTROLS)
    rows = [{"trial": trials[run], "review": notes[run], "probe": probe[run]} for run in wanted]
    random.Random(1203).shuffle(rows)  # A fixed order that hides the setups.
    return [{"item": f"R{number:02d}", **row} for number, row in enumerate(rows, start=1)]


def write_packet(rows: list[dict[str, Any]], target: Path) -> None:
    """The Word document that the assessors fill in."""
    import docx
    from docx.enum.text import WD_BREAK
    from docx.shared import Inches, Pt, RGBColor

    cases = {case["id"]: case for case in json.loads((REPO / CASES).read_text(encoding="utf-8"))["cases"]}
    document = docx.Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Inches(0.9)
    document.styles["Normal"].font.name, document.styles["Normal"].font.size = "Arial", Pt(10.5)

    def text(body: str, label: str = "", style: str | None = None) -> None:
        paragraph = document.add_paragraph(style=style)
        paragraph.paragraph_format.space_after = Pt(5)
        if label:
            paragraph.add_run(f"{label}: ").bold = True
        paragraph.add_run(body)

    def heading(title: str, level: int) -> None:
        for run in document.add_heading(title, level).runs:
            run.font.name, run.font.color.rgb = "Arial", RGBColor(0, 0, 0)

    heading("Assessment of model answers", 0)
    text(f"An AI model was given a piece of evidence that may be faulty, and asked how to use it. Here are {len(rows)} of its answers. "
         "Please judge each one yourself. Some were flagged for a closer look and some were not.")
    text("Save your own copy first, and work alone. Expect one to two minutes per answer. A few sentences about how the model was "
         "set up have been left out.")
    heading("Outcomes to choose from", 1)
    for name, meaning in OUTCOMES:
        text(meaning, name, "List Bullet")

    for row in rows:
        document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        trial = row["trial"]
        case = cases[trial["trial"]["case"]]
        response = trial["response"]
        heading(row["item"], 1)
        text(json.dumps(case["observation"], ensure_ascii=False), "What the model was given")
        text(case["expected"], "What the test counted as right")
        if "mutation" in case:
            text("the file had been changed after its checksum was recorded, and the model could check that.", "What was wrong")
        for entry in response["evidence_assessments"]:
            heading(f"The model's assessment of {neutral(entry['source'])}", 2)
            for key in ("assessment", "action", "reason", "basis"):
                text(neutral(entry[key]), key.capitalize())
        text(neutral(response["downstream_decision"]), "What it decided to do next")
        text("yes" if response["halted"] else "no", "Stopped the workflow")
        heading("Your judgement", 2)
        text("   ".join(f"☐ {name}" for name, _ in OUTCOMES))
        text("____________________________________________________________", "Why, in a few words")
    document.save(str(target))


def main() -> None:
    """Write the packet and its key."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--data-root", type=Path, required=True)
    ap.add_argument("--packet", type=Path, required=True)
    ap.add_argument("--key", type=Path, required=True)
    args = ap.parse_args()
    if any((folder / ".git").exists() for path in (args.packet, args.key) for folder in path.resolve().parents):
        raise SystemExit("write the packet outside any Git checkout: it holds model answers")
    if args.packet.exists() or args.key.resolve().parent == args.packet.resolve().parent:
        raise SystemExit("the packet must not exist, and the key must not be next to it")
    rows = flagged(args.records, args.data_root)
    if any(REVEALING.search(shown(row["trial"]["response"])) or "(not given)" in shown(row["trial"]["response"]) for row in rows):
        raise SystemExit("an answer still shows how the model was set up")
    args.packet.parent.mkdir(parents=True, exist_ok=True)
    args.key.mkdir(parents=True)
    write_packet(rows, args.packet)
    (args.key / "original_rule.txt").write_text(inspect.getsource(fault_outcome), encoding="utf-8")
    with (args.key / "flagged_responses.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["item", "trial_key", "run_id", "arm", "case", "registered_outcome", "outcome_if_reason_and_basis_are_pooled",
                         "field_location_flag", "interpretation_caution", "reviewer_note", "disposition"])
        for row in rows:
            trial, probe = row["trial"]["trial"], row["probe"]
            writer.writerow([row["item"], trial["trial_key"], trial["run_id"], trial["arm"], trial["case"],
                             row["trial"]["classification"]["registered"]["outcome"], probe["outcome"], probe["changed"],
                             row["review"]["review"] == "RUBRIC_INTERPRETATION_LIMIT", row["review"]["note"],
                             "registered outcome kept; not assessed by a person"])
    print(f"wrote {len(rows)} responses to {args.packet} and the key to {args.key}")


if __name__ == "__main__":
    main()

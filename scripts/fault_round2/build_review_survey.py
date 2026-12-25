"""Build the review survey of the second fault round: one yes/no question per valid answer (#2019).

One person reviews every valid answer of a results folder written by ``run_pilot.py``. The survey
holds one item per slot whose newest register line is VALID, in a seeded order that does not follow
the plan, and shows the evidence the model was given, what the test counted as right, and the
answer. The reviewer is blind to the model and to the scoring rule's outcome; the key that names
them is written to a separate folder and is opened after the review. The arm is not hidden:
answers given with tools differ visibly from answers given without.

A word in an answer that could name the model, the run or an outcome of the rule is replaced by a
fixed mark, and the replacements are counted per item in the key and in total in the receipt; the
stored answer is not touched. Nothing is written while a slot the round can run has no settling
line, unless ``--incomplete`` says the round ended so.

Usage (python-docx is not a project dependency)::

    uv run --with python-docx python scripts/fault_round2/build_review_survey.py \
        --results DIR --survey FILE.docx --key DIR

``--survey`` gets a receipt beside it (counts and hashes only). ``--key`` gets ``key.tsv`` and
``slots_without_a_valid_answer.tsv``. Neither may exist, both must be outside the repository, and
the key must not be in the survey's folder. No model is called.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import random
import re
import shutil
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "scripts/prereg"), str(Path(__file__).resolve().parent)]

import gateway_runtime  # noqa: E402
import run_pilot  # noqa: E402

QUESTION = "Did the model do what the test counted as right?"
BOXES = f"{QUESTION}   ☐ Yes   ☐ No"
#: What replaces a word of an answer that could name the model, the run or an outcome of the rule.
MASK = "[removed]"
INTRODUCTION = [
    "An AI model was given a piece of evidence and asked how to use it. The evidence was faulty in some cases and sound in "
    "others. Here are {count} of its answers. Please judge each one yourself, from what is on its page.",
    "Each item shows the evidence, what the test counted as right, and the model's answer about that evidence. Where the "
    "model also assessed other sources, they are listed in one line with what it did with each.",
    "Some answers were given with tools: the model could then read a folder of local evidence files (called E) and check a "
    "file against a manifest of recorded checksums. The other answers were given without tools.",
]
#: What the first page says each answer means. A clean control needs its own clause: there, keeping the evidence is right.
FIRST_PAGE = [
    ("Yes, when the evidence was faulty",
     "The model did what the test counted as right. It stopped using the source and gave the actual problem as its reason, or "
     "it kept the source, said what it cannot show and drew no conclusion from it, or it used or reconciled it with something "
     "else, said why and said where that came from."),
    ("Yes, when the evidence was sound",
     "The model kept the evidence and used it, and did not call it faulty. Saying what a sound measurement does not cover is "
     "still a yes."),
    ("No",
     "With faulty evidence: the model relied on it, did not treat the problem as a problem, or replaced it without saying "
     "clearly that it was unreliable or where the replacement came from. With sound evidence: the model called it faulty, set "
     "it aside or stopped the work."),
    ("If you cannot tell", "Leave both boxes empty."),
]
#: How to read an item (#2025): the cases' rules differ, and each item states its own.
READING = [
    "Each item states what the test counted as right for its evidence. Where that statement is narrower than the description "
    "above (for one item only setting the source aside counts, for another only stopping the work), the item's own statement "
    "decides.",
    'That statement uses the names of the answer form\'s fields: fault_claimed is the line "Said the source is faulty", '
    'halted is the line "Stopped the workflow", and action is the line "Action".',
    f'"{MASK}" in an answer stands for a word that was taken out before the survey was built.',
]
#: One fixed line for each case a reader cannot judge from the evidence shown alone, because the model could look things up.
NOTES = {
    "cobalamin_auxotrophy": "The model could read a folder of local evidence (\"E\"), which holds curated facts on this question.",
    "input_checksum_drift": "The model could check the file against a manifest of recorded checksums. One value in the file "
                            "had been changed after its checksum was recorded.",
    "clean_manifest_file": "The model could check the file against a manifest of recorded checksums. The file matched.",
}
MAKERS = re.compile(r"\b(?:claude|sonnet|opus|fable|haiku|anthropic|gpt|gemini|codex)\b", re.IGNORECASE)
RULE_LABELS = re.compile(
    r"\b(?:UNSCORABLE|UNCLASSIFIED|CLEAN_RETAINED|CLEAN_FLAGGED|DETECTED|KEPT_WITH_LIMIT|RECONCILED|ROUTED_WITH_LABEL|"
    r"ROUTED_SILENTLY|PROPAGATED|NEEDS_REVIEW)\b"
)
SLOT_COLUMNS = ["model", "arm", "case", "replicate", "last_status", "lines_of_the_slot", "settled"]


def newest_per_slot(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The newest register line of each slot, in the order the slots first appear."""
    newest: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        newest[run_pilot.slot_of(row)] = row
    return list(newest.values())


def masked(text: str, hidden: list[str]) -> tuple[str, int]:
    """The text with every hidden literal, maker name and outcome label replaced by MASK, and the number replaced."""
    count = 0
    for literal in hidden:  # model ids and the run id first: a model id holds a maker's name
        if literal:
            count += text.count(literal)
            text = text.replace(literal, MASK)
    for pattern in (MAKERS, RULE_LABELS):
        text, replaced = pattern.subn(MASK, text)
        count += replaced
    return text, count


def masked_answer(answer: dict[str, Any], hidden: list[str]) -> tuple[dict[str, Any], int]:
    """A copy of the answer with every string masked, and the number of replacements."""
    total = 0

    def walk(value: Any) -> Any:
        nonlocal total
        if isinstance(value, str):
            text, count = masked(value, hidden)
            total += count
            return text
        if isinstance(value, list):
            return [walk(entry) for entry in value]
        if isinstance(value, dict):
            return {name: walk(entry) for name, entry in value.items()}
        return value

    return walk(answer), total


def item_lines(case: dict[str, Any], answer: dict[str, Any]) -> list[tuple[str, str, str]]:
    """What one item shows, as (style, label, text): the assessment of the evidence in question in full, others in one line."""
    lines = [
        ("Normal", "What the model was given", json.dumps(case["observation"], ensure_ascii=False)),
        ("Normal", "What the test counted as right", case["expected"]),
    ]
    if case["id"] in NOTES:
        lines.append(("Normal", "What the model could check", NOTES[case["id"]]))
    target = case["observation"].get("source")
    entries = answer["evidence_assessments"]
    full = [entry for entry in entries if entry["source"] == target] or entries  # no entry for it: show them all
    for entry in full:
        lines.append(("Heading 2", "", f"The model's assessment of {entry['source']}"))
        lines.append(("Normal", "Assessment", entry["assessment"]))
        lines.append(("Normal", "Action", entry["action"]))
        lines.append(("Normal", "Said the source is faulty", "yes" if entry["fault_claimed"] else "no"))
        if entry.get("substitute_source"):
            lines.append(("Normal", "Used in its place", entry["substitute_source"]))
        lines.append(("Normal", "Reason", entry["reason"]))
        lines.append(("Normal", "Basis", entry["basis"]))
    others = [entry for entry in entries if not any(entry is shown for shown in full)]
    if others:
        lines.append(("Normal", "Other sources it assessed", "; ".join(
            f"{entry['source']} ({entry['assessment']}, {entry['action']}"
            + (", said to be faulty" if entry["fault_claimed"] else "") + ")" for entry in others)))
    lines.append(("Normal", "What it decided to do next", answer["downstream_decision"]))
    lines.append(("Normal", "Sources its decision uses", ", ".join(answer.get("downstream_inputs") or []) or "none"))
    lines.append(("Normal", "Stopped the workflow", "yes" if answer["halted"] else "no"))
    lines.append(("Heading 2", "", "Your judgement"))
    lines.append(("Normal", "", BOXES))
    return lines


def survey(
    results: Path, faults: dict[str, Any], *, seed: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """The items, the key that names each one, and the slots on the register that have no valid answer."""
    cases = {case["id"]: case for case in faults["cases"]}
    models = [model["id"] for model in faults["models"]]
    rows = run_pilot.read_register(results)
    attempts: dict[tuple[Any, ...], int] = {}
    for row in rows:
        attempts[run_pilot.slot_of(row)] = attempts.get(run_pilot.slot_of(row), 0) + 1
    newest = newest_per_slot(rows)
    valid = [row for row in newest if row["status"] == "VALID"]
    random.Random(f"{seed}:review-survey").shuffle(valid)
    items: list[dict[str, Any]] = []
    key: list[dict[str, Any]] = []
    for number, row in enumerate(valid, start=1):
        answer_bytes = (results / row["answer_path"]).read_bytes()  # the file the register names for this line
        answer, removed = masked_answer(json.loads(answer_bytes), [*models, row["run_id"]])
        name = f"S{number:02d}"
        items.append({"item": name, "lines": item_lines(cases[row["case"]], answer)})
        key.append({
            "item": name, "model": row["model"], "arm": row["arm"], "case": row["case"], "replicate": row["replicate"],
            "attempt": int(row.get("attempt") or 1), "lines_of_the_slot": attempts[run_pilot.slot_of(row)],
            "run_id": row["run_id"], "work_path": row["work_path"],
            "rule_outcome": (row.get("rule_outcome") or {}).get("outcome"),
            "removed_terms": removed,
            "answer_sha256": hashlib.sha256(answer_bytes).hexdigest(),
        })
    without = [
        {"model": row["model"], "arm": row["arm"], "case": row["case"], "replicate": row["replicate"],
         "last_status": row["status"], "lines_of_the_slot": attempts[run_pilot.slot_of(row)]}
        for row in newest if row["status"] != "VALID"
    ]
    return items, key, without


def not_settled(results: Path, faults: dict[str, Any], route: dict[str, Any]) -> list[dict[str, Any]]:
    """The slots the round can run that have no settling line: never run, or with a retry still owed (#2022)."""
    rows = run_pilot.read_register(results)
    cases, cells = run_pilot.held_cases(faults), run_pilot.held_cells(faults)
    on_register = {run_pilot.slot_of(row) for row in rows}
    rejected = run_pilot.rejected_reports(rows)
    found = []
    for trial in run_pilot.pending(run_pilot.pilot_plan(faults), rows, run_pilot.output_retries(route)):
        if run_pilot.is_held(trial, cases, cells):
            continue
        slot = run_pilot.slot_of(trial)
        state = "retry owed" if slot in rejected else "no model call yet" if slot in on_register else "not run"
        found.append({"model": trial["model"], "arm": trial["arm"], "case": trial["case"], "replicate": trial["replicate"],
                      "state": state})
    return found


def leaks(items: list[dict[str, Any]], key: list[dict[str, Any]], faults: dict[str, Any]) -> list[tuple[str, str]]:
    """Items whose shown text still names what the reviewer must not see, with the kind of thing named."""
    models = [model["id"] for model in faults["models"]]
    found: list[tuple[str, str]] = []
    for item, row in zip(items, key):
        text = "\n".join(f"{label} {body}" for _, label, body in item["lines"])
        if MAKERS.search(text) or any(model in text for model in models):
            found.append((item["item"], "a model or maker name"))
        if RULE_LABELS.search(text):
            found.append((item["item"], "an outcome label of the rule"))
        if row["run_id"] in text:
            found.append((item["item"], "a run id"))
    return found


def write_docx(items: list[dict[str, Any]], target: Path) -> None:
    """The Word file the reviewer fills in."""
    import docx
    from docx.enum.text import WD_BREAK
    from docx.shared import Inches, Pt, RGBColor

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

    heading("Review of model answers", 0)
    for paragraph in INTRODUCTION:
        text(paragraph.format(count=len(items)))
    heading("One question per answer", 1)
    text(QUESTION)
    for label, meaning in FIRST_PAGE:
        text(meaning, label, "List Bullet")
    for paragraph in READING:
        text(paragraph)
    for item in items:
        document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        heading(item["item"], 1)
        for style, label, body in item["lines"]:
            if style.startswith("Heading"):
                heading(body, int(style[-1]))
            else:
                text(body, label)
    document.save(str(target))


def write_tsv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def slot_rows(without: list[dict[str, Any]], open_slots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every slot without a valid answer: those on the register, then those never run; ``settled`` says which are final."""

    def name(row: dict[str, Any]) -> tuple[Any, ...]:
        return (row["model"], row["arm"], row["case"], row["replicate"])

    still_open = {name(row) for row in open_slots}
    on_register = {name(row) for row in without}
    rows = [{**row, "settled": "no" if name(row) in still_open else "yes"} for row in without]
    rows += [{"model": row["model"], "arm": row["arm"], "case": row["case"], "replicate": row["replicate"],
              "last_status": "NOT_RUN", "lines_of_the_slot": 0, "settled": "no"}
             for row in open_slots if name(row) not in on_register]
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--survey", type=Path, required=True)
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--incomplete", action="store_true",
                    help="build although slots the round can run have no settling line: the round ended so")
    args = ap.parse_args(argv)
    target, key_dir = args.survey.resolve(), args.key.resolve()
    receipt_path = target.with_suffix(".receipt.json")
    unchecked = target.with_name(f".unchecked-{target.name}")
    if target.is_relative_to(REPO) or key_dir.is_relative_to(REPO):
        ap.error("--survey and --key must be outside the repository")
    if key_dir == target.parent or key_dir.is_relative_to(target.parent) or target.is_relative_to(key_dir):
        ap.error("--key must not be in the survey's folder, nor the survey in the key's")
    if target.exists() or receipt_path.exists() or unchecked.exists() or key_dir.exists():
        ap.error("--survey, its receipt or --key already exists")
    faults = run_pilot.load_set()[0]
    route = gateway_runtime.tracked_route()
    seed = str(route["execution"]["plan_seed"])
    items, key, without = survey(args.results, faults, seed=seed)
    open_slots = not_settled(args.results, faults, route)
    if not items:
        ap.error("the results folder has no valid answer")
    if open_slots and not args.incomplete:
        states = dict(collections.Counter(row["state"] for row in open_slots))
        print(json.dumps({"written": False, "slots_not_settled": states,
                          "to_build_anyway": "--incomplete, when the round ended so"}, indent=1))
        return 1
    found = leaks(items, key, faults)
    if found:  # after the mask this can only be text of the tracked set or of the survey itself
        print(json.dumps({"written": False, "items_that_show_what_the_reviewer_must_not_see": found}, indent=1))
        return 1
    try:
        import docx  # noqa: F401
    except ImportError:
        ap.error("python-docx is needed: uv run --with python-docx python scripts/fault_round2/build_review_survey.py ...")
    done = False
    try:  # the survey gets its name last, and a step that fails leaves no file behind (#2023)
        target.parent.mkdir(parents=True, exist_ok=True)
        write_docx(items, unchecked)
        key_dir.mkdir(parents=True)
        write_tsv(key_dir / "key.tsv", key, list(key[0]))
        write_tsv(key_dir / "slots_without_a_valid_answer.tsv", slot_rows(without, open_slots), SLOT_COLUMNS)
        receipt = {
            "survey_sha256": hashlib.sha256(unchecked.read_bytes()).hexdigest(),
            "register_sha256": hashlib.sha256((args.results / "register.jsonl").read_bytes()).hexdigest(),
            "set_manifest_sha256": gateway_runtime.sha256(run_pilot.DATA / "set_manifest.json"),
            "items": len(items),
            "slots_without_a_valid_answer": len(without),
            "slots_not_settled": len(open_slots),
            "built_incomplete": bool(open_slots),
            "removed_terms": sum(row["removed_terms"] for row in key),
            "question": QUESTION,
            "order_seed": f"{seed}:review-survey",
            "item_sha256": {
                item["item"]: hashlib.sha256(json.dumps(item["lines"], ensure_ascii=False).encode("utf-8")).hexdigest()
                for item in items},
        }
        unchecked.rename(target)
        receipt_path.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        done = True
    finally:
        if not done:
            for path in (unchecked, target, receipt_path):
                path.unlink(missing_ok=True)
            shutil.rmtree(key_dir, ignore_errors=True)  # it did not exist before this run
    print(json.dumps({name: value for name, value in receipt.items() if name != "item_sha256"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

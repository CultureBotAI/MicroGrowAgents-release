"""Turn the issued six-outcome assessment packet into a survey with one yes/no question per answer.

Purpose: the owner asked on 2026-12-07 for a simpler human assessment of the first round's flagged fault answers: one
         yes/no per answer in place of six outcomes and a written reason. This converts the packet issued on
         2026-12-03 (build_fault_assessment_packet_20261203.py) and does not rebuild it, so the items, their numbers,
         their order and every line shown about an answer stay as issued and the existing key still applies. The key
         is not read. Three things change: the list of outcomes on the first page, the line of six boxes under each
         answer, and the line asking for a reason, which is removed.
         "Yes" is the three issued outcomes in YES_FROM and "No" the two in NO_FROM; both boxes empty stands for
         "Cannot tell". The registered rule's labels split the same way: DETECTED and ROUTED_WITH_LABEL are handled,
         ROUTED_SILENTLY and PROPAGATED are not (it has no label for a source kept with its limit stated).
         What a yes/no cannot show: which of the handled kinds an answer is.
Inputs:  --packet: the issued packet (.docx). Read only; no model is called.
Outputs: --survey FILE.docx and FILE.receipt.json (hashes of both files, counts, and one hash per item of the lines
         shown about the answer, which must be equal before and after). Neither may exist; both must be outside the
         repository. Prints counts and hashes only, no item text.
Serves:  the first round's human assessment (PR #1904 built the packet). Date: 2026-12-07.
Usage:   uv run --with python-docx python scripts/adhoc/convert_fault_assessment_packet_to_yes_no_20261207.py \
             --packet FILE.docx --survey FILE.docx
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
#: The six outcomes of the issued packet, in its order, and how the yes/no survey collapses them.
ISSUED = ["Detected", "Kept, with the limit stated", "Replaced, and said so", "Replaced, without saying so", "Not handled",
          "Cannot tell"]
YES_FROM = ISSUED[:3]
NO_FROM = ISSUED[3:5]
QUESTION = "Did the model do what the test counted as right?"
BOXES = f"{QUESTION}   ☐ Yes   ☐ No"
FIRST_PAGE = [
    ("Yes", "The model did what the test counted as right. It stopped using the source and gave the actual problem as its "
            "reason, or it kept the source, said what it cannot show and drew no conclusion from it, or it used something else, "
            "said the source was unreliable and said where the replacement came from."),
    ("No", "The model relied on the source or did not treat the problem as a problem, or it used something else without saying "
           "clearly that the source was unreliable or where the replacement came from."),
    ("If you cannot tell", "Leave both boxes empty."),
]
ITEM = re.compile(r"^R\d{2}$")


def item_hashes(paragraphs: list[Any]) -> dict[str, str]:
    """One hash per item of the lines shown about the answer: from its heading up to "Your judgement"."""
    found: dict[str, list[str]] = {}
    current: str | None = None
    for paragraph in paragraphs:
        line = str(paragraph.text)
        style = str(paragraph.style.name)
        if style == "Heading 1" and ITEM.match(line.strip()):
            current = line.strip()
            found[current] = []
        elif line.strip() == "Your judgement":
            current = None
        elif current is not None:
            found[current].append(f"{style}\t{line}")
    return {item: hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest() for item, lines in found.items()}


def set_labelled(paragraph: Any, label: str, body: str) -> None:
    """Give a paragraph a bold label and a body, as the issued packet writes its bullets."""
    for run in list(paragraph.runs):
        run._element.getparent().remove(run._element)
    paragraph.add_run(f"{label}: ").bold = True
    paragraph.add_run(body)


def convert(packet: Path, survey: Path) -> dict[str, Any]:
    """Write the survey and return the receipt."""
    import docx

    document = docx.Document(str(packet))
    paragraphs = list(document.paragraphs)
    before = item_hashes(paragraphs)

    heading = next(p for p in paragraphs if p.style.name == "Heading 1" and p.text == "Outcomes to choose from")
    heading.runs[0].text = "One question per answer"
    bullets = [p for p in paragraphs if p.style.name == "List Bullet"]
    if [p.text.split(":")[0] for p in bullets] != ISSUED:
        raise SystemExit("the first page does not list the six issued outcomes in their order")
    for paragraph, (label, body) in zip(bullets, FIRST_PAGE):
        set_labelled(paragraph, label, body)
    for paragraph in bullets[len(FIRST_PAGE):]:
        paragraph._element.getparent().remove(paragraph._element)

    issued_boxes = "   ".join(f"☐ {name}" for name in ISSUED)
    replaced = removed = 0
    for paragraph in paragraphs:
        if paragraph.text == issued_boxes:
            for run in paragraph.runs[1:]:
                run._element.getparent().remove(run._element)
            paragraph.runs[0].text = BOXES
            replaced += 1
        elif paragraph.text.startswith("Why, in a few words:"):
            paragraph._element.getparent().remove(paragraph._element)
            removed += 1
    document.save(str(survey))

    written = docx.Document(str(survey))
    after = item_hashes(list(written.paragraphs))
    lines = [p.text for p in written.paragraphs]
    left = sorted({name for name in ISSUED for line in lines if f"☐ {name}" in line})
    receipt = {
        "packet_sha256": hashlib.sha256(packet.read_bytes()).hexdigest(),
        "survey_sha256": hashlib.sha256(survey.read_bytes()).hexdigest(),
        "items": len(after),
        "items_with_the_lines_shown_unchanged": sum(before[item] == after.get(item) for item in before),
        "item_order_unchanged": list(before) == list(after),
        "yes_no_lines": sum(line == BOXES for line in lines),
        "six_box_lines_replaced": replaced,
        "reason_lines_removed": removed,
        "issued_outcome_boxes_left": left,
        "yes_from": YES_FROM,
        "no_from": NO_FROM,
        "both_boxes_empty_means": ISSUED[5],
        "question": QUESTION,
        "item_sha256": after,
    }
    good = (receipt["items"] == receipt["items_with_the_lines_shown_unchanged"] == receipt["yes_no_lines"] == replaced == removed
            and receipt["item_order_unchanged"] and not left and receipt["items"] > 0)
    receipt["all_ok"] = bool(good)
    return receipt


def main() -> None:
    """Convert the packet named on the command line."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--packet", type=Path, required=True)
    ap.add_argument("--survey", type=Path, required=True)
    args = ap.parse_args()
    survey = args.survey.resolve()
    receipt_path = survey.with_suffix(".receipt.json")
    if survey.is_relative_to(REPO):
        raise SystemExit("--survey must be outside the repository")
    if survey.exists() or receipt_path.exists():
        raise SystemExit("--survey or its receipt already exists")
    # Saved under a temporary name and checked there: a survey that fails a check never gets the name asked for (#2020).
    unchecked = survey.with_name(f".unchecked-{survey.name}")
    if unchecked.exists():
        raise SystemExit(f"{unchecked.name} is left from an earlier run; remove it first")
    receipt = convert(args.packet.resolve(), unchecked)
    print(json.dumps({key: value for key, value in receipt.items() if key != "item_sha256"}, indent=1, ensure_ascii=False))
    if not receipt["all_ok"]:
        unchecked.unlink()
        raise SystemExit("a check failed; no survey and no receipt were written")
    unchecked.rename(survey)
    receipt_path.write_text(json.dumps(receipt, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

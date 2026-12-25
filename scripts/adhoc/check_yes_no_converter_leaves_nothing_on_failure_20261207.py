"""Check that the yes/no converter writes a survey only when every check passes (#2020, PR #2018; 2026-12-07).

Input: the issued assessment packet (``--packet``) and an empty or absent work folder outside the repository
(``--work``). The converter is run twice as a subprocess: on the packet, and on a copy in which one line of six
boxes has been altered so that the converter cannot match it. Output: one JSON object on stdout, and exit 0 only
if the first run wrote a survey and a receipt with every check passed and the second run exited 1 and left
neither a survey, a receipt nor a temporary file. Nothing is written beside the packet.

Usage (python-docx is not a project dependency)::

    uv run --with python-docx python scripts/adhoc/check_yes_no_converter_leaves_nothing_on_failure_20261207.py \
        --packet FILE.docx --work DIR
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CONVERTER = HERE / "convert_fault_assessment_packet_to_yes_no_20261207.py"


def run(packet: Path, survey: Path) -> int:
    return subprocess.run(
        [sys.executable, str(CONVERTER), "--packet", str(packet), "--survey", str(survey)], capture_output=True, text=True
    ).returncode


def main() -> int:
    import docx

    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--packet", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    args = ap.parse_args()
    work = args.work.resolve()
    if work.is_relative_to(REPO) or (work.exists() and any(work.iterdir())):
        ap.error("--work must be an empty or absent folder outside the repository")
    work.mkdir(parents=True, exist_ok=True)

    good = work / "good.docx"
    good_exit = run(args.packet.resolve(), good)
    receipt_path = good.with_suffix(".receipt.json")
    receipt = json.loads(receipt_path.read_text()) if receipt_path.exists() else {}

    document = docx.Document(str(args.packet))
    line = next(p for p in document.paragraphs if p.text.startswith("☐ ") and len(p.text.split("☐")) == 7)
    line.runs[0].text = line.runs[0].text.replace("☐ ", "☐  ", 1)
    altered = work / "altered_packet.docx"
    document.save(str(altered))
    before = {path.name for path in work.iterdir()}
    bad_exit = run(altered, work / "bad.docx")
    left = sorted({path.name for path in work.iterdir()} - before)

    found = {
        "packet_as_issued": {"exit": good_exit, "survey_written": good.exists(), "receipt_all_ok": receipt.get("all_ok")},
        "packet_with_one_line_altered": {"exit": bad_exit, "files_left": left},
    }
    found["as_expected"] = (
        good_exit == 0 and good.exists() and receipt.get("all_ok") is True and bad_exit == 1 and left == []
    )
    print(json.dumps(found, indent=1))
    return 0 if found["as_expected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

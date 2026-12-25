#!/usr/bin/env python3
"""Record which session wrote the AM1 fact sheet, and whether the PQQ evidence run or a later session read it.

Purpose: Figure 4 draws the fact sheet and the AM1 genome annotation as resources of the PQQ evidence
         record. No tracked file said who wrote the sheet or whether the run of 2026-02-25 opened either
         resource. The transcripts do. This keeps the facts and not the transcripts: no message text is
         read into the record, only tool names, file names, times, counts and hashes.
Inputs:  --sessions, a folder of Claude Code transcripts (.jsonl, with subagents/ below each session),
         local and not tracked; --writer, the session that wrote the sheet; --run, the path below
         --sessions of the transcript of the run of 2026-02-25. Tracked: the sheet, the run's record
         and the frozen copy of the sheet.
Output:  provenance/reproduction/pqq_fact_sheet_origin_2026-12-08.json, written only to an absent path.
Serves:  the owner's question of 2026-12-08 on Figure 4 (#2044). Date: 2026-12-08.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterator
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Any

REPO = Path(__file__).resolve().parents[2]
SHEET = "notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md"
RUN_RECORD = "provenance/reproduction/pqq_evidence_agent_run_2026-02-25.json"
FROZEN = "provenance/prereg/evidence_v1/facts.md"
FROZEN_SOURCES = "provenance/prereg/evidence_sources_v1.json"
OUTPUT = REPO / "provenance/reproduction/pqq_fact_sheet_origin_2026-12-08.json"
#: The two statements of the sheet that Figure 4's dashed edges cite, as its generator checks them.
CITED = ("encodes the full pqq biosynthesis operon", "Both MxaF-MDH and XoxF-MDH require PQQ")
#: The other resource Figure 4 draws without an agent: the genome annotation and its accession.
ANNOTATION = ("bakta", "SAMN02604258")


def sha256(data: bytes) -> str:
    """Hex digest."""
    return hashlib.sha256(data).hexdigest()


def entries(path: Path) -> list[dict[str, Any]]:
    """The entries of a transcript; a line that is not JSON is skipped."""
    found = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            found.append(entry)
    return found


def blocks(entry: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """The content blocks of an entry's message."""
    content = (entry.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict):
            yield block


def text_of(content: Any) -> str:
    """The text of a message or a tool result."""
    if isinstance(content, str):
        return content
    return "\n".join(str(block.get("text", "")) for block in content or [] if isinstance(block, dict))


def seconds(stamp: str) -> float:
    """A transcript time as seconds."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def kind_of(tool: str, given: dict[str, Any]) -> str:
    """What a call that returned the sheet's name was: the tool, or for the shell the program that listed it."""
    command = str(given.get("command", ""))
    if tool != "Bash":
        return tool
    return next((name for name in ("git status", "find", "ls", "grep", "cat")
                 if re.search(rf"(?<![\w-]){name}(?![\w-])", command)), "other shell command")


def long_lines(sheet_text: str) -> list[str]:
    """The lines of the sheet long enough to be told from other text: 40 characters or more."""
    return [line.strip() for line in sheet_text.splitlines() if len(line.strip()) >= 40]


def holds(raw: str, line: str) -> bool:
    """Whether a transcript's text holds a line, as written or as JSON writes it."""
    return any(form in raw for form in (line, json.dumps(line, ensure_ascii=False)[1:-1], json.dumps(line)[1:-1]))


def scan(path: Path, sheet_text: str) -> dict[str, Any]:
    """One transcript: its span, the calls and results that name the sheet, and how much of the sheet it holds.

    The name and the lines are looked for in the whole text of the file, so an entry of any kind counts.
    """
    name, raw = Path(SHEET).name, path.read_text(encoding="utf-8", errors="replace")
    calls: dict[str, tuple[str, dict[str, Any]]] = {}
    naming_calls: list[dict[str, Any]] = []
    naming_results: Counter[str] = Counter()
    times, last_user = [], ""
    for entry in entries(path):
        stamp = str(entry.get("timestamp") or "")
        if stamp:
            times.append(stamp)
        content = (entry.get("message") or {}).get("content")
        typed = isinstance(content, str) or any(block.get("type") == "text" for block in blocks(entry))
        if entry.get("type") == "user" and typed and not entry.get("isMeta"):
            last_user = stamp
        for block in blocks(entry):
            if block.get("type") == "tool_use":
                calls[block["id"]] = (block["name"], block["input"])
                if name in json.dumps(block["input"]):
                    written = block["input"].get("content")
                    naming_calls.append({
                        "time": stamp, "tool": block["name"],
                        "content_sha256": sha256(written.encode()) if isinstance(written, str) else None,
                        "seconds_after_the_last_user_message": round(seconds(stamp) - seconds(last_user)) if last_user else None,
                    })
            elif block.get("type") == "tool_result":
                if name in text_of(block.get("content")):
                    naming_results[kind_of(*calls.get(str(block.get("tool_use_id")), ("unknown", {})))] += 1
    return {"first": min(times, default=""), "last": max(times, default=""), "calls": naming_calls,
            "results": dict(sorted(naming_results.items())), "names_the_sheet": name in raw,
            "lines_of_the_sheet_held": sum(holds(raw, line) for line in long_lines(sheet_text))}


def run_facts(path: Path) -> dict[str, Any]:
    """The run of 2026-02-25: its calls, the files it read, and whether it names either resource."""
    raw = path.read_bytes()
    recorded = json.loads((REPO / RUN_RECORD).read_text(encoding="utf-8"))["transcript"]["sha256"]
    if sha256(raw) != recorded:
        raise SystemExit(f"--run is not the transcript {RUN_RECORD} was built from")
    text, found = raw.decode("utf-8", errors="replace"), entries(path)
    used = [(block["name"], block["input"]) for entry in found for block in blocks(entry) if block.get("type") == "tool_use"]
    prompt = text_of(found[0]["message"]["content"])
    return {
        "transcript": {"tracked": False, "sha256": sha256(raw), "entries": len(found)},
        "tool_calls": dict(sorted(Counter(tool for tool, _ in used).items())),
        "files_read": sorted(str(given["file_path"]).rsplit("MicroGrowAgents/", 1)[-1] for tool, given in used if tool == "Read"),
        "names_the_sheet": Path(SHEET).name in text,
        "names_the_notes_folder": "notes/" in text,
        "names_the_genome_annotation": any(word in text.lower() for word in (w.lower() for w in ANNOTATION)),
        "prompt_holds_a_cited_statement": any(statement in prompt for statement in CITED),
    }


def frozen_copy(sheet_text: str) -> dict[str, Any]:
    """The copy of the sheet in the frozen evidence bundle, and that it is the sheet less the recorded lines."""
    removed = json.loads((REPO / FROZEN_SOURCES).read_text(encoding="utf-8"))["facts_excluded_line_numbers"]
    kept = "".join(line for number, line in enumerate(sheet_text.splitlines(keepends=True), 1) if number not in removed)
    frozen = (REPO / FROZEN).read_bytes()
    return {"path": FROZEN, "sha256": sha256(frozen), "lines_removed": removed,
            "equals_the_sheet_less_those_lines": frozen == kept.encode("utf-8")}


def build(sessions: Path, writer: str, run: str) -> dict[str, Any]:
    """The record."""
    sheet = (REPO / SHEET).read_bytes()
    sheet_text = sheet.decode("utf-8")
    scans = {path: scan(path, sheet_text) for path in sorted(sessions.rglob("*.jsonl"))}
    writer_path = sessions / f"{writer}.jsonl"
    own = scans[writer_path]
    if len(own["calls"]) != 1 or own["calls"][0]["tool"] != "Write":
        raise SystemExit(f"{writer} does not hold exactly one call that names the sheet, a Write")
    others = {path: found for path, found in scans.items() if writer not in path.parts and path != writer_path}
    results: Counter[str] = Counter()
    for found in others.values():
        results.update(found["results"])
    sourced = {statement: any(statement in line and "_Source:" in sheet_text.split(line, 1)[1].split("\n\n", 1)[0]
                              for line in sheet_text.splitlines() if statement in line) for statement in CITED}
    return {
        "schema_version": 1,
        "record_date": "2026-12-08",
        "generator": f"scripts/adhoc/{Path(__file__).name}",
        "sheet": {"path": SHEET, "sha256": sha256(sheet), "lines": len(sheet_text.splitlines()),
                  "lines_of_40_characters_or_more": len(long_lines(sheet_text))},
        "written_by": {
            "session": writer,
            "model": next(entry["message"]["model"] for entry in entries(writer_path) if (entry.get("message") or {}).get("model")),
            "transcript": {"tracked": False, "sha256": sha256(writer_path.read_bytes())},
            **own["calls"][0],
            "content_equals_the_sheet_today": own["calls"][0]["content_sha256"] == sha256(sheet),
        },
        "statements_figure_4_cites": [{"statement": statement, "has_a_source_line_in_the_sheet": sourced[statement]} for statement in CITED],
        "run_of_2026-02-25": run_facts(sessions / run),
        "other_transcripts": {
            "files_scanned": len(others),
            "first_entry": min(found["first"] for found in others.values() if found["first"]),
            "last_entry": max(found["last"] for found in others.values()),
            "files_naming_the_sheet": sum(found["names_the_sheet"] for found in others.values()),
            "files_naming_the_sheet_in_a_call_or_result": sum(bool(found["calls"] or found["results"]) for found in others.values()),
            "calls_naming_the_sheet": sum(len(found["calls"]) for found in others.values()),
            "results_naming_the_sheet_by_command": dict(sorted(results.items())),
            "files_holding_a_line_of_the_sheet": sum(found["lines_of_the_sheet_held"] > 0 for found in others.values()),
        },
        "frozen_copy": frozen_copy(sheet_text),
    }


def main() -> None:
    """Write the record."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--sessions", type=Path, required=True)
    parser.add_argument("--writer", required=True, help="identifier of the session that wrote the sheet")
    parser.add_argument("--run", required=True, help="path below --sessions of the transcript of the run of 2026-02-25")
    parser.add_argument("--print", action="store_true", help="print the record and write nothing")
    args = parser.parse_args()
    record = json.dumps(build(args.sessions, args.writer, args.run), indent=2, ensure_ascii=False) + "\n"
    if args.print:
        print(record, end="")
        return
    with OUTPUT.open("x", encoding="utf-8") as handle:
        handle.write(record)
    print(f"wrote {OUTPUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()

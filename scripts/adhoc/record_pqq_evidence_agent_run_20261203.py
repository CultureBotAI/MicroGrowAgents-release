#!/usr/bin/env python3
"""Record which tools the agent that wrote the PQQ evidence record ran, and what they returned.

Purpose: Figure 4 may call something an agent only if a record shows that it ran. The evidence record
         of 2026-02-25 names no tool. The transcript of the session that wrote it does. This keeps the
         facts that matter and not the transcript: each search, when it ran, how many lines it returned
         and which identifiers of the evidence record were among them.
Inputs:  --transcript, the agent's transcript (.jsonl), local and not tracked; and the tracked copies in
         provenance/reproduction/pqq_evidence_record/.
Output:  provenance/reproduction/pqq_evidence_agent_run_2026-02-25.json, written only to an absent path.
Serves:  the Figure 4 redraw (#1652). Date: 2026-12-03.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
from typing import Any

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "provenance/reproduction/pqq_evidence_record"
COPIES = ("evidence_sources_pqq.tsv", "pqq_evidence_details.json")
OUTPUT = REPO / "provenance/reproduction/pqq_evidence_agent_run_2026-02-25.json"
GRAPH = "kg_microbe_core/"
#: Agents of this repository that the prompt asked for; the output says which of them ran.
REQUESTED = ("SQLAgent", "AnalogyReasoningAgent", "GapMindAgent")
IDENTIFIER = re.compile(r"CHEBI:\d+|GO:\d{7}|UPA:UPA\d+|NCBITaxon:\d+|EC:[\d.]+\d")


def sha256(data: bytes) -> str:
    """Hex digest."""
    return hashlib.sha256(data).hexdigest()


def text_of(content: Any) -> str:
    """The text of a message or a tool result."""
    if isinstance(content, str):
        return content
    return "\n".join(str(block.get("text", "")) for block in content or [] if isinstance(block, dict))


def evidence_identifiers() -> list[str]:
    """Every graph identifier, PubMed and PDB entry and paper address that the evidence record names."""
    details = (EVIDENCE / COPIES[1]).read_text(encoding="utf-8")
    named = set(IDENTIFIER.findall(details))
    for key in ("pmid", "pdb_id", "url"):
        named.update(re.findall(rf'"{key}": "([^"]+)"', details))
    return sorted(named)


def build(transcript: Path) -> dict[str, Any]:
    """The record."""
    raw = transcript.read_bytes()
    entries = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    messages = [(entry["timestamp"][:19] + "Z", entry["message"]) for entry in entries if entry.get("message")]
    prompt = text_of(messages[0][1]["content"])
    calls: dict[str, dict[str, Any]] = {}
    results: dict[str, str] = {}
    for time, message in messages:
        for block in message["content"] if isinstance(message["content"], list) else []:
            if block.get("type") == "tool_use":
                calls[block["id"]] = {"time": time, "tool": block["name"], "input": block["input"]}
            elif block.get("type") == "tool_result":
                results[block["tool_use_id"]] = text_of(block["content"])
    identifiers, searches, written = evidence_identifiers(), [], {}
    for key, call in calls.items():
        given = call["input"]
        command = str(given.get("command", ""))
        if call["tool"] == "Write" and Path(given["file_path"]).name in COPIES:
            written[Path(given["file_path"]).name] = sha256(given["content"].encode())
        elif call["tool"] == "WebSearch" or ("grep" in command and GRAPH in command):
            found = results[key]
            searches.append({
                "time": call["time"],
                "kind": "literature search" if call["tool"] == "WebSearch" else "graph search",
                "search": given.get("query") or re.sub(r'"[^"]*/' + GRAPH, '"', command),
                "lines_returned": len(found.strip().split("\n")) - command.startswith("head -1 "),  # less the header
                "evidence_identifiers_returned": [name for name in identifiers if re.search(rf"(?<!\w){re.escape(name)}(?![\w.]*\d)", found)],
            })
    ran = json.dumps([call["input"] for call in calls.values() if call["tool"] not in ("Write", "Edit")])
    columns = next(line for line in prompt.splitlines() if line.startswith("Ingredient\t")).split("\t")
    template = next(line for line in prompt.splitlines() if line.startswith("PQQ\t")).split("\t")
    return {
        "schema_version": 1,
        "record_date": "2026-12-03",
        "generator": f"scripts/adhoc/{Path(__file__).name}",
        "agent": "a Claude Code subagent",
        "model": next(message["model"] for _, message in messages if message.get("model")),
        "started": messages[0][0],
        "finished": messages[-1][0],
        "transcript": {"tracked": False, "sha256": sha256(raw), "entries": len(entries)},
        "searches": searches,
        "database_query_returned_rows": any(
            results[key].strip() for key, call in calls.items() if "sqlite3" in str(call["input"].get("command"))),
        "programs_run": programs([call["input"]["command"] for call in calls.values() if call["tool"] == "Bash"]),
        "agents_of_this_repository": {name: {"requested": name in prompt, "ran": name in ran} for name in REQUESTED},
        "scores_fixed_by_the_prompt": {
            column: int(value) for column, value in zip(columns, template) if value in ("0", "1")},
        "categories_the_prompt_expected_to_score_1": re.findall(r"^\d\. \*\*(\w+)\*\* - ", prompt, re.M),
        "prompt_expected_total": int(re.findall(r"Expected: (\d+) ones total", prompt)[0]),
        "evidence_files_written": {
            name: {"sha256": digest, "equals_tracked_copy": digest == sha256((EVIDENCE / name).read_bytes())}
            for name, digest in sorted(written.items())},
    }


def programs(commands: list[str]) -> list[str]:
    """The programs a list of shell commands starts; for ``python -m``, with the module."""
    found = set()
    for command in commands:
        lexer = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
        lexer.whitespace = " \t\r"
        start: list[str] = []
        for token in [*lexer, ";"]:
            if not set(token) <= set("|&;\n"):
                if start or not re.match(r"\w+=", token):
                    start.append(token)
            elif start:
                found.add(" ".join(start[:3] if start[1:2] == ["-m"] else start[:1]))
                start = []
    return sorted(found)


def main() -> None:
    """Write the record."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--transcript", type=Path, required=True)
    record = build(parser.parse_args().transcript)
    with OUTPUT.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {OUTPUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()

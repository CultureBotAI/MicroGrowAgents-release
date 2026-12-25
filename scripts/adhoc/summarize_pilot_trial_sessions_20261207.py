"""Say why a pilot trial ended as it did, from its session folders, without printing prompt, answer or evidence text.

Purpose: a trial of scripts/fault_round2/run_pilot.py that is not VALID has to be read before the batch goes on
         (#1994: an L3 trial that ended INVALID_TRACE; a trial the model refused). This prints, for the
         coordinator's folder and each specialist's, what the records and transcripts hold as labels and counts:
         status, error, trace errors, feedback labels, replies by stop reason, the output-token counts of replies
         stopped by max_tokens, the CLI's output-limit messages, evidence-server calls by tool and how many failed,
         the labels of failed tool results, the field names of each StructuredOutput call, and the CLI's result.
         With --compare it also says which launch files differ from another trial's same-named sessions once ids
         and paths are removed. Calls no model.
Inputs:  TRIAL, a session folder under a results folder (outside the repository); --compare OTHER_TRIAL.
Outputs: one JSON object per session on stdout. Of tool results only two kinds of text are printed, both the
         harness's own: the evidence server's refusal reason and the CLI validator's message (field names).
Serves:  issues #1963 and #1994. Date: 2026-12-07.
Usage:   uv run python scripts/adhoc/summarize_pilot_trial_sessions_20261207.py TRIAL [--compare OTHER_TRIAL]
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

RECORD_KEYS = ("status", "error", "trace_errors", "trace_violations", "structured_output_feedback", "child_statuses",
               "registered_status", "registered_trace_errors", "output_cuts_accepted", "output_cut_not_accepted",
               "route_errors", "exit_code", "trace_audited", "shared_evidence_calls")
LAUNCH_FILES = ("schema.json", "system.txt", "settings.json", "command.json", "mcp.json", "runtime.json", "input.txt")
VALIDATOR = "Output does not match required schema"
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def lines(path: Path) -> list[dict[str, Any]]:
    """The JSON objects of a JSON-lines file; none when the file is missing."""
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def failure_label(content: Any) -> str:
    """A failed tool result as a label: the server's reason, the validator's message, or just its kind."""
    text = content if isinstance(content, str) else json.dumps(content)
    if VALIDATOR in text:
        return re.sub(r"\s+", " ", text[text.index(VALIDATOR):])[:240]
    found = re.search(r'\\?"reason\\?": \\?"([^"\\]{1,80})', text)
    return f"server: {found.group(1)}" if found else "other failed tool result (text not printed)"


def session(work: Path) -> dict[str, Any]:
    """Labels and counts of one session folder."""
    record = json.loads((work / "record.json").read_text()) if (work / "record.json").exists() else {}
    replies: dict[Any, tuple[Any, Any]] = {}
    outputs, failures, messages = [], Counter[str](), 0
    for entry in lines(work / "native.jsonl"):
        message = entry.get("message")
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if entry.get("type") == "assistant":
            replies.setdefault(message.get("id"), (message.get("stop_reason"), (message.get("usage") or {}).get("output_tokens")))
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use" and "StructuredOutput" in str(block.get("name")):
                    given = block.get("input")
                    outputs.append(sorted(given) if isinstance(given, dict) else type(given).__name__)
        elif entry.get("type") == "user":
            if entry.get("isMeta") is True and isinstance(content, str) and content.startswith("Output token limit hit."):
                messages += 1
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
                    failures[failure_label(block.get("content"))] += 1
    served = lines(work / "server_tool_calls.jsonl")
    results = [entry for entry in lines(work / "stream.jsonl") if entry.get("type") == "result"]
    return {
        "session": work.name if work.parent.name == "children" else "coordinator",
        **{key: record[key] for key in RECORD_KEYS if key in record},
        "refusal_evidence": len(record.get("refusal_evidence") or []),
        "replies_by_stop_reason": dict(Counter(str(stop) for stop, _ in replies.values())),
        "output_tokens_of_replies_stopped_by_max_tokens": [count for stop, count in replies.values() if stop == "max_tokens"],
        "output_limit_messages": messages,
        "server_calls_by_tool": dict(Counter(str(call.get("tool")) for call in served)),
        "server_calls_failed": sum(bool(call.get("failed")) for call in served),
        "failed_tool_results": dict(failures),
        "structured_output_calls_field_names": outputs,
        "cli_result": [{key: entry.get(key) for key in ("subtype", "is_error", "num_turns", "stop_reason")} for entry in results],
    }


def launch_text(path: Path) -> str:
    """A launch file with what differs between any two runs removed: ids, folders and the deadline."""
    text = UUID.sub("<id>", path.read_text())
    text = re.sub(r"/[^\s\"']*", "<path>", text)
    return re.sub(r'"deadline": [^,}]*', '"deadline": 0', text)


def differing(old: Any, new: Any, at: str = "") -> list[str]:
    """Where two parsed JSON values differ."""
    if isinstance(old, dict) and isinstance(new, dict):
        return [found for key in sorted(set(old) | set(new)) for found in (
            differing(old[key], new[key], f"{at}/{key}") if key in old and key in new else [f"{at}/{key} (one side only)"])]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [found for index, pair in enumerate(zip(old, new, strict=True)) for found in differing(*pair, f"{at}[{index}]")]
    return [] if old == new else [at or "/"]


def compare(work: Path, other: Path) -> dict[str, Any]:
    """Which launch files of a session differ from another trial's, ids and paths aside."""
    out: dict[str, Any] = {}
    for name in LAUNCH_FILES:
        mine, theirs = work / name, other / name
        if not mine.exists() or not theirs.exists():
            out[name] = "missing on one side"
        elif name.endswith(".json"):
            out[name] = differing(json.loads(launch_text(theirs)), json.loads(launch_text(mine))) or "same"
        else:
            out[name] = "same" if mine.read_bytes() == theirs.read_bytes() else "differs"
    return out


def main() -> int:
    """Print one line per session of the trial."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("trial", type=Path)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    trial = args.trial.resolve()
    folders = [trial, *sorted(path for path in (trial / "children").glob("*") if path.is_dir())]
    for work in folders:
        line = session(work)
        if args.compare is not None:
            other = args.compare.resolve() / work.relative_to(trial)
            line["launch_files_against_the_other_trial"] = compare(work, other) if other.is_dir() else "no such session there"
        print(json.dumps(line, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

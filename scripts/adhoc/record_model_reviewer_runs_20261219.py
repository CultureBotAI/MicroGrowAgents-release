#!/usr/bin/env python3
"""Write the tracked record of the model reviewers' runs on the yes/no surveys, from the run records.

Purpose: the model reviewers' replies, filled copies and transcripts stay outside the repository, as the returned
         copies do. This record says, for each survey and model, what was asked, what the tool reported, every
         attempt and what was wrong with it, and for a usable run the hashes of the reply, the filled copy and the
         reader's table, with the reader's counts. It holds no reply, no reason, no path and no command line.
Inputs:  --survey NAME=DIR, once per survey: a folder written by review_yes_no_surveys_with_models_20261219.py.
         --models A,B,...: the models that were to be asked; a model with no run record is refused, and so is a
         run record or a started request in a survey's folder of a model not named here, or a third attempt.
         --canary NAME=DIR (optional, repeatable): folders of the one-word test requests.
         --scoring NAME=scoring_receipt.json (optional, repeatable): the scoring script's receipt for the survey of
         that name. It holds hashes and file names only. Refused if the name is no survey's, if the receipt is of
         another round, or if a model's table is not the one that scoring read.
         Refused as well: a request that was started and left no run record; a run record, one-word record or
         scoring receipt that holds a line of a prompt or a line or quoted string of a reply (20 characters or
         more), compared string by string; and a prompt, reply or survey hash that is not the hash of the file.
         For each attempt the record adds what the tool's own output says of the route of the request.
Outputs: one JSON record, printed, or written to --out (never over an existing file).
Serves:  #2019. Date: 2026-12-19.
Usage:   uv run python scripts/adhoc/record_model_reviewer_runs_20261219.py --survey one=DIR --survey two=DIR \
             --models claude-opus-5-5,claude-fable-5-2,gpt-6.3-astra,gemini-4-neon-xhigh --out provenance/fault_review/model_reviewer_runs.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
import re
import sys
from typing import Any

WHAT = ("The runs of the model reviewers on the two yes/no fault-review surveys, an exploratory addition recorded on #2019 "
        "on 2026-12-19 before any model saw a survey. Written by scripts/adhoc/record_model_reviewer_runs_20261219.py from "
        "the run records of scripts/adhoc/review_yes_no_surveys_with_models_20261219.py and the receipts of the frozen "
        "reader. The replies, reasons and filled copies are not in the repository. A reasoning setting is what was asked "
        "on the command line; `reported_effort` is null where the tool does not report it.")
KEPT = ("tool", "asked_model", "asked_effort", "attempt", "started", "finished", "exit_code", "route_variables_set",
        "reported_model", "reported_effort",
        "answering_models", "models_in_usage", "tools_offered", "mcp_servers", "tools_used", "kinds_of_step", "turns",
        "prompt_echoed_as_sent", "problems", "prompt_sha256", "reply_sha256", "survey_sha256", "items", "runner_sha256")
SWITCH = ("trigger", "original_model", "fallback_model", "api_refusal_category")
#: A passage this long, found whole in a run record, is taken for text of the survey or of a reply.
LONG = 20
QUOTED = re.compile(r'"((?:[^"\\]|\\.){20,})"')


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def events_of(path: Path) -> list[dict[str, Any]]:
    """The JSON objects of a saved event stream, one per line; an absent file gives none."""
    found = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("{"):
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(event, dict):
                    found.append(event)
    return found


def stream_notes(path: Path) -> dict[str, Any]:
    """What a Claude Code event stream says about a safeguard stop, a switch of model and the route; nothing of the reply."""
    notes: dict[str, Any] = {}
    route: dict[str, Any] = {}
    for event in events_of(path):
        if event.get("type") == "system" and event.get("subtype") == "model_refusal_fallback":
            notes["switched_after_a_safeguard_stop"] = {key: event.get(key) for key in SWITCH}
        if event.get("type") == "system" and event.get("subtype") == "init" and "served_by_anthropic" in event:
            route |= {"served_by_anthropic": event["served_by_anthropic"], "api_key_source": event.get("apiKeySource")}
        if event.get("type") == "result":
            if "safety_stops" in event:
                notes["safety_stops"] = event["safety_stops"]
            usage = event.get("modelUsage")
            if isinstance(usage, dict) and usage:
                route["providers_in_usage"] = sorted({str(entry.get("provider")) for entry in usage.values() if isinstance(entry, dict)})
    if route:
        notes["route_reported_by_the_tool"] = route
    return notes


def codex_notes(path: Path) -> dict[str, Any]:
    """The provider Codex names in the opening of its transcript."""
    if not path.is_file():
        return {}
    parts = re.split(r"(?m)^-{8}\n", path.read_text(encoding="utf-8", errors="replace"), maxsplit=2)
    found = re.search(r"(?m)^provider:\s*(\S+)", parts[1]) if len(parts) == 3 else None
    return {"route_reported_by_the_tool": {"provider": found.group(1)}} if found else {}


def passages(folder: Path) -> dict[str, set[str]]:
    """Text that must not reach the record: the lines of the prompt, and the lines and quoted strings of every reply."""
    prompt = {line.strip() for line in (folder / "prompt.txt").read_text(encoding="utf-8").splitlines()}
    reply: set[str] = set()
    for path in folder.glob("reply_*_attempt*.txt"):
        text = path.read_text(encoding="utf-8", errors="replace")
        reply |= {line.strip() for line in text.splitlines()} | set(QUOTED.findall(text))
    return {"the prompt": {part for part in prompt if len(part) >= LONG}, "a reply": {part for part in reply if len(part) >= LONG}}


def strings_of(value: Any) -> Iterator[str]:
    """Every string in a value, keys included, as it is: not as JSON writes it, where quotes and backslashes are escaped."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, inner in value.items():
            yield from strings_of(key)
            yield from strings_of(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from strings_of(inner)


def held(value: Any, private: dict[str, set[str]]) -> str | None:
    """Which kind of private text a value holds, if any."""
    strings = list(strings_of(value))
    for where, parts in private.items():
        if any(part in string for part in parts for string in strings):
            return where
    return None


def attempts_of(folder: Path, name: str) -> list[dict[str, Any]]:
    """The attempts of one model, each as the fields kept. Refused: a request that left no record, a record that holds
    text of the prompt or of a reply, and a hash that is not the hash of the file beside the record."""
    found = []
    private = passages(folder)
    for attempt in (1, 2):
        path = folder / f"run_{name}_attempt{attempt}.json"
        if not path.is_file():
            if (folder / f"raw_{name}_attempt{attempt}.started").exists():
                raise SystemExit(f"{folder.name}: {name}: attempt {attempt} was started and left no run record")
            break
        facts = json.loads(path.read_text(encoding="utf-8"))
        kept = {key: facts[key] for key in KEPT if key in facts}
        if facts.get("tool") == "claude":
            kept |= stream_notes(folder / f"raw_{name}_attempt{attempt}.stdout")
        elif facts.get("tool") == "codex":
            kept |= codex_notes(folder / f"raw_{name}_attempt{attempt}.stderr")
        if where := held(kept, private):
            raise SystemExit(f"{folder.name}: the run record of {name}, attempt {attempt}, holds text of {where}")
        reply = folder / f"reply_{name}_attempt{attempt}.txt"
        if facts.get("prompt_sha256") != sha256(folder / "prompt.txt"):
            raise SystemExit(f"{folder.name}: prompt_sha256 of {name}, attempt {attempt}, is not the hash of prompt.txt")
        if not reply.is_file() or facts.get("reply_sha256") != sha256(reply):
            raise SystemExit(f"{folder.name}: reply_sha256 of {name}, attempt {attempt}, is not the hash of the saved reply")
        found.append(kept)
    return found


def survey_record(folder: Path, models: list[str]) -> dict[str, Any]:
    """One survey's record: the prompt's hash and, per model, the attempts and the copy that came of them."""
    result: dict[str, Any] = {"prompt_sha256": sha256(folder / "prompt.txt"), "models": {}}
    for path in sorted([*folder.glob("run_*_attempt*.json"), *folder.glob("raw_*_attempt*.started")]):
        found = re.fullmatch(r"(?:run|raw)_(.+)_attempt(\d+)\.(?:json|started)", path.name)
        if not found:
            raise SystemExit(f"{folder.name}: {path.name} is not named as a run record or a started request is")
        if found.group(1) not in models:
            raise SystemExit(f"{folder.name}: {found.group(1)} has a run record or a started request and is not among the models named")
        if int(found.group(2)) > 2:
            raise SystemExit(f"{folder.name}: {found.group(1)}: attempt {found.group(2)} is beyond the one repeat")
    for name in models:
        attempts = attempts_of(folder, name)
        if not attempts:
            raise SystemExit(f"{folder.name}: {name} was not asked")
        usable = [attempt["attempt"] for attempt in attempts if not attempt["problems"]]
        entry: dict[str, Any] = {"copy": f"attempt {usable[0]}" if usable else None, "attempts": attempts}
        if usable:
            copy, read = folder / f"review_{name}.docx", folder / f"{name}_transcribed"
            if not copy.is_file():
                raise SystemExit(f"{folder.name}: {name} has a usable run and no filled copy")
            receipt = json.loads((read / "transcription_receipt.json").read_text(encoding="utf-8"))
            if attempts[usable[0] - 1].get("survey_sha256") != receipt["blank_sha256"]:
                raise SystemExit(f"{folder.name}: survey_sha256 of {name}, attempt {usable[0]}, is not the blank the reader was given")
            if receipt["returned_sha256"] != sha256(copy) or receipt["marks_sha256"] != sha256(read / "marks.tsv"):
                raise SystemExit(f"{folder.name}: the filled copy or the table of {name} is not the file the reader read")
            entry |= {"filled_copy_sha256": receipt["returned_sha256"], "blank_sha256": receipt["blank_sha256"],
                      "marks_sha256": receipt["marks_sha256"], "reasons_sha256": sha256(folder / f"reasons_{name}.tsv"),
                      "reader_sha256": receipt["script_sha256"], "judgements": receipt["judgements"], "how_read": receipt["how_read"],
                      "item_order_matches_the_blank": receipt["item_order_matches_the_blank"],
                      "items_whose_shown_text_differs_from_the_blank": receipt["items_whose_shown_text_differs_from_the_blank"]}
        result["models"][name] = entry
    return result


def canary_record(folder: Path) -> dict[str, Any]:
    """The one-word test requests of one folder, by model."""
    found = {}
    for path in sorted(folder.glob("run_*_attempt1.json")):
        facts = json.loads(path.read_text(encoding="utf-8"))
        found[facts["name"]] = {key: facts[key] for key in KEPT if key in facts} | {"reply": facts.get("reply")}
    return found


def pairs(entries: list[str], what: str) -> dict[str, Path]:
    found = {}
    for entry in entries:
        name, _, folder = entry.partition("=")
        if not name or not folder or name in found:
            raise SystemExit(f"{what} {entry}: write it as NAME=DIR, one name per folder")
        found[name] = Path(folder)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--survey", action="append", required=True, metavar="NAME=DIR")
    parser.add_argument("--canary", action="append", default=[], metavar="NAME=DIR")
    parser.add_argument("--scoring", action="append", default=[], metavar="NAME=scoring_receipt.json")
    parser.add_argument("--models", required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.out is not None and args.out.exists():
        raise SystemExit(f"refusing to overwrite {args.out}")
    models = [name for name in args.models.split(",") if name]
    surveys = pairs(args.survey, "--survey")
    result: dict[str, Any] = {"what": WHAT, "models_asked": models,
                              "surveys": {name: survey_record(folder, models) for name, folder in surveys.items()}}
    private: dict[str, set[str]] = {}
    for folder in surveys.values():
        for where, parts in passages(folder).items():
            private.setdefault(where, set()).update(parts)
    if args.canary:
        result["one_word_tests"] = {name: canary_record(folder) for name, folder in pairs(args.canary, "--canary").items()}
        for name, entry in result["one_word_tests"].items():
            if kind := held(entry, private):
                raise SystemExit(f"one_word_tests.{name} holds text of {kind}")
    for name, path in pairs(args.scoring, "--scoring").items():
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if name not in result["surveys"]:
            raise SystemExit(f"--scoring {name}: no survey of that name")
        if receipt.get("round") != name:
            raise SystemExit(f"--scoring {name}: the receipt is of round {receipt.get('round')}")
        for model, entry in result["surveys"][name]["models"].items():
            if entry["copy"] is not None and receipt.get("marks_sha256", {}).get(model) != entry["marks_sha256"]:
                raise SystemExit(f"{name}: the table of {model} is not the table the scoring read")
        if kind := held(receipt, private):
            raise SystemExit(f"scorings.{name} holds text of {kind}")
        result.setdefault("scorings", {})[name] = receipt
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

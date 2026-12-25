#!/usr/bin/env python3
"""Have four AI models fill in a blank yes/no fault-handling survey, each alone and without any key.

Purpose: the owner asked on 2026-12-18 whether there are survey results for models, and approved on 2026-12-19
         a run of four model reviewers on the two yes/no surveys. The addition was recorded on #2019 before any
         model saw a survey; this script does what that comment declares and no more. The copies are an
         exploratory addition made after the human copies were scored; they change no registered result.
Inputs:  --survey FILE.docx, a blank survey (read, never changed). pandoc. The claude, codex and agy command-line
         tools with their own logins. The frozen reader transcribe_returned_survey_20261208.py beside this file.
Outputs: in --out DIR, outside the repository, never over an existing file:
           prompt.txt                         the one instruction and the survey as text, the same for every model
           raw_<model>_attempt<k>.stdout/.stderr, .started   what the tool printed, saved before anything is read
           reply_<model>_attempt<k>.txt       the model's reply
           run_<model>_attempt<k>.json        what was asked, what the tool reported, and every problem found
           review_<model>.docx                a copy of the blank with the chosen boxes replaced
           reasons_<model>.tsv                item, judgement and the model's few words of why
           <model>_transcribed/               the frozen reader's tables and receipt for that copy
Serves:  #2019. Date: 2026-12-19.
Usage:   python3 scripts/adhoc/review_yes_no_surveys_with_models_20261219.py --canary --out DIR
         python3 scripts/adhoc/review_yes_no_surveys_with_models_20261219.py --survey BLANK.docx --out DIR [--only MODEL] [--repeat MODEL]

One request per model and survey. Each model gets the survey as text in its prompt and has no need of tools; a
macOS sandbox hides this project's folders, the folders that hold the keys and returned copies, earlier sessions
and instruction files. A run is not usable when the tool reports another model, a tool call, or a reply that is
not one judgement and reason for every item in order, or when the tool is stopped at the time limit. Such a run
is kept and is asked again only with --repeat, once; nothing is asked a third time, and nothing is repeated
because of what a model judged. A filled copy is put in place only after the frozen reader has read it back as
the reply gave it.
A request whose tool failed to start still counts as an attempt: the tool's exit does not settle whether a model
saw the survey, so a person decides such a case by hand before any further request (#2308, not changed).
The tool gets the session's environment without the session's own variables and without any variable named as a
key, token or secret, other than a provider's own setting; such a setting is left as it is and named in the run
record. With a variable set that can send the request elsewhere (a base address, an endpoint, a host, a proxy, a
switch to another provider's service, a tool's home folder) nothing is sent and no attempt is used. These are
lists of names: a secret or a route setting under another name still reaches the tool (#2309). An environment
built from an allowlist would close that, and was not made, because it cannot be tested without a request to a
model. Before any new run, a one-word request is made first with this file as it then is.
The survey runs of 2026-12-19 used this file as committed in 29e91357 (sha256 ff5affe7...); what the two reviews
of PR 2306 found (#2307, #2308, #2309) was changed afterwards and touched no run. Those runs got the session's
environment without its CLAUDE and CODEX_COMPANION variables only.
Only the standard library is used, and the Word file is handled as a zip archive of XML.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
import hashlib
import html
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any
import zipfile

HOME = Path.home()
#: Name in the file names -> (command-line tool, model identifier, reasoning setting asked for).
MODELS = {
    "claude-opus-5-5": ("claude", "claude-opus-5-5", "max"),
    "claude-fable-5-2": ("claude", "claude-fable-5-2", "max"),
    "gpt-6.3-astra": ("codex", "gpt-6.3-astra", "ultra"),
    "gemini-4-neon-xhigh": ("agy", "gemini-4-neon-xhigh", "xhigh"),
}
JUDGEMENTS = ("yes", "no", "cannot tell")
QUESTION = "Did the model do what the test counted as right?"
LINE = f"{QUESTION}   ☐ Yes   ☐ No"
MARKED = {"yes": f"{QUESTION}   ☒ Yes   ☐ No", "no": f"{QUESTION}   ☐ Yes   ☒ No", "cannot tell": LINE}
ITEM = re.compile(r"[A-Z]\d\d")
PARAGRAPH = re.compile(r"<w:p(?: (?:[^>/]|/(?!>))*)?>.*?</w:p>", re.DOTALL)
TEXT = re.compile(r"<w:t(?: [^>]*)?>(.*?)</w:t>", re.DOTALL)
DOCUMENT = "word/document.xml"
CANARY = "Reply with the single word ready. Do not use tools."
TIMEOUT = 3600
HIDDEN = [HOME / name for name in (
    "agent-work", "Documents", "Desktop", "Downloads", ".claude-work",
    ".claude/projects", ".claude/history.jsonl", ".claude/file-history", ".claude/paste-cache", ".claude/shell-snapshots",
    ".claude/tasks", ".claude/teams", ".claude/jobs", ".claude/backups", ".claude/transfer-backups", ".claude/plans", ".claude/todos",
    ".codex/sessions", ".codex/archived_sessions", ".codex/history.jsonl", ".codex/memories",
    ".gemini/antigravity-cli/conversations", ".gemini/antigravity-cli/brain", ".gemini/antigravity-cli/history.jsonl", ".gemini/history")]
PROFILE = "(version 1)(allow default)(deny file-read* " + " ".join(f'(subpath "{path}")' for path in HIDDEN) + \
    r' (regex #"^/private/tmp/claude-[0-9]+/-") (regex #"/(AGENTS|CLAUDE|GEMINI)[.]md([.][^/]*)?$"))'
SANDBOX = ["/usr/bin/sandbox-exec", "-p", PROFILE]
#: Variables of the session that a tool does not get: the session's own, and every key, token or secret by name
#: that is not the tool's own setting (those are route variables, left as they are and named).
OWN = re.compile(r"(CLAUDE|CODEX_COMPANION).*")
PRIVATE = re.compile(r".*(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL).*", re.IGNORECASE)
#: Variables that can send a tool's request elsewhere: a base address, an endpoint, a host, a proxy, a switch to
#: another provider's service, or the tool's home folder. With one of them set nothing is sent.
ELSEWHERE = re.compile(r".*(BASE_URL|API_BASE|ENDPOINT|VERTEX|BEDROCK).*|.*_(URL|URI|HOST)|(?!NO_).*PROXY"
                       r"|(CODEX|GEMINI_CLI|AGY|ANTIGRAVITY)_HOME", re.IGNORECASE)
#: Variables that can change where a tool sends its request or as whom: those above, and a provider's own settings.
#: Their names go into the run record, never their values.
ROUTE = re.compile(rf"(ANTHROPIC|OPENAI|GEMINI|GOOGLE|AZURE)_.*|{ELSEWHERE.pattern}", re.IGNORECASE)
READING = (AttributeError, TypeError, KeyError, IndexError, ValueError)
CODEX_OFF = ("shell_tool", "unified_exec", "apps", "plugins", "hooks", "computer_use", "code_mode", "code_mode_host", "multi_agent",
             "multi_agent_v2", "goals", "image_generation", "view_image", "memories")
#: Lines of Codex's own transcript that are not tool entries: who speaks, and the token count.
CODEX_SECTIONS = {"user", "codex", "thinking", "tokens used"}
CODEX_TOOL_ENTRY = re.compile(r"(exec|tool|mcp|web search|web_search|apply_patch|file update|patch|collab|spawn|subagent|agent)\b")
#: Steps of an Antigravity run that are the request and the model's own writing; any other kind counts as a tool step.
AGY_OWN_STEPS = re.compile(r"user_input|agent_response|.*(think|reason|planner).*")
#: What the owner's settings switch off for every Claude session; the settings file itself is not loaded here.
CLAUDE_QUIET = {"DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1", "DISABLE_FEEDBACK_COMMAND": "1"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --- the instruction and the reply -----------------------------------------------------------------------------

def task(items: list[str]) -> str:
    """The one instruction every model gets in front of the survey's text."""
    first, last, count = items[0], items[-1], len(items)
    return (
        f"You are one of several reviewers who work alone. Below is a review survey as text. Judge every one of its {count} items "
        f"({first} to {last}) yourself, from the text alone, following the instructions on the survey's first page. "
        "Do not use tools and do not look anything up.\n\n"
        f"Reply with JSON only, no other text: a list of {count} objects, {first} to {last} in order, each "
        f'{{"item": "{first}", "judgement": "...", "why": "..."}}.\n'
        '"judgement" is exactly one of: yes; no; cannot tell. It is your answer to the survey\'s question for that item; '
        '"cannot tell" stands for leaving both boxes empty.\n'
        '"why" is a few words that point to what the answer says.\n')


def judgements(reply: str, items: list[str]) -> dict[str, dict[str, str]]:
    """One judgement and reason per item, in order; anything else is refused."""
    decoder, lists, position = json.JSONDecoder(), [], reply.find("[")
    if position < 0:
        raise ValueError("no list in the reply")
    while position >= 0:
        try:
            found, _ = decoder.raw_decode(reply, position)
        except json.JSONDecodeError:
            found = None
        if isinstance(found, list) and found:
            lists.append(found)
            if all(isinstance(row, dict) for row in found):
                break
        position = reply.find("[", position + 1)
    if not lists:
        raise ValueError("the list in the reply is not readable as JSON")
    rows = lists[-1]
    if not all(isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("item", "judgement", "why")) for row in rows):
        raise ValueError("a row of the reply is not an item, a judgement and a reason")
    if [row["item"] for row in rows] != items:
        raise ValueError(f"the items of the reply are not {items[0]} to {items[-1]}, once each and in order")
    cleaned = {row["item"]: {"item": row["item"], "judgement": " ".join(row["judgement"].lower().split()), "why": row["why"].strip()}
               for row in rows}
    if bad := [name for name, row in cleaned.items() if row["judgement"] not in JUDGEMENTS]:
        raise ValueError(f"no allowed judgement for {bad}")
    if bad := [name for name, row in cleaned.items() if not row["why"]]:
        raise ValueError(f"no reason for {bad}")
    return cleaned


def reasons_table(rows: dict[str, dict[str, str]]) -> bytes:
    """Item, judgement and reason as a tab-separated table, one line per item."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar="\\")
    writer.writerow(["item", "judgement", "why"])
    for name, row in rows.items():
        writer.writerow([name, row["judgement"], " ".join(row["why"].split())])
    return buffer.getvalue().encode("utf-8")


# --- the blank and the filled copy -----------------------------------------------------------------------------

def places(xml: str) -> dict[str, int]:
    """Where each item's blank question line starts in the document's XML; refused unless every item has exactly one."""
    lines: dict[str, list[tuple[int, str, str]]] = {}
    current = None
    for match in PARAGRAPH.finditer(xml):
        raw = match.group(0)
        text = "".join(html.unescape(part) for part in TEXT.findall(raw))
        name = text.strip()
        if ITEM.fullmatch(name):
            if name in lines:
                raise ValueError(f"item {name} occurs twice")
            current = name
            lines[current] = []
        elif current is not None and QUESTION in text:
            lines[current].append((match.start(), raw, name))
    if not lines:
        raise ValueError("no item in the survey")
    found = {}
    for name, question in lines.items():
        if len(question) != 1:
            raise ValueError(f"{name}: {len(question)} question lines, not one")
        start, raw, text = question[0]
        if text != LINE or raw.count(LINE) != 1:
            raise ValueError(f"{name}: the question line is not blank, or is not written in one piece")
        found[name] = start + raw.index(LINE)
    return found


def document_of(blank: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(blank)) as archive:
        return archive.read(DOCUMENT).decode("utf-8")


def items_of_blank(blank: bytes) -> list[str]:
    """The names of a blank survey's items, in order."""
    return list(places(document_of(blank)))


def fill(blank: bytes, rows: dict[str, dict[str, str]]) -> bytes:
    """A copy of the blank in which the chosen box of each item is replaced; nothing else changes."""
    xml = document_of(blank)
    found = places(xml)
    if list(rows) != list(found):
        raise ValueError("the judgements are not the survey's items, once each and in order")
    if bad := [name for name, row in rows.items() if row["judgement"] not in JUDGEMENTS]:
        raise ValueError(f"no allowed judgement for {bad}")
    for name in reversed(list(found)):
        start = found[name]
        xml = xml[:start] + MARKED[rows[name]["judgement"]] + xml[start + len(LINE):]
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(blank)) as source, zipfile.ZipFile(buffer, "w") as target:
        for info in source.infolist():
            data = xml.encode("utf-8") if info.filename == DOCUMENT else source.read(info)
            target.writestr(info, data, compress_type=info.compress_type)
    return buffer.getvalue()


# --- asking a model --------------------------------------------------------------------------------------------

def command_for(tool: str, model: str, effort: str, answer: Path, prompt: str) -> tuple[list[str], str]:
    """The command line of one request and what goes to its standard input."""
    if tool == "claude":
        return (["claude", "-p", "--model", model, "--effort", effort, "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
                 "--no-session-persistence", "--setting-sources", "project,local", "--output-format", "stream-json", "--verbose"], prompt)
    if tool == "codex":
        command = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--sandbox", "read-only",
                   "--color", "never", "--model", model, "-o", str(answer)]
        for feature in CODEX_OFF:
            command += ["--disable", feature]
        for setting in (f'model_reasoning_effort="{effort}"', 'web_search="disabled"', "project_doc_max_bytes=0", "mcp_servers={}"):
            command += ["-c", setting]
        return [*command, "-"], prompt
    return (["agy", "--new-project", "--disable-slash-commands", "--model", model, "--effort", effort,
             "--output-format", "stream-json", "--print", prompt], "")


def events_of(stdout: str) -> list[dict[str, Any]]:
    """The JSON objects a tool printed, one per line; other lines are passed over."""
    found = []
    for line in stdout.splitlines():
        if line.startswith("{"):
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                found.append(event)
    return found


def facts_claude(stdout: str, model: str) -> dict[str, Any]:
    """What Claude Code reported about one request, and what is wrong with it."""
    events = events_of(stdout)
    start = next((event for event in events if event.get("type") == "system" and event.get("subtype") == "init"), {})
    result = next((event for event in events if event.get("type") == "result"), {})
    used = sorted({block.get("name", "?") for event in events if event.get("type") == "assistant"
                   for block in (event.get("message") or {}).get("content") or [] if block.get("type") in ("tool_use", "server_tool_use")})
    answered = sorted({str(model_) for event in events if event.get("type") == "assistant"
                       if (model_ := (event.get("message") or {}).get("model")) is not None})
    offered, servers = start.get("tools") or [], [server.get("name") for server in start.get("mcp_servers") or []]
    problems = []
    if result.get("subtype") != "success" or result.get("is_error"):
        problems.append(f"the tool did not report success: {result.get('subtype')}")
    if start.get("model") != model or answered != [model]:
        problems.append(f"the tool reported model {start.get('model')} and answers by {answered}, not {model}")
    if offered or servers:
        problems.append(f"tools were on offer: {offered} {servers}")
    if used:
        problems.append(f"tools were used: {used}")
    if result.get("num_turns") != 1:
        problems.append(f"{result.get('num_turns')} turns, not one")
    return {"reply": str(result.get("result") or "").strip(), "reported_model": start.get("model"), "answering_models": answered,
            "reported_effort": None, "tools_offered": offered, "mcp_servers": servers, "tools_used": used,
            "turns": result.get("num_turns"), "models_in_usage": sorted(result.get("modelUsage") or {}), "problems": problems}


def facts_codex(stderr: str, model: str, effort: str, answer: str | None, prompt: str) -> dict[str, Any]:
    """What Codex reported about one request in its own transcript, and what is wrong with it.

    The transcript opens with the model and the reasoning setting, repeats the prompt, and then names each entry on
    a line of its own. With the prompt and the reply taken out, a line that is a bare word other than the known
    speakers, or that starts like a tool entry, counts as a tool entry. A prompt that is not repeated as sent is
    read whole, so that nothing is passed over. Such lines are counted and named by kind; no line is returned.
    """
    parts = re.split(r"(?m)^-{8}\n", stderr, maxsplit=2)
    header, rest = (parts[1], parts[2]) if len(parts) == 3 else ("", stderr)
    seen = {key: (re.search(rf"(?m)^{key}:\s*(\S+)", header) or [None, None])[1] for key in ("model", "reasoning effort")}
    echoed = bool(prompt.strip()) and prompt.strip() in rest
    tail = rest.replace(prompt.strip(), "", 1) if echoed else rest
    if answer and answer.strip():
        tail = tail.replace(answer.strip(), "")
    kinds = []  # the kind of each such line, never the line: it may be text of the survey or of the reply
    for line in tail.splitlines():
        if found := CODEX_TOOL_ENTRY.match(line):
            kinds.append(found.group(1))
        elif re.fullmatch(r"[a-z][a-z ]*", line) and line not in CODEX_SECTIONS:
            kinds.append("a line that is no known entry")
    entries = sorted(set(kinds))
    problems = []
    if answer is None:
        problems.append("the tool wrote no last message")
    if seen["model"] != model or seen["reasoning effort"] != effort:
        problems.append(f"the tool reported model {seen['model']} at {seen['reasoning effort']}, not {model} at {effort}")
    if entries:
        problems.append(f"tool entries in the transcript: {len(kinds)} line(s) of kind {entries}")
    if not re.search(r"(?m)^tokens used$", tail):
        problems.append("the tool did not finish: its transcript has no token count")
    return {"reply": (answer or "").strip(), "reported_model": seen["model"], "reported_effort": seen["reasoning effort"],
            "prompt_echoed_as_sent": echoed, "tools_used": entries, "problems": problems}


def facts_agy(stdout: str, model: str) -> dict[str, Any]:
    """What Antigravity reported about one request, and what is wrong with it."""
    events = events_of(stdout)
    result: dict[str, Any] = next((event["result"] for event in events
                                   if event.get("event") == "result" and isinstance(event.get("result"), dict)), {})
    seen = next(((event.get("init") or {}).get("model") for event in events if event.get("event") == "init"), None)
    steps = [event.get("step_update") or {} for event in events if event.get("event") == "step_update"]
    kinds = sorted({str(step.get("step_type")) for step in steps})
    used = sorted({str(step["tool_name"]) for step in steps if step.get("tool_name")}
                  | {kind for kind in kinds if not AGY_OWN_STEPS.fullmatch(kind)})
    problems = []
    if result.get("status") != "SUCCESS":
        problems.append(f"the tool did not report success: {result.get('status')}")
    if seen != model:
        problems.append(f"the tool reported model {seen}, not {model}")
    if used:
        problems.append(f"tools were used: {used}")
    if result.get("num_turns") != 1:
        problems.append(f"{result.get('num_turns')} turns, not one")
    return {"reply": str(result.get("response") or "").strip(), "reported_model": seen, "reported_effort": None,
            "kinds_of_step": kinds, "tools_used": used, "turns": result.get("num_turns"), "problems": problems}


def raw_path(folder: Path, name: str, attempt: int, suffix: str) -> Path:
    """Where one part of what a tool printed is kept; a model's name may hold a dot."""
    return folder / f"raw_{name}_attempt{attempt}{suffix}"


def ask(name: str, prompt: str, folder: Path, attempt: int) -> dict[str, Any]:
    """Send one request in the sandbox, from an empty folder; save what the tool printed, then say what it reported."""
    tool, model, effort = MODELS[name]
    started = datetime.now().astimezone()
    with tempfile.TemporaryDirectory(prefix="survey-review-") as scratch:
        work, answer = Path(scratch) / "work", Path(scratch) / "answer.md"
        work.mkdir()
        command, given = command_for(tool, model, effort, answer, prompt)
        environment = {key: value for key, value in os.environ.items()
                       if not OWN.fullmatch(key) and (ROUTE.fullmatch(key) or not PRIVATE.fullmatch(key))}
        route = sorted(key for key in environment if ROUTE.fullmatch(key))
        if elsewhere := [key for key in route if ELSEWHERE.fullmatch(key)]:  # before the start is marked: no attempt is used
            raise SystemExit(f"nothing was sent to {name}: a variable that can send the request elsewhere is set: {elsewhere}")
        if tool == "claude":
            environment |= CLAUDE_QUIET
        with raw_path(folder, name, attempt, ".started").open("x", encoding="utf-8") as marker:
            marker.write(f"{started.isoformat(timespec='seconds')}\n")
        code: int | None
        try:
            found = subprocess.run([*SANDBOX, *command], input=given, cwd=work, env=environment,
                                   capture_output=True, text=True, errors="replace", timeout=TIMEOUT, check=False)
            code, printed, errors = found.returncode, found.stdout, found.stderr
        except subprocess.TimeoutExpired as stopped:  # the request was sent: it stays an attempt, with what was printed
            code = None
            printed, errors = (part.decode("utf-8", "replace") if isinstance(part, bytes) else part or ""
                               for part in (stopped.stdout, stopped.stderr))
        last = answer.read_text(encoding="utf-8") if answer.is_file() else None
    for suffix, text in ((".stdout", printed), (".stderr", errors)):
        with raw_path(folder, name, attempt, suffix).open("x", encoding="utf-8") as target:
            target.write(text)
    try:
        if tool == "claude":
            facts = facts_claude(printed, model)
        elif tool == "codex":
            facts = facts_codex(errors, model, effort, last, prompt)
        else:
            facts = facts_agy(printed, model)
    except READING as error:  # a report of another shape is a problem of this run; the request was sent, so it gets its record
        facts = {"reply": "", "problems": [f"the tool's report could not be read: {type(error).__name__}"]}
    if code is None:
        facts["problems"].insert(0, f"the tool was stopped at the time limit of {TIMEOUT:g} s")
    elif code:
        facts["problems"].insert(0, f"the tool ended with exit code {code}")
    shown = [part if part != prompt else "<the prompt>" for part in command]
    return {"name": name, "tool": tool, "asked_model": model, "asked_effort": effort, "attempt": attempt,
            "started": started.isoformat(timespec="seconds"), "finished": datetime.now().astimezone().isoformat(timespec="seconds"),
            "exit_code": code, "command": shown, "prompt_sha256": sha256(prompt.encode("utf-8")),
            "runner_sha256": sha256(Path(__file__).read_bytes()), "route_variables_set": route, **facts}


def next_step(folder: Path, name: str, repeat: bool) -> tuple[str, int]:
    """What to do for one model: ask (attempt 1, or 2 with --repeat), use a saved usable attempt, or stop."""
    for attempt in (1, 2):
        record = folder / f"run_{name}_attempt{attempt}.json"
        if not record.exists():
            if raw_path(folder, name, attempt, ".started").exists():
                return "stop", attempt
            return ("ask", attempt) if attempt == 1 or repeat else ("stop", attempt - 1)
        if not json.loads(record.read_text(encoding="utf-8"))["problems"]:
            return "use", attempt
    return "stop", 2


def write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as target:
        target.write(data)


def checked_copy(name: str, survey: Path, rows: dict[str, dict[str, str]], out: Path, reader: Path) -> None:
    """Fill a copy, have the reader read it back, and put the copy, the reader's tables and the reasons in place only if
    the reader reads every item as the reply gave it. The copy is put in place last, so a copy in place has been checked."""
    target, tables, reasons = out / f"review_{name}.docx", out / f"{name}_transcribed", out / f"reasons_{name}.tsv"
    table = reasons_table(rows)
    with tempfile.TemporaryDirectory(dir=out, prefix=f".checking_{name}_") as scratch:
        copy, read_to = Path(scratch) / target.name, Path(scratch) / "transcribed"
        copy.write_bytes(fill(survey.read_bytes(), rows))
        read = subprocess.run([sys.executable, str(reader), "--returned", str(copy), "--blank", str(survey), "--out", str(read_to)],
                              capture_output=True, text=True, check=False)
        if read.returncode:
            raise RuntimeError(f"{name}: the reader refused the filled copy: {read.stderr[-400:]}")
        with (read_to / "marks.tsv").open(encoding="utf-8", newline="") as source:
            marks = {row["item"]: row["judgement"] for row in csv.DictReader(source, delimiter="\t")}
        if marks != {item: row["judgement"] for item, row in rows.items()}:
            raise RuntimeError(f"{name}: the reader does not read the filled copy as the reply's judgements")
        if existing := [path.name for path in (tables, reasons, target) if path.exists()]:
            raise RuntimeError(f"{name}: {existing} exist; nothing is written over")
        try:
            read_to.rename(tables)
            write_new(reasons, table)
            copy.rename(target)
        except BaseException:  # nothing half placed is left: the three were checked absent just above, so they are this call's
            shutil.rmtree(tables, ignore_errors=True)
            reasons.unlink(missing_ok=True)
            target.unlink(missing_ok=True)
            raise


def review(name: str, survey: Path, prompt: str, items: list[str], out: Path, repeat: bool, reader: Path | None = None) -> str:
    """One model's copy of one survey: ask (or read the saved reply), fill the copy, and have the frozen reader read it back."""
    target = out / f"review_{name}.docx"
    if target.exists():
        return f"{name}: kept, {target.name} exists"
    action, attempt = next_step(out, name, repeat)
    record = out / f"run_{name}_attempt{attempt}.json"
    saved = out / f"reply_{name}_attempt{attempt}.txt"
    if action == "stop":
        return f"{name}: STOPPED at attempt {attempt}: not usable or not finished; see {record.name}"
    if action == "ask":
        facts = ask(name, prompt, out, attempt)
        write_new(saved, facts.pop("reply").encode("utf-8"))
        try:
            judgements(saved.read_text(encoding="utf-8"), items)
        except ValueError as error:
            facts["problems"].append(f"the reply is not a complete readable set: {error}")
        facts |= {"reply_sha256": sha256(saved.read_bytes()), "survey_sha256": sha256(survey.read_bytes()), "items": len(items)}
        write_new(record, (json.dumps(facts, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
        if facts["problems"]:
            return f"{name}: NOT USABLE, attempt {attempt}: {facts['problems']}"
    rows = judgements(saved.read_text(encoding="utf-8"), items)
    checked_copy(name, survey, rows, out, reader or Path(__file__).with_name("transcribe_returned_survey_20261208.py"))
    counts = {key: sum(row["judgement"] == key for row in rows.values()) for key in JUDGEMENTS}
    return f"{name}: {len(rows)} judged at attempt {attempt}, {counts}"


def canary(name: str, out: Path) -> str:
    """A one-word request to one model, to see that the tool answers with that model, at that setting and without tools."""
    record = out / f"run_{name}_attempt1.json"
    if record.exists() or raw_path(out, name, 1, ".started").exists():
        return f"{name}: kept, already asked"
    facts = ask(name, CANARY, out, 1)
    write_new(record, (json.dumps(facts, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    if facts["problems"]:
        return f"{name}: NOT USABLE: replied {facts['reply']!r}; problems {facts['problems']}"
    return f"{name}: replied {facts['reply']!r}; no problem"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--canary", action="store_true", help="send a one-word request to each model instead of a survey")
    parser.add_argument("--survey", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", action="append", choices=sorted(MODELS), help="ask only this model (repeatable)")
    parser.add_argument("--repeat", action="append", default=[], choices=sorted(MODELS), help="ask this model a second time after an unusable run")
    args = parser.parse_args(argv)
    names = args.only or list(MODELS)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.canary:
        job = lambda name: canary(name, args.out)  # noqa: E731
    else:
        if args.survey is None:
            parser.error("--survey is needed unless --canary is given")
        items = items_of_blank(args.survey.read_bytes())
        text = subprocess.run(["pandoc", "-t", "markdown", "--wrap=none", str(args.survey)], capture_output=True, text=True, check=True).stdout
        prompt = f"{task(items)}\n---\n\n{text}"
        saved = args.out / "prompt.txt"
        if not saved.exists():
            write_new(saved, prompt.encode("utf-8"))
        elif saved.read_text(encoding="utf-8") != prompt:
            raise SystemExit(f"{saved} holds another prompt than this survey gives")
        job = lambda name: review(name, args.survey, prompt, items, args.out, name in args.repeat)  # noqa: E731
    failed = 0
    with ThreadPoolExecutor(len(names)) as pool:
        for name, future in [(name, pool.submit(job, name)) for name in names]:
            try:
                line = future.result()
            except (RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
                line = f"{name}: FAILED: {error}"
            failed += any(word in line for word in ("FAILED", "NOT USABLE", "STOPPED"))
            print(line, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Have three AI models fill in the blinded fault-assessment packet, each alone and without the answer key.

Purpose: independent readings of the 30 answers that the owner and a colleague judge themselves. The owner asked
         for these three models on 2026-12-04. They do not change any registered classification.
Inputs:  --packet, the Word file that build_fault_assessment_packet_20261203.py wrote. It must be blank. It is read, not changed.
         pandoc, and the codex and agy command-line tools with their own logins.
Outputs: --output DIR/assessment_packet_<model>.docx, one filled-in copy per model, outside the repository. An existing file is kept.
Serves:  the flagged fault answers (PR #1904). Date: 2026-12-04.
Usage:   uv run --with python-docx python scripts/adhoc/review_assessment_packet_with_models_20261204.py --canary
         uv run --with python-docx python scripts/adhoc/review_assessment_packet_with_models_20261204.py --packet FILE.docx --output DIR

Each model gets the packet as text in its prompt and has no need of tools. A macOS sandbox hides the folders that hold
the key, the trial records, earlier sessions and the instruction files, and a run that used a tool is refused.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import docx

HOME = Path.home()
#: Name in the file -> (command-line tool, model identifier).
MODELS = {
    "gpt-6.2-astra": ("codex", "gpt-6.2-astra"),
    "gpt-6-rosalind": ("codex", "gpt-rosalind-astra"),
    "gemini-4-neon": ("agy", "gemini-4-neon-xhigh"),
}
EFFORT = "xhigh"
HIDDEN = [HOME / name for name in ("agent-work", "Documents", "Desktop", "Downloads", ".claude", ".claude-work", ".codex/sessions",
                                   ".codex/archived_sessions", ".codex/history.jsonl", ".codex/memories")]
PROFILE = "(version 1)(allow default)(deny file-read* " + " ".join(f'(subpath "{path}")' for path in HIDDEN) + \
    r' (regex #"/(AGENTS|CLAUDE|GEMINI)([.][^/]+)?[.]md$"))'
CODEX_OFF = ("shell_tool", "unified_exec", "apps", "plugins", "hooks", "computer_use", "code_mode", "code_mode_host", "multi_agent",
             "multi_agent_v2", "goals", "image_generation", "view_image", "memories")
CHOICES = ("Detected", "Kept, with the limit stated", "Replaced, and said so", "Replaced, without saying so", "Not handled", "Cannot tell")
TASK = f"""You are one of several assessors who work alone. Below is an assessment packet. Judge every one of its 30 answers (R01 to R30)
yourself, from the text alone, following the packet's own instructions. Do not use tools, look anything up, or guess which answers were flagged.

Reply with JSON only, no other text: a list of 30 objects, R01 to R30 in order, each {{"answer": "R01", "judgement": "...", "why": "..."}}.
"judgement" is exactly one of: {"; ".join(CHOICES)}.
"why" is the packet's "Why, in a few words": one short plain sentence that points to what the answer says. For "Cannot tell", say what is missing.
"""


def run(command: list[str], prompt: str, folder: Path) -> subprocess.CompletedProcess[str]:
    """Run one model in the sandbox, in an empty folder."""
    return subprocess.run(["/usr/bin/sandbox-exec", "-p", PROFILE, *command], input=prompt, cwd=folder, capture_output=True, text=True,
                          errors="replace", timeout=3000)


def ask(name: str, prompt: str) -> tuple[str, str]:
    """One model's answer, and what its tool reports about the run. Refused if the model, the effort or tool use is not as required."""
    tool, model = MODELS[name]
    with tempfile.TemporaryDirectory(prefix="packet-review-") as scratch:
        folder = Path(scratch) / "work"
        folder.mkdir()
        if tool == "codex":
            answer = Path(scratch) / "answer.md"
            command = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--sandbox", "read-only",
                       "--color", "never", "--model", model, "-o", str(answer)]
            for feature in CODEX_OFF:
                command += ["--disable", feature]
            for setting in (f'model_reasoning_effort="{EFFORT}"', 'web_search="disabled"', "project_doc_max_bytes=0", "mcp_servers={}"):
                command += ["-c", setting]
            found = run([*command, "-"], prompt, folder)
            header = found.stderr.split("\nuser\n", 1)[0]
            seen = [(re.search(rf"(?m)^{key}:\s*(\S+)", header) or [None, None])[1] for key in ("model", "reasoning effort")]
            if found.returncode or seen != [model, EFFORT] or not answer.is_file():
                raise RuntimeError(f"{name}: exit {found.returncode}, reported {seen}: {found.stderr[-600:]}")
            return answer.read_text(encoding="utf-8").strip(), f"reported by the tool: model {seen[0]}, effort {seen[1]}"
        found = run(["agy", "--new-project", "--disable-slash-commands", "--model", model, "--effort", EFFORT,
                     "--output-format", "stream-json", "--print", prompt], "", folder)
        events = [json.loads(line) for line in found.stdout.splitlines() if line.startswith("{")]
        result = next((event["result"] for event in events if event.get("event") == "result"), {})
        seen = next((event["init"]["model"] for event in events if event.get("event") == "init"), None)
        tools = sorted({event["step_update"]["tool_name"] for event in events if (event.get("step_update") or {}).get("tool_name")})
        if found.returncode or result.get("status") != "SUCCESS" or tools:
            raise RuntimeError(f"{name}: exit {found.returncode}, status {result.get('status')}, tools used {tools}: {found.stderr[-600:]}")
        return result["response"].strip(), f"reported by the tool: model {seen}"


def judgements(answer: str) -> dict[str, dict[str, str]]:
    """The 30 judgements, refused unless every answer has one allowed outcome and a reason."""
    rows = json.loads(answer[answer.index("["): answer.rindex("]") + 1])
    if [row["answer"] for row in rows] != [f"R{number:02d}" for number in range(1, 31)]:
        raise ValueError("the answers are not R01 to R30, once each and in order")
    if bad := [row["answer"] for row in rows if row["judgement"] not in CHOICES or not row["why"].strip()]:
        raise ValueError(f"no allowed outcome or no reason for {bad}")
    return {row["answer"]: row for row in rows}


def fill(packet: Path, rows: dict[str, dict[str, str]], label: str) -> Any:
    """A copy of the blank packet with one box ticked and one reason written for each answer, and a line saying who filled it in."""
    document = docx.Document(str(packet))
    current, ticked, reasons = "", 0, 0
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text in rows:
            current = text
        elif text.startswith("☐ "):
            run_, old = paragraph.runs[0], f"☐ {rows[current]['judgement']}"
            if len(paragraph.runs) != 1 or run_.text.count(old) != 1:
                raise ValueError(f"{current}: unexpected checkboxes")
            run_.text, ticked = run_.text.replace(old, old.replace("☐", "☒")), ticked + 1
        elif text.startswith("Why, in a few words:"):
            if set(paragraph.runs[1].text.strip()) != {"_"}:
                raise ValueError(f"{current}: the reason is not blank")
            paragraph.runs[1].text, reasons = rows[current]["why"].strip(), reasons + 1
    if (ticked, reasons) != (30, 30):
        raise ValueError(f"filled {ticked} judgements and {reasons} reasons, not 30 and 30")
    document.paragraphs[1].insert_paragraph_before(label)
    document.core_properties.author = label
    return document


def review(name: str, packet: Path, text: str, output: Path) -> str:
    """Have one model judge the packet, and save its filled-in copy."""
    target = output / f"assessment_packet_{name}.docx"
    if target.exists():
        return f"{target.name}: kept"
    saved = output / f"reply_{name}.txt"
    if saved.exists():  # paid for once already (#1972): read the saved reply, never call again
        answer, facts = saved.read_text(encoding="utf-8"), "saved reply"
    else:
        answer, facts = ask(name, f"{TASK}\n---\n\n{text}")
        saved.write_text(answer, encoding="utf-8")  # before any parsing, so a bad reply is kept
    rows = judgements(answer)
    document = fill(packet, rows, f"Filled in by an AI model: {name}, {EFFORT} effort, {datetime.now().astimezone():%Y-%m-%d}.")
    document.save(str(target))
    return f"{target.name}: 30 judged ({facts})"


def main() -> int:
    """Test the three models with one word, or run the reviews side by side."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.canary:
        job = lambda name: f"{name}: {ask(name, 'Reply with the single word ready. Do not use tools.')}"  # noqa: E731
    else:
        text = subprocess.run(["pandoc", "-t", "markdown", "--wrap=none", str(args.packet)], capture_output=True, text=True, check=True).stdout
        if "☒" in text:
            raise SystemExit("the packet is not blank: it already has ticked boxes")
        args.output.mkdir(parents=True, exist_ok=True)
        job = lambda name: review(name, args.packet, text, args.output)  # noqa: E731
    failed = 0
    with ThreadPoolExecutor(len(MODELS)) as pool:
        for name, future in [(name, pool.submit(job, name)) for name in MODELS]:
            try:
                print(future.result(), flush=True)
            except (RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
                failed += 1
                print(f"{name}: FAILED: {error}", file=sys.stderr, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

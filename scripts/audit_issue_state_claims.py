#!/usr/bin/env python3
"""Read-only comparison of explicit document issue-state claims with GitHub (#714).

The default scope is the four documents named in the issue. Recognized assertions
place OPEN or CLOSED directly after an issue or slash-joined issue group, optionally
inside parentheses or after is/are. Dates and explanatory suffixes are not issue
subjects. Fenced/indented code, single-line code spans and historical "was open"
statements are not live claims.

Without --check this command only reports. With --check, mismatches exit 1 and an
incomplete authenticated lookup or unreadable document exits 2 (even when known
mismatches also exist). Unavailable authentication reports AUTH_UNAVAILABLE and
exits 0 for credential-free CI; that is explicitly not a successful state audit.
No issue, document, credential or report file is changed by this command.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
#: The development repository, where the issues are (#2362).
GITHUB_REPOSITORY = "CultureBotAI/MicroGrowAgents-dev"
GITHUB_TARGET = f"github.com/{GITHUB_REPOSITORY}"
#: The name it had until 2026-12-26. Files whose bytes are recorded keep that form of an issue link (#2365).
FORMER_GITHUB_REPOSITORY = "CultureBotAI/MicroGrowAgents"
DEFAULT_DOCUMENTS = (
    "docs/PQQ_STORY.md",
    "docs/SOBOL_NAMED_RESPONSE.md",
    "docs/TECHNICAL_GAPS.md",
    "docs/DECISIONS_FOR_HUMANS.md",
)
ISSUE = r"#[1-9]\d*\b"
CLAIM = re.compile(
    rf"(?<![\w/#])(?P<issues>{ISSUE}(?:\s*/\s*{ISSUE})*)"
    r"(?:\s*,\s*|\s*\(\s*|\s*\)\s+(?:is|are)\s+|\s+(?:(?:is|are)\s+)?)"
    r"(?P<state>OPEN|CLOSED)\b",
    re.IGNORECASE,
)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
LINK = re.compile(r"\[([^\]\n]*)\]\(([^)\n]*)\)")


@dataclass(frozen=True)
class Claim:
    """One issue's explicit state assertion, retaining its source location."""

    path: str
    line: int
    issue: int
    expected: str
    assertion: str


def _link_text(match: re.Match[str]) -> str:
    label, target = match.groups()
    issue = re.fullmatch(ISSUE, label)
    if issue and target in {
        f"https://github.com/{name}/issues/{label[1:]}" for name in (GITHUB_REPOSITORY, FORMER_GITHUB_REPOSITORY)
    }:
        return label
    return " LINK "


def _visible_line(line: str, in_comment: bool) -> tuple[str, bool]:
    """Mask comments and single-line code spans in source order (#1399)."""
    visible: list[str] = []
    position = 0
    while position < len(line):
        if in_comment:
            end = line.find("-->", position)
            if end < 0:
                break
            in_comment = False
            position = end + 3
            visible.append(" COMMENT ")
        elif line.startswith("<!--", position):
            in_comment = True
            position += 4
            visible.append(" COMMENT ")
        elif line[position] == "`":
            end = position + 1
            while end < len(line) and line[end] == "`":
                end += 1
            closing = re.search(rf"(?<!`)`{{{end - position}}}(?!`)", line[end:])
            if closing:
                visible.append(" CODE ")
                position = end + closing.end()
            else:
                visible.append(line[position:end])
                position = end
        else:
            visible.append(line[position])
            position += 1
    return "".join(visible), in_comment


def scan_document(path: Path) -> list[Claim]:
    """Extract adjacent assertions without crossing sentences, code or references."""
    text = path.read_text(encoding="utf-8")
    claims: list[Claim] = []
    fence: tuple[str, int] | None = None
    in_comment = False
    for number, line in enumerate(text.splitlines(), 1):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
            continue
        if marker and not in_comment:
            fence = marker[1][0], len(marker[1])
            continue
        if not in_comment and line.startswith(("    ", "\t")):
            continue
        line, in_comment = _visible_line(line, in_comment)
        line = LINK.sub(_link_text, line)
        line = line.replace("*", "").replace("__", "").replace("~~", "")
        for match in CLAIM.finditer(line):
            for issue in re.findall(ISSUE, match["issues"]):
                claims.append(Claim(str(path), number, int(issue[1:]), match["state"].upper(), match[0]))
    return claims


def authentication() -> tuple[str, str | None]:
    """Check only the active GitHub account; never request or print a token."""
    try:
        result = subprocess.run(
            ["gh", "auth", "status", "--hostname", "github.com", "--active"],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except FileNotFoundError:
        return "AUTH_UNAVAILABLE", "gh executable is unavailable; issue states were not checked"
    except (OSError, subprocess.TimeoutExpired) as error:
        return "INCOMPLETE", f"authentication check unavailable ({type(error).__name__})"
    if result.returncode:
        return "AUTH_UNAVAILABLE", f"active authentication could not be confirmed (exit {result.returncode})"
    return "AVAILABLE", None


def issue_state(number: int) -> tuple[str | None, str | None]:
    """Fetch one explicitly targeted issue, validating its identity and state."""
    try:
        result = subprocess.run(
            ["gh", "issue", "view", str(number), "--repo", GITHUB_TARGET, "--json", "number,state"],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"issue lookup unavailable ({type(error).__name__})"
    if result.returncode:
        return None, f"issue lookup failed (exit {result.returncode})"
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None, "issue lookup returned invalid JSON"
    if (not isinstance(data, dict) or type(data.get("number")) is not int
            or data["number"] != number or not isinstance(data.get("state"), str)
            or data["state"] not in {"OPEN", "CLOSED"}):
        return None, "issue lookup returned an unexpected identity or state"
    return str(data["state"]), None


def audit_documents(paths: list[Path]) -> dict[str, Any]:
    """Report all readable claims and preserve both unknowns and mismatches."""
    claims: list[Claim] = []
    documents: list[str] = []
    document_errors: list[dict[str, str]] = []
    for path in dict.fromkeys(paths):
        try:
            extracted = scan_document(path)
        except (OSError, UnicodeError) as error:
            document_errors.append({"path": str(path), "reason": type(error).__name__})
        else:
            documents.append(str(path))
            claims.extend(extracted)
    numbers = sorted({claim.issue for claim in claims})
    states: dict[int, str] = {}
    unavailable: dict[int, str] = {}
    auth, auth_reason = authentication() if numbers else ("NOT_NEEDED", None)
    for number in numbers:
        if auth != "AVAILABLE":
            unavailable[number] = auth_reason or "authentication unavailable"
            continue
        state, reason = issue_state(number)
        if state is None:
            unavailable[number] = reason or "issue state unavailable"
        else:
            states[number] = state
    findings = []
    for claim in claims:
        actual = states.get(claim.issue)
        findings.append({
            **asdict(claim), "actual": actual,
            "status": "UNAVAILABLE" if actual is None else "MATCH" if actual == claim.expected else "MISMATCH",
            "reason": unavailable.get(claim.issue),
        })
    if document_errors or auth == "INCOMPLETE" or (auth == "AVAILABLE" and unavailable):
        status = "INCOMPLETE"
    elif auth == "AUTH_UNAVAILABLE":
        status = "AUTH_UNAVAILABLE"
    elif any(row["status"] == "MISMATCH" for row in findings):
        status = "MISMATCH"
    else:
        status = "MATCH" if claims else "NO_ASSERTIONS"
    return {
        "repository": GITHUB_REPOSITORY,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": status, "authentication": auth, "authentication_detail": auth_reason,
        "documents": documents, "document_errors": document_errors,
        "claims": len(claims), "required_issues": len(numbers), "checked_issues": len(states),
        "findings": findings,
        "unavailable": [{"issue": number, "reason": reason} for number, reason in unavailable.items()],
        "scope": "Only recognized explicit issue-state assertions in the requested documents; no historical-state verification or prose correction.",
    }


def print_report(report: dict[str, Any]) -> None:
    """Display coverage and locations without treating unavailable data as a pass."""
    print(f"{report['status']}: {report['claims']} explicit claim(s) in {len(report['documents'])} "
          f"readable document(s); {report['checked_issues']}/{report['required_issues']} issue states checked.")
    for error in report["document_errors"]:
        print(f"  UNREADABLE {error['path']}: {error['reason']}")
    for row in report["findings"]:
        detail = f"GitHub {row['actual']}" if row["actual"] else row["reason"]
        print(f"  {row['status']} {row['path']}:{row['line']}: #{row['issue']} "
              f"claims {row['expected']}; {detail}")
    if report["status"] in {"AUTH_UNAVAILABLE", "INCOMPLETE", "NO_ASSERTIONS"}:
        print("  This is not a complete live-state verification. See the reported coverage.")
    print("  Findings require human review; documents and issue states were not changed.")


def main(argv: list[str] | None = None) -> int:
    """Audit explicit claims; --check distinguishes mismatches from incomplete checks."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", type=Path, help="Markdown files; defaults to the four guarded documents")
    parser.add_argument("--check", action="store_true", help="exit 1 on mismatch; 2 on incomplete lookup or document scope")
    parser.add_argument("--json", action="store_true", help="print a machine-readable report to stdout")
    args = parser.parse_args(argv)
    report = audit_documents(args.paths or [REPO / name for name in DEFAULT_DOCUMENTS])
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print_report(report)
    if args.check:
        if report["status"] == "INCOMPLETE":
            return 2
        if report["status"] == "MISMATCH":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

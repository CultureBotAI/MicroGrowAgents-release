"""Read-only document issue-state auditing (#714, #1398, #1399)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from scripts import audit_issue_state_claims as audit


@pytest.mark.parametrize(("text", "expected"), [
    ("(#498, OPEN)", [(498, "OPEN")]),
    ("**#502** (CLOSED 2026-09-07)", [(502, "CLOSED")]),
    ("(#517 / #536, CLOSED, fixed via #541)", [(517, "CLOSED"), (536, "CLOSED")]),
    ("**#517 / #536** (OPEN)", [(517, "OPEN"), (536, "OPEN")]),
    ("(#498) is CLOSED 2026-09-08", [(498, "CLOSED")]),
    ("#544 is CLOSED; #502 closed 2026-09-07.", [(544, "CLOSED"), (502, "CLOSED")]),
    ("#1234 / #12345 are open", [(1234, "OPEN"), (12345, "OPEN")]),
    ("#498 was OPEN before #541 closed.", [(541, "CLOSED")]),
    ("#498 is not CLOSED", []),
    ("#498 discusses a CLOSED gap; unrelated #541", []),
    ("#498; OPEN questions remain", []),
    ("#498 (CLOSED, fixed via #541); #600 OPEN", [(498, "CLOSED"), (600, "OPEN")]),
])
def test_explicit_claims_keep_their_issue_group(tmp_path, text, expected):
    path = tmp_path / "claims.md"
    path.write_text("Heading\n" + text + "\n")
    claims = audit.scan_document(path)
    assert [(item.issue, item.expected) for item in claims] == expected
    assert all(item.path == str(path) and item.line == 2 for item in claims)


def test_code_examples_do_not_become_state_assertions(tmp_path):
    path = tmp_path / "claims.md"
    path.write_text(
        "`#111 OPEN` is an example. #222 CLOSED\n"
        "```md\n#333 OPEN\n```\n"
        "~~~text\n#444 CLOSED\n~~~\n"
        "    #555 OPEN\n"
        "#666 OPEN\n"
    )
    assert [(item.issue, item.line) for item in audit.scan_document(path)] == [(222, 1), (666, 9)]


def test_links_and_comments_do_not_change_repository_or_line_attribution(tmp_path):
    path = tmp_path / "claims.md"
    path.write_text(
        "<!-- #111 OPEN\n#222 CLOSED -->\n"
        "[#333](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/333) OPEN\n"
        "[#444 CLOSED](https://github.com/other/repository/issues/444)\n"
        "#555 `example` OPEN\n"
    )
    assert [(item.issue, item.line) for item in audit.scan_document(path)] == [(333, 3)]


def test_an_issue_link_in_the_old_form_of_the_address_is_still_read(tmp_path):
    """#2365: files whose bytes are recorded keep the address the repository had before #2362."""
    path = tmp_path / "claims.md"
    former = f"https://github.com/{audit.FORMER_GITHUB_REPOSITORY}/issues"
    path.write_text(
        f"[#333]({former}/333) OPEN\n"
        f"[#444](https://github.com/{audit.FORMER_GITHUB_REPOSITORY}-other/issues/444) OPEN\n"  # another repository
        f"[#555]({former}/556) CLOSED\n"  # the label and the target disagree
    )
    assert [(item.issue, item.line) for item in audit.scan_document(path)] == [(333, 1)]


@pytest.fixture
def gh_boundary(monkeypatch):
    calls = []
    state = {"auth": 0, "responses": {}}

    def run(command, *, capture_output, text, timeout, check):
        assert capture_output and text and timeout > 0 and not check
        calls.append(command)
        if command == ["gh", "auth", "status", "--hostname", "github.com", "--active"]:
            response = state["auth"]
            if isinstance(response, Exception):
                raise response
            return subprocess.CompletedProcess(command, response, "", "authentication unavailable")
        assert command[:3] == ["gh", "issue", "view"]
        assert command[4:] == ["--repo", "github.com/CultureBotAI/MicroGrowAgents-dev", "--json", "number,state"]
        number = int(command[3])
        response = state["responses"][number]
        if isinstance(response, Exception):
            raise response
        code, output = response
        return subprocess.CompletedProcess(command, code, output, "unavailable boundary fixture")

    monkeypatch.setattr(audit.subprocess, "run", run)
    return state, calls


def document(tmp_path: Path, text: str, name: str = "claims.md") -> Path:
    path = tmp_path / name
    path.write_text(text)
    return path


def response(number: int, state: str) -> tuple[int, str]:
    return 0, json.dumps({"number": number, "state": state})


def read_report(capsys):
    return json.loads(capsys.readouterr().out)


def test_mismatch_report_is_read_only_and_each_issue_is_fetched_once(tmp_path, gh_boundary, capsys):
    state, calls = gh_boundary
    text = "(#517 / #536, CLOSED, fixed via #541)\n#517 CLOSED\n"
    path = document(tmp_path, text)
    before = path.stat()
    state["responses"] = {517: response(517, "OPEN"), 536: response(536, "CLOSED")}
    assert audit.main([str(path), "--check", "--json"]) == 1
    report = read_report(capsys)
    assert report["status"] == "MISMATCH"
    assert report["checked_issues"] == 2 and report["claims"] == 3
    assert [row["issue"] for row in report["findings"] if row["status"] == "MISMATCH"] == [517, 517]
    assert [call[3] for call in calls if call[1:3] == ["issue", "view"]] == ["517", "536"]
    after = path.stat()
    assert path.read_text() == text
    assert (after.st_ino, after.st_size, after.st_mtime_ns) == (before.st_ino, before.st_size, before.st_mtime_ns)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["claims.md"]


def test_report_mode_retains_mismatch_but_exits_zero(tmp_path, gh_boundary, capsys):
    state, _ = gh_boundary
    path = document(tmp_path, "#501 CLOSED\n")
    state["responses"] = {501: response(501, "OPEN")}
    assert audit.main([str(path), "--json"]) == 0
    assert read_report(capsys)["status"] == "MISMATCH"


def test_all_matched_means_only_the_extracted_claims_were_checked(tmp_path, gh_boundary, capsys):
    state, _ = gh_boundary
    path = document(tmp_path, "#501 CLOSED\nUnqualified #800 reference.\n")
    state["responses"] = {501: response(501, "CLOSED")}
    assert audit.main([str(path), "--check", "--json"]) == 0
    report = read_report(capsys)
    assert report["status"] == "MATCH" and report["claims"] == 1
    assert report["checked_issues"] == 1 and not report["unavailable"]


@pytest.mark.parametrize("auth", [1, FileNotFoundError("gh unavailable")])
def test_no_auth_is_explicitly_unchecked_and_nonblocking(tmp_path, gh_boundary, capsys, auth):
    state, calls = gh_boundary
    state["auth"] = auth
    path = document(tmp_path, "#501 CLOSED\n")
    assert audit.main([str(path), "--check", "--json"]) == 0
    report = read_report(capsys)
    assert report["status"] == "AUTH_UNAVAILABLE"
    assert report["checked_issues"] == 0 and report["claims"] == 1
    assert report["findings"][0]["status"] == "UNAVAILABLE"
    assert len(calls) == 1


def test_authentication_timeout_is_incomplete_not_missing_credentials(tmp_path, gh_boundary, capsys):
    state, _ = gh_boundary
    state["auth"] = subprocess.TimeoutExpired("gh", 30)
    path = document(tmp_path, "#501 CLOSED\n")
    assert audit.main([str(path), "--check", "--json"]) == 2
    assert read_report(capsys)["status"] == "INCOMPLETE"


@pytest.mark.parametrize("bad", [
    (1, ""), (0, "not json"), (0, "{}"), (0, "[]"),
    (0, '{"number": 999, "state": "CLOSED"}'),
    (0, '{"number": 502, "state": "MERGED"}'),
    (0, '{"number": 502, "state": []}'),
    subprocess.TimeoutExpired("gh", 30),
])
def test_partial_lookup_is_incomplete_and_keeps_known_mismatches(tmp_path, gh_boundary, capsys, bad):
    state, _ = gh_boundary
    path = document(tmp_path, "#501 CLOSED\n#502 OPEN\n")
    state["responses"] = {501: response(501, "OPEN"), 502: bad}
    assert audit.main([str(path), "--check", "--json"]) == 2
    report = read_report(capsys)
    assert report["status"] == "INCOMPLETE"
    assert report["checked_issues"] == 1
    assert [row["status"] for row in report["findings"]] == ["MISMATCH", "UNAVAILABLE"]
    assert report["unavailable"][0]["issue"] == 502


def test_missing_document_is_incomplete_even_without_auth(tmp_path, gh_boundary, capsys):
    state, _ = gh_boundary
    state["auth"] = 1
    path = document(tmp_path, "#501 CLOSED\n")
    missing = tmp_path / "missing.md"
    assert audit.main([str(path), str(missing), "--check", "--json"]) == 2
    report = read_report(capsys)
    assert report["status"] == "INCOMPLETE"
    assert report["document_errors"][0]["path"] == str(missing)


def test_no_assertions_is_not_a_successful_live_state_audit(tmp_path, gh_boundary, capsys):
    _, calls = gh_boundary
    path = document(tmp_path, "A reference to #501.\n")
    assert audit.main([str(path), "--check", "--json"]) == 0
    report = read_report(capsys)
    assert report["status"] == "NO_ASSERTIONS"
    assert report["checked_issues"] == 0 and not calls


def test_default_scope_includes_the_generated_control(tmp_path, monkeypatch, gh_boundary, capsys):
    expected = {"docs/PQQ_STORY.md", "docs/SOBOL_NAMED_RESPONSE.md",
                "docs/TECHNICAL_GAPS.md", "docs/DECISIONS_FOR_HUMANS.md"}
    for name in expected:
        target = tmp_path / name
        target.parent.mkdir(exist_ok=True)
        target.write_text("No explicit assertions.\n")
    monkeypatch.setattr(audit, "REPO", tmp_path)
    assert audit.main(["--json"]) == 0
    report = read_report(capsys)
    assert set(report["documents"]) == {str(tmp_path / name) for name in expected}
    assert report["status"] == "NO_ASSERTIONS"


def test_foreign_host_cannot_redirect_issue_lookup(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GH_HOST", "foreign.invalid")
    path = document(tmp_path, "#501 CLOSED\n")

    def run(command, *, capture_output, text, timeout, check):
        if command[1:3] == ["auth", "status"]:
            assert command == ["gh", "auth", "status", "--hostname", "github.com", "--active"]
            return subprocess.CompletedProcess(command, 0, "", "")
        assert command == ["gh", "issue", "view", "501", "--repo",
                           "github.com/CultureBotAI/MicroGrowAgents-dev", "--json", "number,state"]
        return subprocess.CompletedProcess(command, 0, json.dumps({"number": 501, "state": "CLOSED"}), "")

    monkeypatch.setattr(audit.subprocess, "run", run)
    assert audit.main([str(path), "--check", "--json"]) == 0
    assert read_report(capsys)["status"] == "MATCH"


@pytest.mark.parametrize(("text", "line"), [
    ("`<!--` is literal code.\n#501 OPEN\n", 2),
    ("```html\n<!--\n```\n#501 OPEN\n", 4),
])
def test_comment_markers_in_code_cannot_hide_later_claims(tmp_path, text, line):
    path = document(tmp_path, text)
    assert [(item.issue, item.line) for item in audit.scan_document(path)] == [(501, line)]

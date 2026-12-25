"""The manifest link-sharing invariant (#135).

#135 found the sharing inconsistent under either reading of the policy — 20 of 23 files
link-readable and 3 not — which breaks `just download` for a non-member whichever way it
was meant. The decision is that link-readable is intended, so what needs testing is that
the audit actually notices a deviation instead of reporting a comfortable pass, and that
it degrades to a report rather than a failure where credentials do not exist.
"""

from __future__ import annotations

import importlib
from http.client import HTTPException
import os
from pathlib import Path
import subprocess

import pytest

from scripts import audit_manifest_sharing as audit
from tests.optional_runtime_requirements import import_test_extra


def test_every_manifest_id_is_collected_once_and_in_order(tmp_path, monkeypatch):
    (tmp_path / "download.yaml").write_text("url: gdrive:AAAAAAAAAAAAAAAAAAAAAAAA\n")
    (tmp_path / "download_ber_cmm_am1.yaml").write_text(
        "url: gdrive:BBBBBBBBBBBBBBBBBBBBBBBB\nother: gdrive:AAAAAAAAAAAAAAAAAAAAAAAA\n"
    )
    monkeypatch.setattr(audit, "REPO", tmp_path)
    # sorted() puts download.yaml first: '.' (0x2E) sorts before '_' (0x5F).
    assert audit.manifest_ids() == [
        ("download.yaml", "A" * 24),
        ("download_ber_cmm_am1.yaml", "B" * 24),
    ]


def test_a_manifest_that_gains_its_first_gdrive_id_is_picked_up(tmp_path, monkeypatch):
    """The audit globs download*.yaml rather than naming two.

    #135 audited download.yaml and download_ber_cmm_am1.yaml by name. download_public.yaml
    and download_gapmind.yaml carry no gdrive ids today -- so naming only two means the day
    one of them gains an id, it goes unchecked in silence.
    """
    monkeypatch.setattr(audit, "REPO", tmp_path)
    (tmp_path / "download_public.yaml").write_text("url: gdrive:CCCCCCCCCCCCCCCCCCCCCCCC\n")
    assert audit.manifest_ids() == [("download_public.yaml", "C" * 24)]


def test_absent_credentials_report_rather_than_fail(tmp_path, monkeypatch, capsys):
    """A fresh clone and CI have no service account; that is not a policy violation."""
    monkeypatch.setattr(audit, "SA_PATH", tmp_path / "nope.json")
    assert audit.main(["--check"]) == 0
    assert "credentials absent" in capsys.readouterr().out


def test_absent_credentials_do_not_load_optional_client_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """The credential-free report must not depend on an installed Google stack."""
    monkeypatch.setattr(audit, "SA_PATH", tmp_path / "missing.json")

    def unexpected_optional_import():
        raise AssertionError("Google clients are unnecessary without credentials")

    monkeypatch.setattr(audit, "_lookup_error_types", unexpected_optional_import)
    assert audit.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "sharing not checked" in out
    assert "every manifest file matches" not in out


def test_an_exemption_without_a_reason_is_itself_a_deviation(tmp_path, monkeypatch, capsys):
    """An exemption nobody had to justify is how the 20/3 split accumulated."""
    monkeypatch.setattr(audit, "SA_PATH", tmp_path / "nope.json")  # stop before the API
    monkeypatch.setattr(audit, "EXEMPT", {"D" * 24: "   "})
    assert audit.main(["--check"]) == 1
    assert "EXEMPT with no reason recorded" in capsys.readouterr().out


class _FakeDrive:
    """Minimal stand-in for the two Drive calls the audit makes."""

    def __init__(self, table):
        self._table = table

    def files(self):
        return self

    def permissions(self):
        return self

    def get(self, *, fileId, fields, supportsAllDrives):
        self._pending = ("get", fileId)
        return self

    def list(self, *, fileId, supportsAllDrives, fields, pageSize=None, pageToken=None):
        self._pending = ("list", fileId, pageToken)
        return self

    def execute(self):
        kind, file_id, *rest = self._pending
        name, link, discoverable = self._table[file_id]
        if kind == "get":
            return {"name": name}
        token = rest[0] if rest else None
        # Page 1 carries only a decoy user grant; the `anyone` permission is on page 2, so
        # a caller that ignores nextPageToken sees a restricted file.
        if token is None:
            return {
                "permissions": [{"type": "user", "role": "reader"}],
                "nextPageToken": "page2",
            }
        if not link:
            return {"permissions": [{"type": "user", "role": "reader"}]}
        return {
            "permissions": [
                {"type": "anyone", "role": "reader", "allowFileDiscovery": discoverable}
            ]
        }


def _run(monkeypatch, tmp_path, table, argv, *, service=None):
    (tmp_path / "download.yaml").write_text("".join(f"url: gdrive:{fid}\n" for fid in table))
    monkeypatch.setattr(audit, "REPO", tmp_path)
    monkeypatch.setattr(audit, "SA_PATH", tmp_path)  # exists, so the client is built
    monkeypatch.setattr(audit, "drive_client", lambda: service or _FakeDrive(table))
    return audit.main(argv)


def test_all_link_readable_passes(monkeypatch, tmp_path):
    table = {"A" * 24: ("open.tar.gz", True, False)}
    assert _run(monkeypatch, tmp_path, table, ["--check"]) == 0


def test_a_restricted_file_fails_the_check_and_is_named(monkeypatch, tmp_path, capsys):
    """The 20/3 split this issue found must not report as a pass."""
    table = {
        "A" * 24: ("open.tar.gz", True, False),
        "B" * 24: ("kg_microbe_core_2026-01-24.tar.gz", False, False),
    }
    assert _run(monkeypatch, tmp_path, table, ["--check"]) == 1
    out = capsys.readouterr().out
    assert "kg_microbe_core_2026-01-24.tar.gz" in out
    assert "not link-readable" in out


def test_a_discoverable_file_fails_even_though_it_is_link_readable(monkeypatch, tmp_path, capsys):
    """Discovery-off is the whole difference between 'unlisted' and 'published'."""
    table = {"A" * 24: ("indexed.tar.gz", True, True)}
    assert _run(monkeypatch, tmp_path, table, ["--check"]) == 1
    assert "DISCOVERABLE" in capsys.readouterr().out


def test_an_exemption_needs_a_reason_recorded_beside_it(monkeypatch, tmp_path):
    table = {"B" * 24: ("deliberately_closed.csv", False, False)}
    monkeypatch.setattr(audit, "EXEMPT", {"B" * 24: "closed pending the #83 deposit"})
    assert _run(monkeypatch, tmp_path, table, ["--check"]) == 0
    assert all(reason for reason in audit.EXEMPT.values())


def test_without_check_a_deviation_still_reports_but_does_not_fail(monkeypatch, tmp_path):
    table = {"B" * 24: ("closed.tar.gz", False, False)}
    assert _run(monkeypatch, tmp_path, table, []) == 0


def test_the_real_repo_has_manifests_to_audit():
    """A glob that silently matches nothing would report a comfortable zero."""
    found = [p.name for p in audit.manifests()]
    assert "download.yaml" in found
    assert "download_ber_cmm_am1.yaml" in found


def test_credentials_can_be_pointed_elsewhere(monkeypatch, tmp_path):
    """The default SA path is one machine's layout; it must not be the only option."""
    monkeypatch.setenv("MGA_DRIVE_CREDENTIALS", str(tmp_path / "sa.json"))
    reloaded = importlib.reload(audit)
    try:
        assert reloaded.SA_PATH == tmp_path / "sa.json"
    finally:
        monkeypatch.delenv("MGA_DRIVE_CREDENTIALS")
        importlib.reload(audit)


def test_permissions_beyond_the_first_page_are_still_seen(monkeypatch, tmp_path):
    """permissions().list paginates; the fake drive puts `anyone` on page 2 deliberately.

    Verified against the live API with pageSize=1 that a nextPageToken really is returned.
    These files carry ~9 permissions, so an unpaged call is complete today by luck; a file
    that accumulated more than a page of grants would read as restricted when it is not.
    """
    table = {"A" * 24: ("open.tar.gz", True, False)}
    assert _run(monkeypatch, tmp_path, table, ["--check"]) == 0


class _FailingDrive(_FakeDrive):
    """Fail one offline request while exercising the real lookup and pagination code."""

    def __init__(self, table, failure: Exception, *, failed_call=("get", "B" * 24)):
        super().__init__(table)
        self.failure = failure
        self.failed_call = failed_call
        self.calls: list[tuple[str | None, ...]] = []

    def execute(self):
        self.calls.append(self._pending)
        if self._pending == self.failed_call:
            raise self.failure
        return super().execute()


def _external_failure(kind: str) -> Exception:
    if kind == "timeout":
        return TimeoutError("lookup timed out")
    if kind == "connection":
        return ConnectionError("connection failed")
    if kind == "http_protocol":
        return HTTPException("incomplete HTTP response")
    import_test_extra("googleapiclient")
    if kind == "api":
        from googleapiclient.errors import HttpError
        from httplib2 import Response

        return HttpError(Response({"status": "503"}), b'{"error":{"message":"unavailable"}}')
    if kind == "authentication":
        from google.auth.exceptions import RefreshError

        return RefreshError("token refresh failed")
    from httplib2 import ServerNotFoundError

    return ServerNotFoundError("name resolution failed")


@pytest.mark.parametrize("kind", ["timeout", "connection", "http_protocol", "api", "authentication", "dns"])
@pytest.mark.parametrize("argv", [[], ["--check"], ["--check", "--require-complete"]])
def test_lookup_failure_is_unknown_not_a_policy_deviation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    kind: str, argv: list[str],
) -> None:
    """#705: an unavailable lookup cannot establish a file's sharing permissions."""
    table = {"B" * 24: ("unknown.tar.gz", True, False)}
    service = _FailingDrive(table, _external_failure(kind))
    assert _run(monkeypatch, tmp_path, table, argv, service=service) == (
        2 if argv else 0
    )
    out = capsys.readouterr().out
    assert "UNKNOWN" in out and "B" * 24 in out
    assert "Checked 0 of 1 file(s)" in out
    assert "0 confirmed deviation(s); 1 unknown file(s)" in out
    assert "audit incomplete" in out
    assert "every manifest file matches" not in out
    assert "Either open" not in out


@pytest.mark.parametrize("argv", [["--check"], ["--check", "--require-complete"]])
def test_failed_later_permission_page_leaves_the_whole_file_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    table = {"B" * 24: ("open.tar.gz", True, False)}
    service = _FailingDrive(
        table, TimeoutError("second page unavailable"), failed_call=("list", "B" * 24, "page2")
    )
    assert _run(monkeypatch, tmp_path, table, argv, service=service) == 2
    out = capsys.readouterr().out
    assert service.calls == [("get", "B" * 24), ("list", "B" * 24, None), ("list", "B" * 24, "page2")]
    assert "0 confirmed deviation(s); 1 unknown file(s)" in out
    assert "RESTRICTED" not in out
    assert "every manifest file matches" not in out


@pytest.mark.parametrize("argv", [["--check"], ["--check", "--require-complete"]])
def test_mixed_audit_preserves_deviations_and_continues_after_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    table = {
        "A" * 24: ("restricted.tar.gz", False, False),
        "B" * 24: ("unknown.tar.gz", True, False),
        "C" * 24: ("open.tar.gz", True, False),
    }
    service = _FailingDrive(table, TimeoutError("lookup timed out"))
    assert _run(monkeypatch, tmp_path, table, argv, service=service) == 2
    out = capsys.readouterr().out
    assert "restricted.tar.gz" in out and "not link-readable" in out
    assert "open.tar.gz" in out
    assert "Checked 2 of 3 file(s): 1 link-readable" in out
    assert "1 confirmed deviation(s); 1 unknown file(s)" in out
    assert "every manifest file matches" not in out


@pytest.mark.parametrize("failure", [KeyError("missing field"), TypeError("bad call"), RuntimeError("bug")])
@pytest.mark.parametrize("argv", [["--check"], ["--check", "--require-complete"]])
def test_programming_errors_are_not_reported_as_sharing_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    failure: Exception, argv: list[str],
) -> None:
    table = {"B" * 24: ("unknown.tar.gz", True, False)}
    service = _FailingDrive(table, failure)
    with pytest.raises(type(failure)) as error:
        _run(monkeypatch, tmp_path, table, argv, service=service)
    assert error.value is failure
    out = capsys.readouterr().out
    assert "every manifest file matches" not in out
    assert "Either open" not in out


@pytest.mark.parametrize("argv", [["--check"], ["--check", "--require-complete"]])
def test_client_transport_failure_reports_all_files_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    (tmp_path / "download.yaml").write_text("url: gdrive:AAAAAAAAAAAAAAAAAAAAAAAA\n")
    monkeypatch.setattr(audit, "REPO", tmp_path)
    monkeypatch.setattr(audit, "SA_PATH", tmp_path)

    def unavailable_client():
        raise TimeoutError("client discovery timed out")

    monkeypatch.setattr(audit, "drive_client", unavailable_client)
    assert audit.main(argv) == 2
    out = capsys.readouterr().out
    assert "1 unknown file(s)" in out
    assert "audit incomplete" in out
    assert "every manifest file matches" not in out
    assert "Either open" not in out


def test_require_complete_requires_check(capsys: pytest.CaptureFixture[str]) -> None:
    """#705: strict completeness must not silently become report-only behavior."""
    with pytest.raises(SystemExit) as error:
        audit.main(["--require-complete"])
    assert error.value.code == 2
    assert "--require-complete requires --check" in capsys.readouterr().err


@pytest.mark.parametrize("bad_exemption", [False, True])
def test_require_complete_rejects_missing_credentials_without_google_imports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    bad_exemption: bool,
) -> None:
    """An unavailable audit outranks a known exemption defect at the deposit checkpoint."""
    (tmp_path / "download.yaml").write_text("url: gdrive:AAAAAAAAAAAAAAAAAAAAAAAA\n")
    monkeypatch.setattr(audit, "REPO", tmp_path)
    monkeypatch.setattr(audit, "SA_PATH", tmp_path / "absent.json")
    if bad_exemption:
        monkeypatch.setattr(audit, "EXEMPT", {"A" * 24: " "})

    def unexpected_optional_import():
        raise AssertionError("Google clients are unnecessary without credentials")

    monkeypatch.setattr(audit, "_lookup_error_types", unexpected_optional_import)
    assert audit.main(["--check", "--require-complete"]) == 2
    out = capsys.readouterr().out
    assert "credentials absent" in out and "audit incomplete" in out
    assert "every manifest file matches" not in out
    assert ("EXEMPT with no reason recorded" in out) is bad_exemption


@pytest.mark.parametrize("content", [None, "", "url: https://example.org/data.tar.gz\n"])
def test_require_complete_rejects_no_targets_before_loading_drive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    """Missing or Drive-free manifests cannot certify a completed sharing audit."""
    if content is not None:
        (tmp_path / "download.yaml").write_text(content)
    monkeypatch.setattr(audit, "REPO", tmp_path)

    def unexpected_client():
        raise AssertionError("No Drive targets to look up")

    monkeypatch.setattr(audit, "drive_client", unexpected_client)
    monkeypatch.setattr(audit, "_lookup_error_types", unexpected_client)
    assert audit.main(["--check", "--require-complete"]) == 2
    out = capsys.readouterr().out
    assert "0 unique gdrive ids" in out
    assert "audit incomplete: no manifest Drive targets found" in out
    assert "every manifest file matches" not in out


@pytest.mark.parametrize("input_failure", ["broken_symlink", "invalid_utf8"])
@pytest.mark.parametrize("argv", [[], ["--check"], ["--check", "--require-complete"]])
def test_manifest_read_failure_is_incomplete_only_in_strict_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    input_failure: str, argv: list[str],
) -> None:
    """#1404: an unreadable audit scope cannot establish confirmed sharing drift."""
    manifest = tmp_path / "download.yaml"
    if input_failure == "broken_symlink":
        manifest.symlink_to(tmp_path / "missing-source.yaml")
    else:
        manifest.write_bytes(b"url: gdrive:AAAAAAAAAAAAAAAAAAAAAAAA\n\xff")
    monkeypatch.setattr(audit, "REPO", tmp_path)

    def unexpected_client():
        raise AssertionError("Manifest scope was not readable")

    monkeypatch.setattr(audit, "drive_client", unexpected_client)
    if "--require-complete" in argv:
        assert audit.main(argv) == 2
        out = capsys.readouterr().out
        assert "audit incomplete" in out and "manifest" in out
        assert "every manifest file matches" not in out
    else:
        with pytest.raises((OSError, UnicodeError)):
            audit.main(argv)


@pytest.mark.parametrize(
    ("link", "discoverable", "expected"), [(True, False, 0), (False, False, 1), (True, True, 1)],
)
def test_require_complete_distinguishes_conformance_from_confirmed_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    link: bool, discoverable: bool, expected: int,
) -> None:
    table = {"A" * 24: ("data.tar.gz", link, discoverable)}
    assert _run(monkeypatch, tmp_path, table, ["--check", "--require-complete"]) == expected
    out = capsys.readouterr().out
    assert "Checked 1 of 1 file(s)" in out and "0 unknown file(s)" in out
    assert ("every manifest file matches" in out) is (expected == 0)


@pytest.mark.parametrize("audit_exit", [0, 1, 2])
def test_deposit_recipe_requires_complete_audit_and_preserves_exit_status(
    tmp_path: Path, audit_exit: int,
) -> None:
    """Exercise the real just recipe with only its external uv boundary substituted."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    capture = tmp_path / "uv-arguments.txt"
    uv = bin_dir / "uv"
    uv.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$MGA_AUDIT_CAPTURE"\nexit "$MGA_AUDIT_EXIT"\n')
    uv.chmod(0o755)
    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ["PATH"])
    env.update(MGA_AUDIT_CAPTURE=str(capture), MGA_AUDIT_EXIT=str(audit_exit))
    result = subprocess.run(
        ["just", "--justfile", str(Path(__file__).resolve().parents[2] / "justfile"),
         "--working-directory", str(tmp_path), "deposit-sharing-checkpoint"],
        env=env, capture_output=True, text=True, check=False,
    )
    assert capture.read_text().splitlines() == [
        "run", "python", "scripts/audit_manifest_sharing.py", "--check", "--require-complete",
    ]
    assert result.returncode == audit_exit, result.stderr

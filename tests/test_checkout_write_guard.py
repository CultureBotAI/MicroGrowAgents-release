"""An opted-in pytest run must leave the checkout unchanged (#1029)."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import textwrap

import pytest
import yaml
from tests.release_tree import unless_shipped


REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """Copy the actual conftest into a tiny disposable checkout for a real pytest run."""
    root = tmp_path / "checkout"
    (root / "tests").mkdir(parents=True)
    shutil.copyfile(REPO / "tests/conftest.py", root / "tests/conftest.py")
    (root / "pytest.ini").write_text("[pytest]\n")
    (root / ".gitignore").write_text("data/\noutputs/\n.hidden/\n")
    (root / "retained.txt").write_text("original\n")
    return root


def run_probe(root: Path, source: str, *, enabled: bool = True) -> subprocess.CompletedProcess[str]:
    """Invoke the unchanged repository hook with all output and scratch outside its root."""
    (root / "tests/test_probe.py").write_text(textwrap.dedent(source))
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MGA_CHECKOUT_WRITE_GUARD"] = "1" if enabled else "0"
    env["PYTHONPATH"] = str(REPO) + os.pathsep + str(REPO / "src")
    env["PYTEST_ADDOPTS"] = ""
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(root), "-c", str(root / "pytest.ini"),
         "--basetemp", str(root.parent / "pytest-scratch"), str(root / "tests")],
        cwd=root, env=env, capture_output=True, text=True, timeout=60,
    )


@pytest.mark.parametrize("relative", ["data/ignored.txt", "outputs/result.txt", ".hidden/entry"])
def test_ignored_and_hidden_writes_fail_the_session(checkout: Path, relative: str) -> None:
    result = run_probe(checkout, f"""
        from pathlib import Path
        def test_write():
            target = Path({relative!r})
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('created')
    """)
    assert (checkout / relative).read_text() == "created"
    assert result.returncode == 1, result.stdout + result.stderr
    assert "checkout write guard" in result.stdout.lower()
    assert relative in result.stdout


def test_empty_directory_created_in_final_session_teardown_is_detected(checkout: Path) -> None:
    result = run_probe(checkout, """
        from pathlib import Path
        import pytest
        @pytest.fixture(scope='session', autouse=True)
        def finalizer():
            yield
            Path('nonexistent/provenance_manifests').mkdir(parents=True)
        def test_clean_body():
            pass
    """)
    assert (checkout / "nonexistent/provenance_manifests").is_dir()
    assert result.returncode == 1, result.stdout + result.stderr
    assert "nonexistent/provenance_manifests" in result.stdout


@pytest.mark.parametrize("operation", [
    "Path('retained.txt').write_text('mutated!\\n')",
    "Path('retained.txt').unlink()",
    "Path('created-link').symlink_to('retained.txt')",
])
def test_changes_deletions_and_symlinks_are_detected(checkout: Path, operation: str) -> None:
    result = run_probe(checkout, f"""
        from pathlib import Path
        def test_change():
            {operation}
    """)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "checkout write guard" in result.stdout.lower()


def test_content_change_is_detected_even_if_size_and_mtime_are_restored(checkout: Path) -> None:
    result = run_probe(checkout, """
        from pathlib import Path
        import os
        def test_change():
            target = Path('retained.txt')
            before = target.stat()
            target.write_text('changed!\\n')
            os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
            assert target.stat().st_size == before.st_size
    """)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "checkout write guard" in result.stdout.lower()
    assert "retained.txt" in result.stdout


def test_clean_run_and_external_test_scratch_are_allowed(checkout: Path) -> None:
    result = run_probe(checkout, """
        def test_clean(tmp_path):
            (tmp_path / 'scratch.txt').write_text('outside checkout')
    """)
    assert result.returncode == 0, result.stdout + result.stderr


def test_guard_is_explicitly_opt_in(checkout: Path) -> None:
    result = run_probe(checkout, """
        from pathlib import Path
        def test_write():
            Path('new.txt').write_text('permitted when guard is off')
    """, enabled=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (checkout / "new.txt").is_file()


def test_existing_test_failure_status_is_preserved(checkout: Path) -> None:
    result = run_probe(checkout, """
        def test_fails():
            assert False, 'deliberate fixture failure'
    """)
    assert result.returncode == 1
    assert "deliberate fixture failure" in result.stdout
    assert "checkout write guard failed" not in result.stdout.lower()


@pytest.mark.parametrize("cache", ["__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"])
def test_known_tool_cache_directories_are_exempt(checkout: Path, cache: str) -> None:
    result = run_probe(checkout, f"""
        from pathlib import Path
        def test_cache():
            cache = Path({cache!r})
            cache.mkdir()
            (cache / 'entry').write_text('cache')
    """)
    assert result.returncode == 0, result.stdout + result.stderr


def test_symlink_target_outside_root_is_never_traversed(checkout: Path) -> None:
    outside = checkout.parent / "outside"
    outside.mkdir()
    (checkout / "link").symlink_to(outside, target_is_directory=True)
    result = run_probe(checkout, """
        from pathlib import Path
        def test_external():
            Path('link/external.txt').write_text('external fixture')
    """)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (outside / "external.txt").is_file()


def test_collection_time_write_is_detected(checkout: Path) -> None:
    result = run_probe(checkout, """
        from pathlib import Path
        Path('collection-created').mkdir()
        def test_clean_body():
            pass
    """)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "added: collection-created" in result.stdout


def test_failed_test_still_reports_its_filesystem_violation(checkout: Path) -> None:
    result = run_probe(checkout, """
        from pathlib import Path
        def test_failure():
            Path('failure-output').write_text('fixture')
            assert False, 'deliberate failure with output'
    """)
    assert result.returncode == 1
    assert "deliberate failure with output" in result.stdout
    assert "added: failure-output" in result.stdout


@pytest.mark.parametrize("outcome", ["pass", "test_failure", "checkout_write"])
@unless_shipped(".github/workflows/main.yaml")
def test_real_ci_step_keeps_log_external_and_preserves_pytest_status(
    checkout: Path, outcome: str,
) -> None:
    """Execute the real nightly shell and summary with real just and pytest."""
    source = f"def test_probe():\n    assert {outcome != 'test_failure'!r}\n"
    if outcome == "checkout_write":
        source += "    from pathlib import Path\n    Path('data').mkdir()\n    Path('data/leak').write_text('fixture')\n"
    (checkout / "tests/test_probe.py").write_text(source)
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
               "--confcutdir", str(checkout), "-c", str(checkout / "pytest.ini"),
               "--basetemp", str(checkout.parent / "pytest-scratch"), str(checkout / "tests")]
    (checkout / "justfile").write_text("pytest *ARGS:\n  " + shlex.join(command) + " {{ARGS}}\n")
    steps = yaml.safe_load((REPO / ".github/workflows/main.yaml").read_text())["jobs"]["test"]["steps"]
    step = next(item for item in steps if item.get("id") == "tests")
    runner = checkout.parent / "runner-scratch"
    runner.mkdir()
    env = os.environ.copy()
    env.pop("MGA_CHECKOUT_WRITE_GUARD", None)
    env.update(step["env"])
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1", PYTEST_ADDOPTS="",
               PYTHONPATH=str(REPO) + os.pathsep + str(REPO / "src"), RUNNER_TEMP=str(runner))
    script = step["run"].replace("${{ github.event_name }}", "workflow_dispatch")
    script = script.replace("${{ github.base_ref }}", "main")
    result = subprocess.run(["bash", "-c", script], cwd=checkout, env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == int(outcome != "pass"), result.stdout + result.stderr
    log = runner / "mga-test-output.txt"
    assert log.is_file()
    assert "testcase" in (runner / "mga-junit.xml").read_text(), "the tier's time budget reads this"
    content = log.read_text()
    assert "test_probe" in content if outcome == "test_failure" else "1 passed" in content
    assert ("checkout write guard failed" in content.lower()) == (outcome == "checkout_write")
    assert not (checkout / "test-output.txt").exists()
    if outcome == "test_failure":
        summary = next(item for item in steps if item.get("id") == "summary")["run"]
        for expression, value in {
            "${{ github.sha }}": "fixture-head", "${{ github.server_url }}": "https://example.invalid",
            "${{ github.repository }}": "fixture/repository", "${{ github.run_id }}": "1",
        }.items():
            summary = summary.replace(expression, value)
        summarized = subprocess.run(["bash", "-c", summary], cwd=checkout, env=env,
                                    capture_output=True, text=True, timeout=30)
        assert summarized.returncode == 0, summarized.stdout + summarized.stderr
        assert "FAILED tests/test_probe.py::test_probe" in (checkout / "failure-summary.md").read_text()
        assert (runner / "mga-test-output-plain.txt").is_file()

"""Exercise the isolated critical-plus recipe and portable shell (#1033, #1118)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def recipe_sandbox(tmp_path: Path) -> Path:
    """Keep recipe artifacts and controlled executable boundaries in one fixture."""
    if shutil.which("just") is None:
        pytest.skip("the recipe integration test requires just")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "critical_modules.txt").write_text(
        "# synthetic critical tier\n\ntests/test_base.py\ntests/test_duplicate.py\n"
    )
    scratch = tmp_path / "scratch with spaces"
    scratch.mkdir()
    lines = (ROOT / "justfile").read_text().splitlines()
    start = next(i + 1 for i, line in enumerate(lines) if line.startswith("test-critical-plus "))
    end = next(
        (i for i in range(start, len(lines)) if lines[i] and not lines[i][0].isspace()),
        len(lines),
    )
    body = "\n".join(lines[start:end])
    # Constrain the historical unsafe absolute path to this fixture when running
    # the pre-fix recipe. The fixed recipe body is executed without modification.
    body = body.replace(
        "/tmp/mga_tier_union.txt", shlex.quote(str(scratch / "historical-union.txt"))
    )
    (tmp_path / "justfile").write_text('test-critical-plus EXTRA="":\n' + body + "\n")

    binary = tmp_path / "bin"
    binary.mkdir()
    uv = binary / "uv"
    uv.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "Path(os.environ['RECIPE_RECORD']).write_text(json.dumps(sys.argv[1:]))\n"
        "raise SystemExit(int(os.environ.get('RECIPE_EXIT', '0')))\n"
    )
    uv.chmod(0o755)
    tr = binary / "tr"
    tr.write_text(
        f"#!{sys.executable}\n"
        "import os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "barrier = os.environ.get('RECIPE_BARRIER')\n"
        "if barrier:\n"
        "    ready = Path(barrier) / os.environ['RECIPE_RUN_ID']\n"
        "    ready.touch()\n"
        "    deadline = time.monotonic() + 15\n"
        "    while len(list(Path(barrier).iterdir())) < 2:\n"
        "        if time.monotonic() >= deadline:\n"
        "            raise SystemExit('recipe barrier timed out')\n"
        "        time.sleep(0.01)\n"
        "result = subprocess.run([os.environ['RECIPE_REAL_TR'], *sys.argv[1:]], "
        "input=sys.stdin.buffer.read(), stdout=sys.stdout.buffer)\n"
        "raise SystemExit(result.returncode)\n"
    )
    tr.chmod(0o755)
    return tmp_path


def recipe_environment(root: Path, run_id: str, *, exit_code: int = 0) -> dict[str, str]:
    """Configure only fake executable output and invocation-owned temporary paths."""
    real_tr = shutil.which("tr")
    assert real_tr is not None
    return {
        **os.environ,
        "PATH": str(root / "bin") + os.pathsep + os.environ["PATH"],
        "TMPDIR": str(root / "scratch with spaces"),
        "RECIPE_RECORD": str(root / (run_id + ".json")),
        "RECIPE_RUN_ID": run_id,
        "RECIPE_REAL_TR": real_tr,
        "RECIPE_EXIT": str(exit_code),
    }


@pytest.mark.parametrize(
    "extras_input",
    [
        "tests/test_extra.py tests/test_duplicate.py",
        "tests/test_extra.py\ntests/test_duplicate.py\n",
    ],
)
@pytest.mark.parametrize("exit_code", [0, 7])
def test_recipe_deduplicates_extras_cleans_up_and_preserves_status(
    recipe_sandbox: Path, extras_input: str, exit_code: int,
) -> None:
    result = subprocess.run(
        ["just", "--justfile", str(recipe_sandbox / "justfile"), "test-critical-plus",
         extras_input],
        cwd=recipe_sandbox,
        env=recipe_environment(recipe_sandbox, "single", exit_code=exit_code),
        capture_output=True, text=True, check=False, timeout=30,
    )
    # just reports its recipe's exact nonzero exit status.
    assert result.returncode == exit_code, result.stdout + result.stderr
    assert json.loads((recipe_sandbox / "single.json").read_text()) == [
        "run", "pytest", "-q", "tests/test_base.py", "tests/test_duplicate.py", "tests/test_extra.py",
    ]
    assert list((recipe_sandbox / "scratch with spaces").iterdir()) == []


def test_empty_extras_do_not_add_empty_arguments(recipe_sandbox: Path) -> None:
    result = subprocess.run(
        ["just", "--justfile", str(recipe_sandbox / "justfile"), "test-critical-plus"],
        cwd=recipe_sandbox, env=recipe_environment(recipe_sandbox, "empty"),
        capture_output=True, text=True, check=False, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads((recipe_sandbox / "empty.json").read_text()) == [
        "run", "pytest", "-q", "tests/test_base.py", "tests/test_duplicate.py",
    ]
    assert list((recipe_sandbox / "scratch with spaces").iterdir()) == []


@pytest.mark.parametrize("final_newline", ["\n", ""])
def test_recipe_supports_system_bash_without_array_read_builtins(
    recipe_sandbox: Path, final_newline: str,
) -> None:
    """Exercise the unchanged recipe with the Bash 3.2 builtin boundary."""
    system_bash = Path("/bin/bash")
    if not system_bash.is_file():
        pytest.skip("the system-shell regression requires /bin/bash")
    (recipe_sandbox / "bin" / "bash").symlink_to(system_bash)
    (recipe_sandbox / "tests" / "critical_modules.txt").write_text(
        "# synthetic critical tier\n\ntests/test_base.py\ntests/test_duplicate.py"
        + final_newline
    )
    shell_init = recipe_sandbox / "bash-environment"
    shell_init.write_text(
        "enable -n mapfile 2>/dev/null || :\n"
        "enable -n readarray 2>/dev/null || :\n"
        'printf "%s\\n" "$BASH_VERSION" > "$RECIPE_SHELL_RECORD"\n'
    )
    environment = recipe_environment(recipe_sandbox, "portable")
    environment["BASH_ENV"] = str(shell_init)
    environment["RECIPE_SHELL_RECORD"] = str(recipe_sandbox / "shell-version.txt")
    result = subprocess.run(
        ["just", "--justfile", str(recipe_sandbox / "justfile"), "test-critical-plus",
         "tests/test_extra.py tests/test_duplicate.py"],
        cwd=recipe_sandbox, env=environment,
        capture_output=True, text=True, check=False, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (recipe_sandbox / "shell-version.txt").read_text().strip()
    assert json.loads((recipe_sandbox / "portable.json").read_text()) == [
        "run", "pytest", "-q", "tests/test_base.py", "tests/test_duplicate.py", "tests/test_extra.py",
    ]
    assert list((recipe_sandbox / "scratch with spaces").iterdir()) == []


def test_concurrent_recipes_keep_their_own_extra_modules(recipe_sandbox: Path) -> None:
    barrier = recipe_sandbox / "barrier"
    barrier.mkdir()
    processes = []
    try:
        for run_id in ("first", "second"):
            environment = recipe_environment(recipe_sandbox, run_id)
            environment["RECIPE_BARRIER"] = str(barrier)
            processes.append(subprocess.Popen(
                ["just", "--justfile", str(recipe_sandbox / "justfile"), "test-critical-plus",
                 f"tests/test_{run_id}.py"],
                cwd=recipe_sandbox, env=environment,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ))
        for process in processes:
            stdout, stderr = process.communicate(timeout=30)
            assert process.returncode == 0, stdout + stderr
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
                process.communicate()
    for run_id in ("first", "second"):
        assert json.loads((recipe_sandbox / (run_id + ".json")).read_text()) == [
            "run", "pytest", "-q", "tests/test_base.py", "tests/test_duplicate.py",
            f"tests/test_{run_id}.py",
        ]
    assert list((recipe_sandbox / "scratch with spaces").iterdir()) == []

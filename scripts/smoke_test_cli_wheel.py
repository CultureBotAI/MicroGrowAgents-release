#!/usr/bin/env python3
"""Install a wheel minimally and exercise both console scripts outside the repo (#600)."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


EXPECTED_COMMANDS = (
    "analyze",
    "compare-media",
    "download",
    "gen-media-conc",
    "kg-pathway",
    "kg-query",
    "list-skills",
    "load-data",
    "query",
    "sensitivity",
    "skill",
)


def _venv_executable(venv: Path, name: str) -> Path:
    directory = "Scripts" if os.name == "nt" else "bin"
    suffix = ".exe" if os.name == "nt" else ""
    return venv / directory / f"{name}{suffix}"


def smoke_test(wheel: Path) -> None:
    """Install *wheel* plus Click, then run each released executable from a clean cwd."""
    wheel = wheel.resolve()
    if not wheel.is_file():
        raise FileNotFoundError(wheel)

    with tempfile.TemporaryDirectory(prefix="microgrowagents-cli-wheel-") as temporary:
        root = Path(temporary)
        venv = root / "venv"
        outside_repo = root / "outside-repository"
        outside_repo.mkdir()
        subprocess.run(["uv", "venv", str(venv)], check=True)
        python = _venv_executable(venv, "python")
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--python",
                str(python),
                "--no-deps",
                "click>=8.0.0",
                str(wheel),
            ],
            check=True,
        )

        clean_env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
        for script_name in ("microgrowagents", "MicroGrowAgents"):
            command = _venv_executable(venv, script_name)
            result = subprocess.run(
                [str(command), "--help"],
                cwd=outside_repo,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            )
            for expected in EXPECTED_COMMANDS:
                if expected not in result.stdout:
                    raise AssertionError(f"{script_name} --help omitted {expected}")
            if "Name of the person to greet" in result.stdout:
                raise AssertionError(f"{script_name} exposed the template greeting")

            version = subprocess.run(
                [str(command), "--version"],
                cwd=outside_repo,
                env=clean_env,
                check=True,
                capture_output=True,
                text=True,
            )
            if "microgrowagents" not in version.stdout.lower():
                raise AssertionError(f"{script_name} --version did not identify the package")

            missing = subprocess.run(
                [str(command), "sensitivity"],
                cwd=outside_repo,
                env=clean_env,
                check=False,
                capture_output=True,
                text=True,
            )
            if missing.returncode == 0 or "QUERY or --input-file" not in missing.stderr:
                raise AssertionError(f"{script_name} accepted a missing sensitivity input")


def main() -> int:
    """Parse the wheel path and execute the smoke test."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    smoke_test(args.wheel)
    print(f"CLI wheel smoke test passed: {args.wheel.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

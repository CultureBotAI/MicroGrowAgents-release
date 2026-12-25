"""`build_provenance_manifest.py --check` must catch a stale manifest fast (#220).

WHY THIS EXISTS. `test_local_manifests_are_not_stale` already catches a forgotten rebuild,
but it lives inside a ~6-minute suite, so the failure arrives at roughly 69% of a full run.
I hit it three times in one session; each cost a whole suite re-run to learn something a
five-second command could have said.

This adds the fast path, not a replacement. The slow test stays: it asserts the same
property from inside the suite, and a preflight that a developer can forget to run is not
a substitute for a gate that blocks a merge.

READ-ONLY, and that is load-bearing rather than tidy. A checker that rebuilds what it
inspects verifies the rebuild instead of the claim — exactly how
`gap:od600_is_a_placeholder_name` was declared resolved on a rename that was
self-consistent by construction (#203). `--check` must never write.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MANIFEST_DIR = REPO / "data" / "provenance"

_NEEDS_MANIFESTS = pytest.mark.skipif(
    not (MANIFEST_DIR / "round1_manifest.yaml").exists(),
    reason="provenance manifests not built — run `just build-provenance-manifest`",
)


@pytest.fixture(scope="module")
def builder():
    """The builder script, imported ONCE.

    Loading it as a module lets the comparison be exercised directly instead of through a
    subprocess per case. That matters: the first version of this file spawned a full build
    for all nine tests and became the slowest module in the suite at 48.8 s — a speed
    regression inside the change whose whole purpose is fast staleness feedback (#220).
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "bpm", REPO / "scripts" / "build_provenance_manifest.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(builder):
    """One assembly of all three manifests, shared by every case (~4 s, once)."""
    return builder.build_all()


def _run(*args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    return subprocess.run(
        [sys.executable, "scripts/build_provenance_manifest.py", *args],
        cwd=REPO, capture_output=True, text=True, env=env,
    )


@_NEEDS_MANIFESTS
def test_check_passes_against_freshly_built_manifests() -> None:
    """Baseline, END TO END through the CLI: current manifests report agreement, exit 0.

    Kept as a subprocess because the CLI contract — flag parsing, exit code — is part of
    what a preflight promises. The remaining cases exercise the comparison directly.
    """
    result = _run("--check")
    assert result.returncode == 0, (
        f"--check failed on current manifests.\n{result.stdout}\n{result.stderr}"
    )


@_NEEDS_MANIFESTS
@pytest.mark.parametrize(
    "name", ["round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml", "campaign_index.yaml"]
)
def test_check_fails_on_a_stale_manifest(builder, built, name, tmp_path, capsys) -> None:
    """Each of the three written files must be compared, and the failure must name it.

    Parametrised over all three because comparing only the round-1 manifest would let the
    other two drift while reporting clean — the half-covered-gate failure that reads
    exactly like a fully-covered one.
    """
    work = tmp_path / "provenance"
    shutil.copytree(MANIFEST_DIR, work)
    target = work / name
    target.write_text(target.read_text() + "\nstale_marker: true\n")

    rc = builder._check_on_disk(built, work)
    out = capsys.readouterr().out

    assert rc != 0, f"--check passed despite a stale {name}"
    assert name in out, f"the failure does not name {name}"


@_NEEDS_MANIFESTS
def test_check_writes_nothing(builder, built, tmp_path, capsys) -> None:
    """--check must not modify the manifests, even when it FAILS.

    This is the property that keeps the slow suite test meaningful: a preflight that
    rebuilt would ERASE the staleness it reports, so running it would make the slow test
    pass for a reason nobody chose.
    """
    work = tmp_path / "provenance"
    shutil.copytree(MANIFEST_DIR, work)
    target = work / "round1_manifest.yaml"
    target.write_text(target.read_text() + "\nstale_marker: true\n")
    before = {p.name: p.read_bytes() for p in work.iterdir() if p.is_file()}

    assert builder._check_on_disk(built, work) != 0
    capsys.readouterr()

    after = {p.name: p.read_bytes() for p in work.iterdir() if p.is_file()}
    assert after == before, "--check rewrote the manifests it was inspecting"


@_NEEDS_MANIFESTS
def test_check_reports_absent_manifests_as_a_prerequisite(builder, built, tmp_path, capsys) -> None:
    """Nothing to compare is 'cannot check', not 'stale'.

    #226: the gap-doc checker blamed the documents when the register was simply missing —
    a confidently wrong diagnosis that sends a reader to regenerate correct files.
    """
    rc = builder._check_on_disk(built, tmp_path)
    out = capsys.readouterr().out

    assert rc != 0, "inability to check must not be reported as success"
    assert "CANNOT CHECK" in out
    assert "build-provenance-manifest" in out, "the message must name the fix"


@_NEEDS_MANIFESTS
def test_normal_build_still_writes(tmp_path) -> None:
    """--check must not break the builder's real job. End to end, deliberately."""
    result = _run("--output-dir", str(tmp_path))
    assert result.returncode == 0
    for name in ("round0_manifest.yaml", "round1_manifest.yaml", "round2_manifest.yaml", "campaign_index.yaml"):
        assert (tmp_path / name).exists(), f"{name} was not written"


@_NEEDS_MANIFESTS
def test_a_timestamp_only_difference_is_not_staleness(builder, built, tmp_path, capsys) -> None:
    """`generated_at` changes on every build and must NOT count as drift.

    Discovered by the baseline test failing: a raw byte comparison reported all three
    manifests stale every single run. A check that always fails is as useless as one that
    never does. This is the same normalisation `_content_of` applies in
    tests/test_provenance_manifest.py, so the fast preflight and the slow test agree on
    what "stale" means.
    """
    import yaml

    work = tmp_path / "provenance"
    shutil.copytree(MANIFEST_DIR, work)
    target = work / "round1_manifest.yaml"
    data = yaml.safe_load(target.read_text())
    assert "generated_at" in data, "the stamp this test is about has moved or been removed"
    data["generated_at"] = "1999-01-01T00:00:00+00:00"
    target.write_text(
        yaml.safe_dump(data, sort_keys=False, width=100, allow_unicode=True,
                       default_flow_style=False)
    )

    rc = builder._check_on_disk(built, work)
    capsys.readouterr()
    assert rc == 0, "a timestamp-only difference was reported as staleness"


@_NEEDS_MANIFESTS
def test_a_corrupt_manifest_is_reported_as_corruption_not_staleness(
    builder, built, tmp_path, capsys
) -> None:
    """Unreadable YAML must be diagnosed, not raised as a traceback (#228)."""
    work = tmp_path / "provenance"
    shutil.copytree(MANIFEST_DIR, work)
    (work / "round1_manifest.yaml").write_text("this: is: not: valid: yaml: [\n")

    rc = builder._check_on_disk(built, work)
    out = capsys.readouterr().out

    assert rc != 0
    assert "NOT VALID YAML" in out
    assert "round1_manifest.yaml" in out

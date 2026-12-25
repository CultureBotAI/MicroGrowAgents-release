"""`build_current_gaps.py --check` must catch a drifted generated document (#214).

WHY THIS EXISTS. `docs/BENCH_GAPS.md` and `docs/TECHNICAL_GAPS.md` are TRACKED and
generated, and both carry a "never edit by hand" instruction. Nothing verified that: the
manifests had `test_local_manifests_are_not_stale`, but the two committed documents — the
ones a reader actually reads — had no staleness check at all.

That gap is not theoretical. Rebasing #202 and #207 both produced merge conflicts in these
files, and taking either side left content that no builder run reproduces; only
regenerating fixed it. A hand edit, or a `build_current_gaps.py` change committed without
regenerating, would have shipped silently.

The check is deliberately READ-ONLY. Auto-regenerating during a test would make the
comparison tautological — it would verify the rebuild against itself, which is exactly how
`gap:od600_is_a_placeholder_name` came to be declared resolved on a self-consistent rename
(#203).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import build_current_gaps

REPO = Path(__file__).resolve().parents[1]
MANIFEST_DIR = REPO / "data" / "provenance"

_NEEDS_MANIFESTS = pytest.mark.skipif(
    not (MANIFEST_DIR / "round1_manifest.yaml").exists(),
    reason="provenance manifests not built — run `just build-provenance-manifest`",
)


def _run_check(*extra: str) -> subprocess.CompletedProcess:
    """Run the generator's --check mode from the repo root."""
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    return subprocess.run(
        [sys.executable, "scripts/build_current_gaps.py", "--check", *extra],
        cwd=REPO,
        capture_output=True,
        text=True,
        env=env,
    )


@_NEEDS_MANIFESTS
def test_check_passes_when_the_committed_docs_match_the_generator() -> None:
    """The baseline: a clean tree must report agreement and exit 0."""
    result = _run_check()
    assert result.returncode == 0, (
        f"--check failed on a clean tree.\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


@_NEEDS_MANIFESTS
@pytest.mark.parametrize("doc", ["docs/BENCH_GAPS.md", "docs/TECHNICAL_GAPS.md"])
def test_check_fails_on_a_hand_edit(doc: str) -> None:
    """A single edited line must fail, and the failure must NAME the file.

    Parametrised over BOTH documents on purpose. An earlier draft of the checker compared
    only the one passed via `--output`, so `TECHNICAL_GAPS.md` could drift freely while
    the check reported clean — a gate that covers half its subject reads exactly like one
    that covers all of it.
    """
    path = REPO / doc
    original = path.read_bytes()
    try:
        path.write_text(path.read_text() + "\nA line no generator would ever emit.\n")
        result = _run_check()
        assert result.returncode != 0, f"--check passed despite a hand edit to {doc}"
        assert Path(doc).name in (result.stdout + result.stderr), (
            f"the failure does not name {doc}, so a reader cannot tell which document drifted"
        )
    finally:
        path.write_bytes(original)


@_NEEDS_MANIFESTS
def test_check_does_not_rewrite_the_documents() -> None:
    """--check must be read-only, even when it FAILS.

    A checker that repairs what it inspects cannot fail twice, and would quietly convert
    "you forgot to regenerate" into "the file changed under you".
    """
    bench = REPO / "docs/BENCH_GAPS.md"
    tech = REPO / "docs/TECHNICAL_GAPS.md"
    original = bench.read_bytes()
    tech_before = tech.read_bytes()
    try:
        bench.write_text(bench.read_text() + "\ndrift\n")
        drifted = bench.read_bytes()

        result = _run_check()
        assert result.returncode != 0

        assert bench.read_bytes() == drifted, "--check rewrote the file it was inspecting"
        assert tech.read_bytes() == tech_before, "--check rewrote an unrelated document"
    finally:
        bench.write_bytes(original)


def test_normal_run_still_writes(tmp_path: Path) -> None:
    """--check must not break the generator's real job, and normal runs with --output must not touch tracked docs (#1442)."""
    manifest_dir = tmp_path / "manifests"
    manifest_dir.mkdir()
    (manifest_dir / "round0_manifest.yaml").write_text(
        "gaps:\n"
        "  - gap_id: gap:synthetic_write_test\n"
        "    status: OPEN\n"
        "    severity: MINOR\n"
        "    description: Synthetic gap to verify output routing.\n"
    )
    bench_out = tmp_path / "out" / "BENCH_GAPS.md"
    tech_out = tmp_path / "out" / "TECHNICAL_GAPS.md"
    bench_out.parent.mkdir()
    tracked_bench = (REPO / "docs/BENCH_GAPS.md").read_bytes()
    tracked_tech = (REPO / "docs/TECHNICAL_GAPS.md").read_bytes()
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    try:
        result = subprocess.run(
            [
                sys.executable,
                "scripts/build_current_gaps.py",
                "--manifest-dir",
                str(manifest_dir),
                "--output",
                str(bench_out),
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            env=env,
        )
        assert result.returncode == 0
        assert "1 open gaps" in result.stdout
        assert bench_out.is_file() and "gap:synthetic_write_test" in bench_out.read_text()
        assert tech_out.is_file() and "gap:synthetic_write_test" in tech_out.read_text()
        assert (REPO / "docs/BENCH_GAPS.md").read_bytes() == tracked_bench
        assert (REPO / "docs/TECHNICAL_GAPS.md").read_bytes() == tracked_tech
    finally:
        if (REPO / "docs/BENCH_GAPS.md").read_bytes() != tracked_bench:
            (REPO / "docs/BENCH_GAPS.md").write_bytes(tracked_bench)
        if (REPO / "docs/TECHNICAL_GAPS.md").read_bytes() != tracked_tech:
            (REPO / "docs/TECHNICAL_GAPS.md").write_bytes(tracked_tech)


def test_missing_manifests_reports_the_prerequisite_not_drift(tmp_path) -> None:
    """Absent manifests must be diagnosed as absent, not as drifted documents.

    Without a register to render, every comparison fails and the naive output blames the
    DOCUMENTS — "expected: 0 open in total" — for a missing prerequisite. That is a
    confidently wrong diagnosis, which is worse than none: it sends the reader to
    regenerate files that are correct.

    Still exits non-zero. "Cannot verify" is not "verified".
    """
    result = _run_check("--manifest-dir", str(tmp_path))

    assert result.returncode != 0, "inability to check must not be reported as success"
    out = result.stdout + result.stderr
    assert "CANNOT CHECK" in out
    assert "build-provenance-manifest" in out, "the message must name the fix"
    assert "DO NOT match" not in out, "must not report drift when it cannot compare"


def test_render_rewrites_relocated_manuscript_document_path(tmp_path: Path) -> None:
    """#598: stale local manifests must not restore the retired repo-local locator."""
    manifest_dir = tmp_path / "manifests"
    manifest_dir.mkdir()
    old_path = "docs/MANUSCRIPT_REVISIONS_FROM_AUDIT.md"
    new_path = (
        "repo-research-writer/manuscript/MicroGrowAgents_v8/"
        "MANUSCRIPT_REVISIONS_FROM_AUDIT.md"
    )
    (manifest_dir / "round0_manifest.yaml").write_text(
        "gaps:\n"
        "  - gap_id: gap:relocated_document\n"
        "    status: OPEN\n"
        "    severity: MINOR\n"
        f"    description: See {old_path}.\n"
        f"    consequence: See {old_path}.\n"
        f"    remediation: See {old_path}.\n"
    )

    rendered, _built, _warnings, _gaps = build_current_gaps._render_both(
        manifest_dir, tmp_path / "BENCH_GAPS.md"
    )
    combined = "\n".join(text for _path, text in rendered)

    assert old_path not in combined
    assert new_path in combined

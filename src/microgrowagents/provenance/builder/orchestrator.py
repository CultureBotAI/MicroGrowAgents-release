"""Campaign orchestration, deterministic serialization, and CLI implementation."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import yaml

from .contracts import SCHEMA_VERSION, validate_manifest
from microgrowagents.provenance.manifest import canonical_manifest_sha256
from microgrowagents.provenance.replay_code import (
    NOT_RESTORED_DIR,
    replay_record_is_running,
    unrestored_replay_records,
)
from microgrowagents.provenance.modality import registry_from_records
from .round0 import build_round0
from .round1 import build_round1
from .round2 import build_round2
from .runtime import (
    CAMPAIGN,
    DEFAULT_OUTPUT_DIR,
    PHASE_DESIGNS_OVER_MP_PLUS_PCT,
    PHASE_MP_PLUS_OVER_PUBLISHED_PCT,
    REPO_ROOT,
    _MISSING_ARTIFACTS,
    read_only_hash_cache,
)

_MANIFEST_NAMES = (
    "round0_manifest.yaml",
    "round1_manifest.yaml",
    "round2_manifest.yaml",
    "campaign_index.yaml",
)


def _round1_growth_phrase(round1: dict) -> str:
    """Round 1's growth wavelength as the round-1 manifest declares it (#2132, #2159).

    The manifest schema requires neither `measurement_modalities` nor a `mod:r1_od600`
    record, so a manifest without them is valid and this says which declaration is
    missing rather than raising a bare KeyError (#2191).
    """
    records = round1.get("measurement_modalities") or []
    if not any(record.get("modality_id") == "mod:r1_od600" for record in records):
        raise ValueError(
            "the round-1 manifest declares no mod:r1_od600, so the campaign index "
            "cannot quote round 1's growth wavelength (#2191)"
        )
    return registry_from_records(records).get("mod:r1_od600").describe_wavelength()


def build_campaign_index(round0: dict, round1: dict, round2: dict) -> dict[str, Any]:
    """Build the campaign-level index over the round manifests."""
    r1_growth = _round1_growth_phrase(round1)
    references = [
        {
            "manifest_id": manifest["manifest_id"],
            "path": f"data/provenance/{filename}",
            "round_id": manifest["round_id"],
            "sha256": canonical_manifest_sha256(manifest),
            "relationship": "PRECEDING_ROUND",
        }
        for manifest, filename in (
            (round0, "round0_manifest.yaml"),
            (round1, "round1_manifest.yaml"),
            (round2, "round2_manifest.yaml"),
        )
    ]

    return validate_manifest({
        "index_id": "microgrow:am1_campaign_provenance_index",
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "campaign": CAMPAIGN,
        "round_manifests": references,
        "cross_round_notes": [
            # Round 1's growth wavelength is quoted as declared, with its evidence (#2132),
            # from the round-1 manifest this index references (#2159).
            "Round 1 measured endpoint OD600, growth at "
            f"{r1_growth}; round 2 measured "
            "kinetic AUC at 740 nm on a different instrument. Raw values are NOT comparable across rounds. The near-zero "
            "rank correlation was previously attributed to this change; that attribution is now CONTESTED (claim:r2_modality_drift), because round 2 also changed the MEDIA - no designed condition matches its same-ID round-1 counterpart on even one of six factors (across IDs, four share all five non-methanol levels with a round-1 condition; #1216), so the comparison is confounded at the design level. ctrl_media alone is replicated identically and is the one cross-round comparison these data support.",
            "Round-1 Nd values are uncalibrated relative absorbance; round-2 Nd values are "
            "calibrated uM from a 15 uM dose. Only rank-based comparison is defensible.",
            "ctrl_media - the one identically-replicated cross-round anchor - is itself the "
            "MP_plus standard, an agent-driven medium design (2026-01-24) now modelled as "
            "DBTL0 (act:r0_mp_plus_design generates ent:ctrl_media_recipe; "
            "gap:dbtl0_design_step_unrepresented CLOSED, #518). It was designed for growth AND "
            f"Nd depletion, so it is a designed reference, not a naive baseline; the "
            f"+{PHASE_MP_PLUS_OVER_PUBLISHED_PCT}% robust-peak growth gain of MP_plus over "
            "published MP belongs to that DBTL0 design step, while the DBTL1/2 loop added "
            f"+{PHASE_DESIGNS_OVER_MP_PLUS_PCT}% over ctrl_media on the same estimator "
            "(#496). Both halves must be quoted on ONE metric.",
            "The 2026-02-23 round-1 label-swap correction is REFUTED (corr:r1_plate_label_swap, "
            "claim:r1_pre_correction_invalid): it compared the executed plate files with a "
            "generated pipetting protocol that the bench never used, and each current plate "
            "file is byte-identical to its 2026-02-23 archive, so round-1 results generated "
            "before that date are not invalidated by it. That establishes plate identity, not "
            "the versions of every later analysis output (#1263).",
            "Round 1 executed the v10 matrix generated 2026-01-30 (methanol bound 150 mM; "
            "ent:r1_design_matrix). Round 2 executed the 2026-01-29 matrix (methanol bound "
            "500 mM; 45 of its 69 conditions are above 150 mM), which is the "
            "design_matrix_v10.csv member of ent:r2_delivered_design_archive and is "
            "byte-identical to design_matrix_v9.csv in "
            "MP_latinhypercube_v9_maxprooptblock_long_20260127.tar.gz. Neither matrix file "
            "carries condition IDs; in each round, row k is "
            "condition MPOB_k (MPOB_001-MPOB_069), so the same MPOB_* ID names a different "
            "formulation in each round. The round-2 manifest still cites the round-1 design "
            "files as round 2's design (errata E2 in docs/DESIGN_LINEAGE_ERRATA.md, deferred "
            "to the post-submission release; #1238).",
        ],
    }, target_class="CampaignIndex")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def render_yaml(data: dict) -> str:
    """The exact text `write_yaml` would write.

    Split out so `--check` compares against what the WRITER produces rather than against
    a second serialisation that could drift from it. A checker with its own formatting is
    a checker that can disagree with the thing it verifies.
    """
    return yaml.safe_dump(
        data, sort_keys=False, width=100, allow_unicode=True, default_flow_style=False
    )


def write_yaml(data: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_yaml(data))


def _report_absent_manifests(output_dir: Path) -> int:
    """Explain an unavailable check without assembling or writing manifests."""
    print(f"  ⚠️  CANNOT CHECK — no manifests under {output_dir}. This is NOT staleness.")
    print("     There is nothing on disk to compare the build against.")
    print("     Run `just build-provenance-manifest` first.")
    return 1


def _check_on_disk(built: tuple[tuple[str, dict], ...], output_dir: Path) -> int:
    """Compare freshly built manifests against disk WITHOUT writing (#220).

    The point is speed of feedback, not new coverage:
    `test_local_manifests_are_not_stale` already asserts this, but it fails at ~69% of a
    six-minute suite. This says the same thing in seconds.

    Never writes, and that is load-bearing rather than tidy. A preflight that rebuilt
    would ERASE the staleness it is meant to report, so running it would make the slow
    test pass for a reason nobody chose — the self-verifying-rebuild trap that let
    gap:od600_is_a_placeholder_name be declared resolved (#203).
    """
    present = [name for name, _ in built if (output_dir / name).exists()]
    if not present:
        return _report_absent_manifests(output_dir)

    def _comparable(text: str) -> str:
        """Manifest text with the per-run assembly stamp removed.

        `generated_at` changes on every build, so a raw byte comparison reports EVERY
        manifest stale every time — a check that always fails is as useless as one that
        never does, and gets ignored just as fast. Dropping it is the same normalisation
        `_content_of` in tests/test_provenance_manifest.py already applies, so the fast
        preflight and the slow test agree on what "stale" means.
        """
        data = yaml.safe_load(text)
        if isinstance(data, dict):
            data.pop("generated_at", None)
        return render_yaml(data)

    stale: list[tuple[str, Optional[str], str]] = []
    unreadable: list[tuple[str, str]] = []
    for name, data in built:
        path = output_dir / name
        expected = _comparable(render_yaml(data))
        if not path.exists():
            stale.append((name, None, expected))
            continue
        try:
            actual = _comparable(path.read_text())
        except yaml.YAMLError as exc:
            # A corrupt file is not "stale", and a raw traceback says "the tool broke"
            # rather than "your manifest is unreadable". Same reasoning as #226: the
            # diagnosis has to name the real problem or it sends the reader somewhere
            # useless.
            unreadable.append((name, str(exc).splitlines()[0]))
            continue
        if actual != expected:
            stale.append((name, actual, expected))

    if unreadable:
        print(f"  ✗ {len(unreadable)} manifest(s) on disk are NOT VALID YAML:\n")
        for name, why in unreadable:
            print(f"    {name} — {why[:96]}")
        print("\n  This is corruption, not staleness. Run `just build-provenance-manifest`.")
        return 1

    if not stale:
        print(f"  {len(built)} manifest(s) on disk match the builder.")
        return 0

    print(f"  ✗ {len(stale)} manifest(s) are STALE:\n")
    for name, actual_text, expected in stale:
        if actual_text is None:
            print(f"    {name} — MISSING")
            continue
        a, e = actual_text.splitlines(), expected.splitlines()
        first = next((i for i, (x, y) in enumerate(zip(a, e)) if x != y), min(len(a), len(e)))
        print(f"    {name} — first difference at line {first + 1}")
        print(f"        on disk : {(a[first] if first < len(a) else '<end of file>')[:88]}")
        print(f"        expected: {(e[first] if first < len(e) else '<end of file>')[:88]}")
    print("\n  Run `just build-provenance-manifest` (then `just gaps`).")
    return 1


def _repin_predecessor(round2: dict[str, Any], round1: dict[str, Any]) -> None:
    """Refresh round 2's predecessor hash from the FINAL round-1 manifest.

    Must run after every mutation of round 1 and before either is written. The pin was
    once taken mid-assembly and then invalidated by a later in-place mutation of round 1
    (the since-retired gap reconciliation), so the recorded hash described a manifest
    state that never reached disk. Nothing mutates round 1 after assembly today; this
    re-pin is kept as the last step so that stays true by construction rather than by
    everyone remembering.
    """
    for entry in round2.get("derived_from_manifests") or []:
        if entry.get("relationship") == "PRECEDING_ROUND":
            entry["sha256"] = canonical_manifest_sha256(round1)


def build_all() -> tuple[tuple[str, dict], ...]:
    """Assemble all three manifests, in order, and return them as (filename, data).

    Extracted from main() so a caller can build ONCE and reuse the result. The tests for
    --check previously spawned a full builder subprocess per case, which made that module
    the slowest in the suite at 48.8 s -- a speed regression introduced by the change that
    exists to make staleness feedback fast (#220, #217).

    Shared gaps need no reconciliation step: since #219 each gap is ONE file in
    provenance/gaps/, loaded verbatim into every round that lists it, so the rounds
    cannot disagree about a shared gap's text, severity or status.
    """
    round0 = build_round0()
    round1 = build_round1(round0)
    round2 = build_round2(round1)

    _repin_predecessor(round2, round1)

    index = build_campaign_index(round0, round1, round2)
    return (
        ("round0_manifest.yaml", round0),
        ("round1_manifest.yaml", round1),
        ("round2_manifest.yaml", round2),
        ("campaign_index.yaml", index),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write manifests into (default: data/provenance)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help=(
            "compare the built manifests against what is on disk and exit 1 if they "
            "differ; writes NOTHING. Use as a fast preflight (#220)"
        ),
    )
    args = parser.parse_args()
    output_dir: Path = args.output_dir

    if args.check:
        if not any((output_dir / name).exists() for name in _MANIFEST_NAMES):
            return _report_absent_manifests(output_dir)
        with read_only_hash_cache():
            return _check_on_disk(build_all(), output_dir)

    # A replay step's write targets are not restored: the files on disk are a replay's
    # output, not the artifacts of record, and a build would hash and record them. The
    # replay runner cannot guarantee this by its exit code, since it may have been
    # killed (#2253, #2265).
    unrestored = unrestored_replay_records(REPO_ROOT)
    if unrestored:
        running = [name for name, text in unrestored.items() if replay_record_is_running(text)]
        stopped = [name for name in unrestored if name not in running]
        if running:
            print(
                f"refusing to build: a replay appears to be running ({', '.join(running)}; see "
                f"{NOT_RESTORED_DIR}). Wait for it to finish.",
                file=sys.stderr,
            )
        if stopped:
            print(
                f"refusing to build: {len(stopped)} replay step(s) are recorded as not restored "
                f"under {NOT_RESTORED_DIR} ({', '.join(stopped)}). Restore their write targets "
                "from the backups named there, then remove those files.",
                file=sys.stderr,
            )
        return 3

    built = build_all()
    round0 = dict(built)["round0_manifest.yaml"]
    round1 = dict(built)["round1_manifest.yaml"]
    round2 = dict(built)["round2_manifest.yaml"]

    for filename, data in built:
        write_yaml(data, output_dir / filename)

    for name, manifest in (("round0", round0), ("round1", round1), ("round2", round2)):
        summary = manifest["reproducibility"]
        print(
            f"{name}: {summary['total_activities']} activities, "
            f"{len(summary['deterministic_closure'])} in deterministic closure "
            f"({summary['closure_coverage_fraction']:.0%} of replayable, "
            f"pins {summary['entities_pinned']}/{summary['entities_pinnable']}), "
            f"{len(summary['boundary_activities'])} boundary, "
            f"{len(manifest['gaps'])} gaps"
        )
    if _MISSING_ARTIFACTS:
        print(
            f"\n  WARNING: {len(_MISSING_ARTIFACTS)} artifact(s) this build meant to "
            "pin are ABSENT — the closure figures above are a FLOOR computed from a "
            "partial artifact set (#467):"
        )
        for missing in sorted(set(_MISSING_ARTIFACTS)):
            print(f"    MISSING {missing}")
    print(f"written to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python
"""Verify frozen curated-input pins, or hash the separate round-2 delivery dataset.

This records cryptographic checksums of the *manuscript-critical, human-curated*
input files — the ingredient-properties dataset, its LinkML schema, the curated
reference maps, and the DOI-correction artifacts. It deliberately does **not**
hash the multi-GB generated/derived artifacts (the DuckDB knowledge base,
embeddings, bakta DB, PDF corpus) — those are large, regenerable, and not the
provenance targets here.

The manifest is a small JSON file (``input_data_manifest.json``) recording,
per file: SHA256, size, and mtime, plus a single ``combined_sha256`` fingerprint
over the whole set that can be cited in a methods section.

Curated pins are frozen: computation refuses to rewrite them. Verification only
reads files and the separately tracked availability metadata. It never re-runs
an analysis or touches ``outputs/``. The round-2 delivery dataset retains its
separate compute command.

Closes bbop-skills audit Criterion 4 (input data hashing); see
``docs/AUDIT_REPORT_BBOP_SKILLS.md``.

Usage:
    uv run python scripts/hash_input_data.py --verify   # verify current files
    uv run python scripts/hash_input_data.py --dataset round2-primary
    uv run python scripts/hash_input_data.py --manifest path/to.json --verify
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from microgrowagents.utils.checksums import (
    compute_paths_checksums,
    load_input_availability,
    verify_paths_checksums,
)
from microgrowagents.utils.distribution_availability import load_frozen_availability

# Repository root (this file lives in <root>/scripts/).
ROOT = Path(__file__).resolve().parent.parent

# Curated set of manuscript-critical input files, as globs relative to ROOT.
# Keep this list explicit and reviewable — it is the definition of "input data"
# for provenance. Add new curated inputs here as the dataset evolves.
INPUT_PATTERNS: list[str] = [
    # Primary curated dataset (+ its untouched original and the compound map).
    "data/raw/mp_medium_ingredient_properties.csv",
    "data/raw/mp_medium_ingredient_properties_original.csv",
    "data/raw/compound_mappings_strict_final.tsv",
    # LinkML schema that defines the dataset.
    "src/microgrowagents/schema/mp_medium_schema.yaml",
    # Curated reference maps consumed by the agents (small, gitignored).
    # Distribution availability is recorded separately; these patterns stay frozen.
    "data/references/*.tsv",
    "data/references/*.yaml",
    "data/references/*.txt",
    # DOI-correction curation artifacts.
    "data/corrections/*.yaml",
    "data/corrections/*.json",
]

#: Round-2 PRIMARY data — what the wet lab delivered. A different provenance class from
#: the curated set above: we did not author it, no code regenerates it, and losing it
#: ends the Nd arm. gap:r2_primary_data_no_recovery_path.
#:
#: Kept as a SEPARATE dataset rather than folded into INPUT_PATTERNS, because a single
#: combined fingerprint over both would make a change in a delivered artifact read as a
#: change in "the inputs" — two different facts with two different responses.
ROUND2_PRIMARY_PATTERNS: list[str] = [
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results/**/*",
    "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran/**/*",
    "data/experimental/round2_validation/**/*",
]

#: Files that live inside those directories but were written BY THIS REPOSITORY, not
#: received from the wet lab. Issue #93: `.measurement_type` is written into the DATA
#: directory by build_round2_replicate_statistics.py:574 so that
#: postprocess_measurement_data.py can find it later. Hashing it made this manifest's
#: `combined_sha256` — the value offered for a methods section to cite — move whenever our
#: own adapter changed, for reasons having nothing to do with the data received.
#:
#: The bar for adding an entry here is "code in this repository writes it", NOT "it looks
#: like metadata". `.source_commit` deliberately STAYS in the manifest: nothing in this
#: repo writes it, and it pins the upstream revision the 48-well copy came from, so it is
#: part of what identifies the delivery. test_no_manifest_entry_is_written_by_this_repo
#: checks this list against the actual write sites, so it cannot quietly go stale.
ROUND2_PRIMARY_EXCLUDES: list[str] = [
    "data/experimental/**/.measurement_type",
]

#: Where each group can be re-obtained. Recorded ALONGSIDE the checksums deliberately:
#: verifying bytes you cannot re-acquire tells you the copy is intact, not that the data
#: is safe, and those are easy to confuse.
#:
#: Established 2026-07-29 by reading the public repository rather than assuming. The gap
#: said round-2 primary data has no recovery path; that is half wrong and half worse.
#: Two of the three groups ARE publicly archived under CC-BY-4.0 with a CITATION.cff.
#: The arsenazo plate is not there — and that is the neodymium arm's entire primary
#: data, i.e. the one group with no recovery path is the one carrying the retracted
#: claims.
ROUND2_RECOVERY: list[dict[str, str]] = [
    {
        "name": "biolog_raw",
        "path_prefix": "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results",
        "status": "PUBLIC_REPOSITORY",
        "source_url": "https://github.com/saadnaseem/mga_experimental_data_V1/tree/main/SN1_RawReads",
        "detail": (
            "Raw Biolog PM08 reads (4 plates x 96 wells x 2 wavelengths x ~145 "
            "timepoints), published under CC-BY-4.0 with a CITATION.cff. Re-obtainable "
            "by a third party without contacting anyone."
        ),
        # The delivered README is hashed above and left byte-for-byte as delivered;
        # its errors are recorded HERE, beside the checksum, because an edit in place
        # would break the manifest and silently rewrite the collaborator's record (#683).
        "errata": (
            "README.md in this folder is the collaborator's delivered description, pinned "
            "verbatim. Two statements in it are wrong (recorded 2026-09-06, #683): "
            "(1) its column table gives PQQ in uM, but every concentration column of "
            "condition_design_outputs_merged.csv, PQQ and CoCl2 included, is in mM: the "
            "ctrl_media row carries 0.001 of each, and ctrl_media is 1 uM PQQ / 1 uM CoCl2 "
            "(docs/MP_MEDIUM_COMPARISON_REPORT.md); the PQQ column spans 6.8e-5 to 5.0e-3, "
            "i.e. the 68 nM - 5 uM design range. (2) It calls 590 nm a redox / "
            "dye-reduction read, but the Odin ran standard plates with no tetrazolium "
            "dye, so 590 nm is a plain turbidity read of cell density and the manuscript "
            "reports it as growth (docs/INSTRUMENT_ASSAY_MAP.md, resolved 2026-08-05). "
            "NOT an error: its mu_max_*_per_h columns really are a specific growth rate in "
            "1/h - the collaborator's routine (sliding 4-h log-linear regression on "
            "ln(delta abs) after Savitzky-Golay smoothing) is documented in the sibling "
            "data/experimental/round2_validation/48well/README.md, hashed in this same "
            "manifest. That is a DIFFERENT quantity from this repository's Zwietering-fit "
            "mu_max, the maximum absolute slope in OD/h (scripts/fit_kinetic_curves.py), "
            "which is why the two differ ~40x for the same wells."
        ),
    },
    {
        "name": "validation_48well",
        "path_prefix": "data/experimental/round2_validation",
        "status": "PUBLIC_REPOSITORY",
        "source_url": "https://github.com/saadnaseem/mga_experimental_data_V1/tree/main/48wellData",
        "detail": (
            "48-well orthogonal-format check. The local copy is already pinned by "
            ".source_commit 4f299a769e152561b17ab84e8fda4c72a85667c1, so the exact "
            "revision is recoverable, not merely the current one."
        ),
    },
    {
        "name": "arsenazo",
        "path_prefix": "data/experimental/plate_designs_v10_maxprooptblock_long__round2_results_asezuran",
        "status": "DELIVERY_ONLY",
        "source_url": "",
        "detail": (
            "NOT in the public repository — checked 2026-07-29, its data/ directory "
            "holds only omics_growth. master_wide_with_nd_predictions.csv exists solely "
            "as a direct delivery from the wet lab. This is the entire primary data of "
            "the neodymium arm. If the local copy is lost, the Nd results cannot be "
            "recomputed from anything, and the checksums here would confirm only that "
            "what we hold is unaltered. Depositing it is the remaining work."
        ),
    },
]

#: Round-3 PRIMARY data (dbtl2 delivery) — wet lab delivery for the ART-guided round.
#: README, well map, Biolog Odin raw reads, deep-well plate OD600 workbooks, arsenazo
#: workbook and calibration, plus operator derived files and external analysis (#1302, #1314).
ROUND3_PRIMARY_PATTERNS: list[str] = [
    "data/experimental/dbtl2/**/*",
]

ROUND3_PRIMARY_EXCLUDES: list[str] = []

ROUND3_RECOVERY: list[dict[str, str]] = [
    {
        "name": "dbtl2_delivery",
        "path_prefix": "data/experimental/dbtl2",
        "status": "DELIVERY_ONLY",
        "source_url": "",
        "detail": (
            "Delivered by collaborator via Google Drive folder dbtl2/ "
            "(folder ID withheld from public copies (#1602)). "
            "Public deposit on Zenodo deferred until submission (#83, #1314)."
        ),
    },
]


class _Dataset:
    """One named, independently-hashed set of inputs."""

    def __init__(self, patterns: list[str], manifest: Path,
                 recovery: list[dict[str, str]] | None = None,
                 excludes: list[str] | None = None) -> None:
        self.patterns = patterns
        self.manifest = manifest
        self.recovery = recovery or []
        self.excludes = excludes or []


# The manifest lives at the repo root (a tracked location) rather than under
# data/, because .gitignore excludes the whole data/ directory — and git cannot
# re-include a file whose parent directory is excluded. Keeping it at the root
# makes it committable manuscript provenance (unlike the local-only
# data/checksums.txt experimental log).
DEFAULT_MANIFEST = ROOT / "input_data_manifest.json"
AVAILABILITY = ROOT / "provenance/input_availability.json"
ROUND2_MANIFEST = ROOT / "round2_primary_data_manifest.json"
ROUND3_MANIFEST = ROOT / "round3_primary_data_manifest.json"

DATASETS: dict[str, _Dataset] = {
    "curated": _Dataset(INPUT_PATTERNS, DEFAULT_MANIFEST),
    "round2-primary": _Dataset(
        ROUND2_PRIMARY_PATTERNS, ROUND2_MANIFEST, ROUND2_RECOVERY, ROUND2_PRIMARY_EXCLUDES
    ),
    "round3-primary": _Dataset(
        ROUND3_PRIMARY_PATTERNS, ROUND3_MANIFEST, ROUND3_RECOVERY, ROUND3_PRIMARY_EXCLUDES
    ),
}


def _display(path: Path) -> str:
    """Show a path relative to the repo root when possible, else verbatim."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def _is_frozen_curated_target(path: Path) -> bool:
    """Recognize the canonical path and existing aliases before writing a manifest."""
    return (path.resolve() == DEFAULT_MANIFEST.resolve()
            or (path.exists() and DEFAULT_MANIFEST.exists()
                and path.samefile(DEFAULT_MANIFEST)))


def cmd_compute(manifest_path: Path, dataset: str = "curated") -> int:
    """Compute separate dataset checksums without replacing frozen curated pins."""
    refusal = ("Refusing to rewrite the frozen curated-input manifest. Use --verify; "
               "distribution metadata is recorded separately (#966, #1066).")
    if dataset == "curated" or _is_frozen_curated_target(manifest_path):
        print(refusal, file=sys.stderr)
        return 2
    spec = DATASETS[dataset]
    manifest = compute_paths_checksums(spec.patterns, root=ROOT, exclude=spec.excludes)
    if spec.recovery:
        # Travels WITH the checksums. Verifying bytes you cannot re-obtain tells you the
        # copy is intact, not that the data is safe.
        manifest["recovery"] = spec.recovery
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    staged: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=manifest_path.parent,
            prefix=".input-manifest-", delete=False,
        ) as stream:
            staged = Path(stream.name)
            json.dump(manifest, stream, indent=2, sort_keys=True)
        if _is_frozen_curated_target(manifest_path):
            print(refusal, file=sys.stderr)
            return 2
        # Replace the entry, never open/truncate a leaf alias introduced after
        # the identity check. Its original target therefore retains its bytes.
        os.replace(staged, manifest_path)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)

    print(f"✓ Wrote {dataset} manifest: {_display(manifest_path)}")
    print(f"  Files hashed:      {manifest['total_files']}")
    print(f"  Total size:        {manifest['total_size_bytes']:,} bytes")
    print(f"  Combined SHA256:   {manifest['combined_sha256']}")
    print(f"  Timestamp:         {manifest['timestamp']}")
    for group in spec.recovery:
        mark = "recoverable" if group["status"] == "PUBLIC_REPOSITORY" else "NO RECOVERY PATH"
        print(f"  {group['name']:<18} {mark}")
    _print_errata(spec.recovery)
    return 0


def _print_errata(recovery: list[dict[str, str]]) -> None:
    """Surface delivered-file errata wherever the checksums are reported (#683).

    An erratum that lives only inside the manifest JSON is one nobody reads; the
    review of PR #686 found no consumer printed it. Compute and verify both print it.
    """
    for group in recovery:
        if group.get("errata"):
            print(f"  ERRATA ({group['name']}): {group['errata']}")


def cmd_verify(manifest_path: Path, dataset: str = "curated") -> int:
    """Verify current files against the manifest. Returns a process exit code."""
    if not manifest_path.exists():
        print(
            f"❌ Manifest not found: {manifest_path}\n"
            "   Restore the recorded manifest from version control; do not re-pin inputs.",
            file=sys.stderr,
        )
        return 2

    with open(manifest_path) as f:
        manifest = json.load(f)

    try:
        if dataset == "curated":
            availability = load_input_availability(AVAILABILITY)
        else:
            policy = load_frozen_availability(ROOT)
            availability = {name: entry for name, entry in policy.items()
                            if name in manifest["checksums"]}
        result = verify_paths_checksums(manifest, root=ROOT, availability=availability)
    except (OSError, ValueError) as error:
        print(f"Input verification refused: {error}", file=sys.stderr)
        return 1

    print(f"Verifying {manifest['total_files']} input files against "
          f"{_display(manifest_path)} ...")
    print(f"  Verified (unchanged): {len(result['verified_files'])}")
    if result["mismatched"]:
        print(f"  ⚠️  Content changed:   {len(result['mismatched'])}")
        for p in result["mismatched"]:
            print(f"       - {p}")
    if result["missing"]:
        print(f"  ⚠️  Missing:           {len(result['missing'])}")
        for p in result["missing"]:
            print(f"       - {p}")
    for path, status in result["unavailable"].items():
        print(f"  {status['status'].upper()}: {path} — {status['reason']}")
        if status["derivative_state"]:
            print(f"       redacted derivative {status['derivative_state']}: {status['derivative_path']}")
    for state in ("unlisted", "unreadable"):
        for path in result[state]:
            print(f"  {state.upper()}: {path}")
    fingerprint = result["combined_sha256_matches"]
    if fingerprint is None:
        print("  Combined SHA256 fingerprint: not checkable (original inputs are absent or unreadable).")
    else:
        print(f"  Combined SHA256 fingerprint matches: {fingerprint}")

    if result["valid"]:
        print("✓ Distributed inputs match; approved private inputs remain unchecked."
              if result["unavailable"] else "✓ All input files match the recorded checksums.")
        _print_errata(manifest.get("recovery", []))
        return 0

    print(
        "❌ Input data integrity check FAILED — files differ from the recorded "
        "manifest, are unreadable, or are unlisted. Restore the pinned bytes; "
        "do not re-pin frozen inputs to clear this failure.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify current files against the manifest instead of writing it.",
    )
    parser.add_argument(
        "--dataset",
        choices=sorted(DATASETS),
        default="curated",
        help="Which input set to hash. 'curated' is the human-authored manuscript "
             "inputs; 'round2-primary' is the wet lab's delivered round-2 data, which "
             "no code can regenerate.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Manifest path. Defaults to the chosen dataset's own manifest.",
    )
    args = parser.parse_args(argv)
    manifest_path = args.manifest or DATASETS[args.dataset].manifest

    if args.verify:
        return cmd_verify(manifest_path, args.dataset)
    return cmd_compute(manifest_path, args.dataset)


if __name__ == "__main__":
    raise SystemExit(main())

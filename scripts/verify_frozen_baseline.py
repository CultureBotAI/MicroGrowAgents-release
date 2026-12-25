"""Compare frozen boundary artifacts against a TRACKED baseline, not the manifest.

The manifests are the wrong thing to check a frozen artifact against. They live under
gitignored ``data/`` and the builder recomputes every SHA256 from whatever file exists
at build time, so if a frozen artifact is overwritten, the next
``just build-provenance-manifest`` silently rotates the recorded hash to the
replacement. The record then agrees with the corrupted file and reports no drift.

That is not hypothetical. The round-1 ``INTERPRETATION_*.md`` reports — LLM-authored,
therefore not regenerable — were overwritten by a test run on 2026-07-26 and were only
caught because a checksum test happened to run BEFORE the next rebuild. Had the rebuild
come first, the overwrite would have been blessed.

``frozen_baseline.json`` is committed to git, so it cannot rotate silently: an
overwrite shows up as a diff in a tracked file, and a reviewer sees it. This script
compares disk against that baseline.

Run::

    just verify-frozen-baseline           # exit 1 on drift
    just verify-frozen-baseline --update  # deliberately re-baseline, then COMMIT the diff

Only re-baseline when a frozen artifact was legitimately regenerated, and say why in
the commit message. Re-baselining to make a failure go away defeats the entire point.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from microgrowagents.utils.checksums import unavailable_input_status
from microgrowagents.utils.distribution_availability import combined_frozen_availability

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE = REPO_ROOT / "frozen_baseline.json"
AVAILABILITY = REPO_ROOT / "provenance/input_availability.json"
MANIFEST_DIR = REPO_ROOT / "data" / "provenance"
ROUNDS = ("round0", "round1", "round2")


def sha256_of(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def frozen_entities_from_manifests(manifest_dir: Path) -> list[dict]:
    """Every frozen=True entity with a path, from the BUILT manifests, in round order."""
    import yaml

    found: list[dict] = []
    for rnd in ROUNDS:
        path = manifest_dir / f"{rnd}_manifest.yaml"
        if not path.exists():
            raise FileNotFoundError(
                f"{path.name} is not built — run `uv run python scripts/build_provenance_manifest.py` first"
            )
        manifest = yaml.safe_load(path.read_text())
        for e in manifest.get("entities", []):
            if e.get("frozen") and e.get("path"):
                found.append({"entity_id": e["entity_id"], "path": e["path"], "round": rnd,
                              "freeze_rationale": e.get("freeze_rationale") or ""})
    return found


def update_baseline(baseline_path: Path, manifest_dir: Path, repo_root: Path) -> dict:
    """Regenerate the baseline's entries from the built manifests (#761).

    Semantics, because a re-baseline is the one operation that can launder drift:
    * a frozen entity absent from the baseline is ADDED with its file's live sha256;
    * an entity whose file hashes differently from its recorded sha is REPLACED and
      reported loudly -- that is a deliberate re-baseline of a drifted artifact, and
      the commit that carries it must say why;
    * an entity whose file is absent on this checkout is KEPT as recorded (nothing can
      be re-hashed), or skipped if it was never recorded;
    * the metadata keys and every unchanged entry are preserved byte-for-byte.
    Returns a summary; writes the file.
    """
    from datetime import datetime, timezone

    data = json.loads(baseline_path.read_text()) if baseline_path.exists() else {
        "_purpose": "TRACKED, IMMUTABLE baseline for frozen boundary artifacts.",
        "_verify": "just verify-frozen-baseline", "entities": {},
    }
    entities: dict = data.setdefault("entities", {})
    summary: dict[str, Any] = {"added": [], "rebaselined": [], "moved": [], "kept_absent": [],
                               "skipped_absent": [], "unchanged": [], "written": False}
    for e in frozen_entities_from_manifests(manifest_dir):
        eid, file = e["entity_id"], repo_root / e["path"]
        record = {"path": e["path"], "sha256": None, "round": e["round"],
                  "freeze_rationale": e["freeze_rationale"]}
        if not file.exists():
            (summary["kept_absent"] if eid in entities else summary["skipped_absent"]).append(eid)
            continue
        record["sha256"] = sha256_of(file)
        previous = entities.get(eid)
        if previous is None:
            summary["added"].append(eid)
        elif previous.get("path") != record["path"]:
            # A moved path is a change even when the bytes match (#768): keeping the old
            # record would leave the baseline naming a path the manifest no longer does.
            summary["moved"].append((eid, previous.get("path"), record["path"]))
        elif previous.get("sha256") != record["sha256"]:
            summary["rebaselined"].append((eid, previous.get("sha256", "")[:12], record["sha256"][:12]))
        else:
            summary["unchanged"].append(eid)
            record = previous  # byte-for-byte, including any hand-edited rationale
        entities[eid] = record
    if not (summary["added"] or summary["rebaselined"] or summary["moved"]):
        # Nothing to record: writing a fresh timestamp would produce a diff with no
        # substance, which invites a commit with no reason (#768).
        return summary
    summary["written"] = True
    data["n_frozen"] = len(entities)
    data["_updated"] = (
        f"{datetime.now(timezone.utc).isoformat()} via `verify_frozen_baseline.py --update` "
        f"(+{len(summary['added'])} added, {len(summary['rebaselined'])} re-baselined, "
        f"{len(summary['moved'])} moved, "
        f"{len(summary['kept_absent'])} kept as recorded because absent here). "
        "COMMIT WITH A REASON: a silent re-baseline is indistinguishable from the "
        "corruption this file exists to catch."
    )
    baseline_path.write_text(json.dumps(data, indent=2) + "\n")
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--update", action="store_true",
        help="Regenerate the baseline's entries from the BUILT manifests: add frozen "
             "entities that were never baselined, re-hash the rest, keep entries whose "
             "files are absent here. Then COMMIT frozen_baseline.json with a reason.",
    )
    args = p.parse_args(argv)

    if args.update:
        # #761: this used to print instructions pointing at "the generator in git
        # history" and change nothing -- which is why the baseline stayed at its 42
        # original entries while the manifests grew to 54 frozen ones, and why an
        # overwrite of a frozen input went unnoticed for two weeks (#754).
        try:
            summary = update_baseline(BASELINE, MANIFEST_DIR, REPO_ROOT)
        except FileNotFoundError as exc:
            print(f"✗ {exc}")
            return 1
        print(f"  {len(summary['unchanged'])} unchanged · {len(summary['added'])} added · "
              f"{len(summary['rebaselined'])} RE-BASELINED · {len(summary['moved'])} MOVED · "
              f"{len(summary['kept_absent'])} kept as recorded (absent here) · "
              f"{len(summary['skipped_absent'])} not baselined (absent and never recorded)")
        for eid in summary["added"]:
            print(f"  ADDED        {eid}")
        for eid, old, new in summary["rebaselined"]:
            print(f"  RE-BASELINED {eid}  {old}… -> {new}…   <- a frozen artifact CHANGED; the commit must say why")
        for eid, old, new in summary["moved"]:
            print(f"  MOVED        {eid}  {old} -> {new}")
        for eid in summary["skipped_absent"]:
            print(f"  NOT BASELINED {eid} (file absent on this checkout; run --update where it exists)")
        if not summary["written"]:
            print("\n  Nothing to record; frozen_baseline.json left untouched.")
            return 0
        print("\n  Now COMMIT frozen_baseline.json with the reason. A silent re-baseline is")
        print("  indistinguishable from the corruption this file exists to catch.")
        return 0

    if not BASELINE.exists():
        print(f"✗ {BASELINE.name} not found — nothing to verify against.")
        return 1

    data = json.loads(BASELINE.read_text())
    entities = data.get("entities", {})
    drift, missing, ok = [], [], 0
    withheld = []
    try:
        availability = combined_frozen_availability(REPO_ROOT, AVAILABILITY)
    except (OSError, ValueError) as error:
        print(f"✗ Availability metadata cannot be checked: {error}")
        return 1

    for entity_id, rec in entities.items():
        rel = rec.get("path")
        if not rel:
            continue
        path = REPO_ROOT / rel
        try:
            status = unavailable_input_status(rel, rec["sha256"], REPO_ROOT, availability)
        except ValueError as error:
            print(f"✗ {error}")
            return 1
        if status:
            for derivative in status["derivative_drifted"] + status["derivative_unreadable"]:
                drift.append((entity_id, derivative, "separate availability pin"))
        if not path.exists():
            if status:
                withheld.append((entity_id, rel, status))
            else:
                missing.append((entity_id, rel))
            continue
        if sha256_of(path) != rec["sha256"]:
            drift.append((entity_id, rel, rec["sha256"]))
        else:
            ok += 1

    for entity_id, rel, expected in drift:
        print(f"  DRIFT    {entity_id}")
        print(f"           {rel}")
        print(f"           expected {expected[:16]}… — this artifact is FROZEN and should not change.")
    for entity_id, rel in missing:
        print(f"  MISSING  {entity_id}  ({rel})")
    for entity_id, rel, status in withheld:
        print(f"  {status['status'].upper()}  {entity_id}  ({rel}) — {status['reason']}")
        if status["derivative_state"]:
            print(f"           redacted derivative {status['derivative_state']}: {status['derivative_path']}")

    total = len(entities)
    print(f"\n  {ok} match · {len(drift)} DRIFTED · {len(missing)} missing · "
          f"{len(withheld)} unavailable/withheld (of {total} frozen)")

    if drift:
        print("\n  A frozen artifact changed. Do NOT re-baseline to clear this until you know")
        print("  why. If it is LLM-authored prose it cannot be regenerated — recover it from")
        print("  git history rather than accepting the replacement.")
        return 1
    if missing:
        print("\n  Missing artifacts are usually local-only files not present on this machine;")
        print("  that is not drift, but it does mean those entities went unchecked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

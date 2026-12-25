"""Render a round-2 modality sidecar with the code and registry of a given git ref.

Purpose: #2162 follow-up (after PR #2151 merged as e544cde1). The replay of
act:r2_adapt_growth_samewell failed because the regenerated sidecar
measurement_modality.yaml differs from the recorded one (31 Jul). This renders the same
sidecar with the code and registry of each ref, to find which change moved it.
Inputs: a repository root, refs, a modality id and column prefix (as
build_growth_samewell passes them), and a scratch directory. Read only: each ref's
files are read with `git show` into its own subdirectory of the scratch directory.
Output: the rendered sidecar per ref and its sha256 on stdout.
Date: 2026-12-13. --no-prefix added the same day to render mod:r2_nd (act:r2_adapt_nd).
Committed with the #2198 fix, whose findings it produced.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

FILES = (
    "scripts/build_round2_replicate_statistics.py",
    "src/microgrowagents/provenance/modality.py",
    "src/microgrowagents/schema/measurement_modalities.yaml",
)


def render(root: Path, ref: str, modality_id: str, prefix: str | None, scratch: Path) -> Path:
    """Copy the three files at `ref` into `scratch/ref` and render the sidecar there."""
    base = scratch / ref
    for rel in FILES:
        out = base / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        blob = subprocess.run(
            ["git", "-C", str(root), "show", f"{ref}:{rel}"], capture_output=True, check=True
        ).stdout
        out.write_bytes(blob)
    code = (
        "import sys, importlib.util, pathlib\n"
        f"base = pathlib.Path({str(base)!r})\n"
        "spec = importlib.util.spec_from_file_location('microgrowagents.provenance.modality', "
        "base / 'src/microgrowagents/provenance/modality.py')\n"
        "mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod\n"
        "spec.loader.exec_module(mod)\n"
        "mod.REGISTRY_PATH = base / 'src/microgrowagents/schema/measurement_modalities.yaml'\n"
        "mod._cached_registry.cache_clear()\n"
        "spec2 = importlib.util.spec_from_file_location('b', base / "
        "'scripts/build_round2_replicate_statistics.py')\n"
        "b = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(b)\n"
        "out = base / 'rendered'; out.mkdir(exist_ok=True)\n"
        f"print(b.write_modality_sidecar(out, {modality_id!r}, column_prefix={prefix!r}))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=True
    )
    return Path(done.stdout.strip().splitlines()[-1])


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("root", type=Path)
    ap.add_argument("scratch", type=Path)
    ap.add_argument("--refs", nargs="+", required=True)
    ap.add_argument("--modality", default="mod:r2_arsenazo_od600")
    ap.add_argument("--prefix", default="OD600")
    ap.add_argument("--no-prefix", action="store_true",
                    help="pass column_prefix=None, as build_nd does for mod:r2_nd")
    args = ap.parse_args()
    prefix = None if args.no_prefix else args.prefix
    for ref in args.refs:
        path = render(args.root, ref, args.modality, prefix, args.scratch)
        print(ref, hashlib.sha256(path.read_bytes()).hexdigest()[:12], path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

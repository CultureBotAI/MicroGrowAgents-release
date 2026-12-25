"""Capture an ExecutionEnvironment record from the machine this runs on.

`gap:missing_environment_capture` says replay is specified but bitwise equality is
not guaranteed, because no environment was ever recorded at run time. This closes the
measurable half: it emits a real, complete record instead of the partial ones the
manifests carried (which had no OS version, no git commit, no dirty flag, no
hardware notes).

**What this is NOT.** A record captured now describes the machine *now*. It is a
post-hoc snapshot, not a capture taken at the moment each historical analysis ran.
The project lead states the environment is unchanged from the runs, which makes this
representative — but "representative because someone says so" is weaker than
"recorded at the time", and the record says which it is. Anything captured here for
past rounds is evidence about the current machine, offered as a proxy.

Numerically relevant packages are captured specifically. numpy/scipy/sklearn version
changes are the realistic route to a replay that differs in the last decimal places,
which is why the GP-fitting steps are classed TOLERANCE_REPRODUCIBLE rather than
DETERMINISTIC.

Run::

    just capture-environment           # print the record
    just capture-environment --write   # write environment_current.json

Emit one at the START of any future analysis run so that run has a contemporaneous
record rather than a proxy.
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import uuid
import sys
from datetime import datetime  # noqa: F401  (used in the capture() signature)
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from microgrowagents.provenance.timestamps import utc_now  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = REPO_ROOT / "environment_current.json"

#: Per-run records live here. `environment_current.json` above is kept only as a
#: convenience pointer to the newest one — it is NOT the record, because a single slot
#: is what let a second run silently overwrite the first.
RECORDS_SUBDIR = Path("data") / "provenance" / "environments"


def records_dir(root: Path = REPO_ROOT) -> Path:
    return root / RECORDS_SUBDIR


def record_path(env: dict, root: Path = REPO_ROOT) -> Path:
    """One file per run, keyed by the environment id.

    The id encodes the capture instant and the commit, so records accumulate instead of
    clobbering each other. Two analyses run a month apart in different environments must
    leave two records; previously they left one, and nothing said which run it described.
    """
    return records_dir(root) / f"{env['environment_id'].split(':', 1)[1]}.json"


def write_record(env: dict, root: Path = REPO_ROOT) -> Path:
    path = record_path(env, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(env, indent=2) + "\n")
    return path


def _dirty_entries(porcelain: str) -> list[dict[str, str]]:
    """Parse `git status --porcelain` into status/path pairs.

    Previously this output was captured and then discarded to `git_dirty: true`, which
    says the commit is an incomplete description of what ran without saying HOW — the
    one thing a replayer needs in order to reconstruct it.

    Parsed by TOKEN, not by fixed column offset. `_run` strips its output, so the first
    line loses the leading space of " M path" while every later line keeps it — a
    fixed `line[3:]` therefore ate the first character of the first path only, and of
    that path only. It produced "nvironment_current.json", which still looks like a
    path and still passes a truthiness check.
    """
    entries = []
    for line in (porcelain or "").splitlines():
        if not line.strip():
            continue
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2:
            status, path = parts
            # Renames print as "old -> new"; the NEW name is what the working
            # tree holds (and what gap 4 hashes). The old name stays visible
            # by recording it beside the status rather than inside the path.
            if " -> " in path and status.startswith("R"):
                old_name, path = path.split(" -> ", 1)
                status = f"{status} (from {old_name})"
            entries.append({"status": status, "path": path})
        else:
            entries.append({"status": "??", "path": parts[0]})
    return entries

#: Diffs at or below this size are stored inline in the record; above it the
#: content hash alone pins the state (#92 gap 4). 8 KiB keeps a record with a
#: handful of dirty paths comfortably readable while covering the common case
#: (a small local edit that never got committed).
DIFF_INLINE_LIMIT = 8192


def enrich_dirty_entries(entries: list[dict], root: Path = REPO_ROOT) -> list[dict]:
    """Attach content to each dirty path (#92 gap 4).

    ``dirty_paths`` recorded names and status codes, not content — so a dirty
    tree remained un-reconstructable: we knew WHICH files differed but not
    HOW, which was the stated point of persisting the porcelain output. Each
    entry now carries:

    - ``content_sha256`` — hash of the working-tree bytes (None when the path
      is gone: deletions, or renames' old names);
    - ``diff`` — the ``git diff HEAD`` for the path when it is at most
      ``DIFF_INLINE_LIMIT`` bytes; None when oversized or when git has no
      diff to give (untracked files — the hash alone pins those).
    """
    import hashlib

    for entry in entries:
        path = root / entry["path"]
        entry["content_sha256"] = (
            hashlib.sha256(path.read_bytes()).hexdigest()
            if path.is_file()
            else None
        )
        try:
            r = subprocess.run(
                ["git", "diff", "HEAD", "--", entry["path"]],
                cwd=root, capture_output=True, text=True, timeout=30,
            )
            diff = r.stdout if r.returncode == 0 else ""
        except Exception:
            diff = ""
        entry["diff"] = diff if diff and len(diff) <= DIFF_INLINE_LIMIT else None
    return entries


# Packages whose version can move a numerical result. Not an inventory of everything
# installed — `uv.lock` is that, and it is already pinned as an entity.
NUMERIC_PACKAGES = (
    "numpy", "scipy", "pandas", "scikit-learn", "statsmodels",
    "matplotlib", "pyDOE3", "linkml-runtime",
)

# Variables that change numerical behaviour. Recorded even when unset, because
# "unset" is itself the fact a replayer needs — BLAS thread count is a common
# source of last-decimal drift.
DETERMINISM_VARS = (
    "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "PYTHONHASHSEED",
)


def _run(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or None if r.returncode == 0 else None
    except Exception:
        return None


def package_versions() -> dict[str, str]:
    """Installed versions of the numerically relevant packages."""
    import importlib.metadata as md

    out: dict[str, str] = {}
    for name in NUMERIC_PACKAGES:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            continue
    return out


def capture(now: datetime | None = None) -> dict:
    import os

    stamp = now or utc_now()
    porcelain = _run(["git", "status", "--porcelain"])
    dirty_paths = enrich_dirty_entries(_dirty_entries(porcelain))
    commit = _run(["git", "rev-parse", "HEAD"]) or "unknown"
    # The uuid tail closes #92 gap 1: two captures in the same second shared
    # an id, so the second record OVERWROTE the first — the exact clobbering
    # the per-run scheme replaced, surviving in a one-second window. The
    # timestamp prefix keeps ids sortable by capture time; the tail makes
    # every capture a distinct record regardless of clock resolution.
    env_id = (f"env:mga_run_{stamp.strftime('%Y%m%dT%H%M%SZ')}_{commit[:7]}"
              f"_{uuid.uuid4().hex[:6]}")
    cpu = _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor() or None
    return {
        "environment_id": env_id,
        "description": (
            f"Execution environment captured at {stamp.isoformat()} from the machine "
            "this analysis ran on. This record is CONTEMPORANEOUS with the run that "
            "produced it — unlike the earlier single-slot snapshot, which was taken "
            "once and reused as a post-hoc proxy for every historical analysis. "
            "Rounds 1 and 2 keep their own environment ids and that proxy status: a "
            "record taken now cannot become a record taken then, and repointing them "
            "here would turn a stated limitation into an implied fact."
        ),
        "python_version": sys.version.replace("\n", " "),
        "platform": f"{platform.system().lower()}/{platform.machine()}",
        "os_version": f"{platform.system()} {platform.release()} ({platform.version()})",
        "git_commit": _run(["git", "rev-parse", "HEAD"]),
        "git_dirty": bool(dirty_paths),
        # WHAT differed, not merely THAT something did — per path: status,
        # working-tree content hash, and the diff itself when small (#92 gap 4).
        "dirty_paths": dirty_paths,
        "lockfile_ref": "ent:uv_lock",
        "package_versions": package_versions(),
        "environment_variables": {v: os.environ.get(v, "<unset>") for v in DETERMINISM_VARS},
        "container_image": None,
        "hardware_notes": (
            f"{cpu}; {os.cpu_count()} logical CPUs. Recorded because BLAS thread count "
            "and CPU feature set can move the last decimal places of GP fits, which is "
            "why those steps are classed TOLERANCE_REPRODUCIBLE rather than DETERMINISTIC."
        ),
        "_captured_at": stamp.isoformat(),
        "_captured_by": "scripts/capture_execution_environment.py",
    }


def emit_environment_ref(output_dir: Path, pointer: Path = OUT) -> Path | None:
    """Write ``environment_ref.json`` into an analysis output directory (#92 gap 2).

    Nothing in an analysis output used to carry the ``environment_id``, so
    associating a run with its environment relied on timestamp proximity —
    exactly the inference the per-run records were built to replace. The
    analysis pipeline calls this for each output directory it creates,
    linking the output to the capture the recipe took moments earlier.

    Absent pointer → say so and write NOTHING: a fabricated or stale link
    would be worse than the honest absence (the proxy lesson this module's
    docstring already records).
    """
    if not pointer.exists():
        print(f"  no environment pointer at {pointer} — output not linked (#92)")
        return None
    env = json.loads(pointer.read_text())
    ref = {
        "environment_id": env["environment_id"],
        "_captured_at": env.get("_captured_at"),
        "record": f"data/provenance/environments/{env['environment_id'].split(':', 1)[1]}.json",
    }
    ref_path = output_dir / "environment_ref.json"
    ref_path.write_text(json.dumps(ref, indent=2) + "\n")
    return ref_path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--write", action="store_true", help=f"Write {OUT.name}")
    args = p.parse_args()

    env = capture()
    print(json.dumps(env, indent=2))
    if args.write:
        # The per-run record is the artifact of record; OUT is a convenience pointer to
        # the newest one, kept because callers and docs already reference that path.
        record = write_record(env)
        OUT.write_text(json.dumps(env, indent=2) + "\n")
        print(f"\n-> {record}", file=sys.stderr)
        print(f"-> {OUT} (pointer to the newest record)", file=sys.stderr)
    if env["git_dirty"]:
        print(
            f"\nNOTE: the working tree is dirty ({len(env['dirty_paths'])} path(s)), so "
            "`git_commit` does not fully describe the code state. The differing paths "
            "are recorded in `dirty_paths` so the difference is reconstructable rather "
            "than merely flagged.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

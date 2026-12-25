"""Replay the route's cut-acceptance rule over saved session folders; no model is called.

Purpose: show what ``gateway_runtime.certify_on_route`` (#1963) makes of sessions that
were really cut on the gateway route, before any paid canary. For each folder it runs the
registered classification and then the acceptance rule, under the tracked route as it is
on disk, and prints statuses and counts only (no prompt, answer or evidence text). With
``--tokens N`` the route is instead the tracked one with the cut accepted for the
session's model at N output tokens (how the rule was first replayed, before the tracked
route declared the setting).

Inputs:  one or more saved session folders (a coordinator's folder also replays each
         ``children/<role>`` folder as a specialist). They must lie outside the repository.
Outputs: one JSON line per session on stdout. Nothing is written: every file of each
         folder is hashed before and after, and a difference is an error (exit 1).
Serves:  issue #1963. Date: 2026-12-06.

The stored record of a specialist is not rewritten, so a coordinator whose specialist was
cut still fails here on that stored status; only a fresh run can show the whole chain.
The route used is always the tracked one (plus the setting, with ``--tokens``), not the
route stored with the session; a session whose model the tracked route does not cover is
reported as skipped. Each line says which route id classified it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/fault_round2"))
sys.path.insert(0, str(ROOT / "scripts/prereg"))

import claude_runtime  # noqa: E402
import gateway_runtime  # noqa: E402


def digests(folder: Path) -> dict[str, str]:
    """SHA-256 of every file under ``folder``."""
    return {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*")) if path.is_file()}


def replay(work: Path, tokens: int | None, *, child: bool) -> dict[str, Any]:
    """Classify one saved session by the registered rules and by the route's."""
    runtime = json.loads((work / "runtime.json").read_text())
    schema = json.loads((work / "schema.json").read_text())
    stored = json.loads((work / "record.json").read_text())
    route = gateway_runtime.tracked_route()
    if tokens is not None:
        route = {**route, gateway_runtime.CUT_SETTING: {runtime["model"]: {"output_tokens": tokens}}}
    policy = gateway_runtime.load_policy(route)
    arguments = {"role": claude_runtime.session_role(runtime["arm"], child=child),
                 "session_id": stored["session_id"], "exit_code": stored.get("exit_code")}
    registered = gateway_runtime.certify(work, runtime, schema, policy, **arguments)
    with gateway_runtime.children_certified_on_route(policy):
        found = gateway_runtime.certify_on_route(work, runtime, schema, policy, **arguments)
    return {
        "session": stored["session_id"][:8], "arm": runtime["arm"], "specialist": work.name if child else None,
        "route_id": route["id"], "route_setting": "tracked" if tokens is None else f"--tokens {tokens}",
        "stored_status": stored.get("status"), "registered_status_now": registered.get("status"),
        "status_on_route": found.get("status"), "output_cuts_accepted": found.get("output_cuts_accepted"),
        "not_accepted": found.get("output_cut_not_accepted"),
        "errors_on_route": len(found.get("trace_errors") or []),
        "answer_file": (work / "answer.json").exists(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--tokens", type=int,
                        help="accept a cut at this count for each session's model, whatever the tracked route declares")
    args = parser.parse_args()
    changed = False
    for folder in args.folders:
        folder = folder.resolve()
        if ROOT in folder.parents or folder == ROOT:
            parser.error("saved sessions are kept outside the repository")
        before = digests(folder)
        sessions = [(folder, False), *((path, True) for path in sorted(folder.glob("children/*"))
                                       if (path / "record.json").exists())]
        for work, child in sessions:
            try:
                line = replay(work, args.tokens, child=child)
            except ValueError as exc:  # the tracked route refuses the session's model
                line = {"session_folder": work.name, "skipped": str(exc)}
            print(json.dumps(line, sort_keys=True))
        if digests(folder) != before:
            changed = True
            print(f"files changed under {folder.name}", file=sys.stderr)
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(main())

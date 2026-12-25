"""Compare the gateway's names for one model: do two names lead to the same upstream copy with the same settings?

Purpose: replies of claude-sonnet-4-5 on the pilot's route are now and then stopped at 1,024 output tokens (#1963).
         The gateway lists further names for the model. Before a paid session is spent on one of them, this asks the
         gateway's model-information listing what each name is routed to and whether its settings differ from the
         reference name's. It makes NO model call: it reads metadata only.
Inputs:  MGA_GATEWAY_BASE_URL and MGA_GATEWAY_TOKEN in the environment (the token is never printed).
         --reference NAME (default claude-sonnet-4-5); --match TERM selects the names to compare (default: the
         reference name).
Outputs: one JSON line per matching name: the upstream model, its location, whether every routing setting equals the
         reference's, and the names (not the values) of the settings that differ. Values are printed only for the
         upstream model and the location; project names, deployment ids and credentials are not printed.
Serves:  issue #1963. Date: 2026-12-06.
Usage:   uv run python scripts/adhoc/compare_gateway_model_names_20261206.py [--match sonnet-4-5]
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from typing import Any

PATHS = ("/model/info", "/v1/model/info")
LOCATION_KEYS = ("vertex_location", "aws_region_name")


def listing() -> list[dict[str, Any]]:
    """The gateway's model-information listing."""
    address = os.environ.get("MGA_GATEWAY_BASE_URL", "").strip().rstrip("/")
    key = os.environ.get("MGA_GATEWAY_TOKEN")
    if not address.startswith("https://") or not key:
        raise SystemExit("MGA_GATEWAY_BASE_URL (https) and MGA_GATEWAY_TOKEN must be set")
    errors = []
    for path in PATHS:
        request = urllib.request.Request(address + path, headers={"Authorization": f"Bearer {key}"})  # noqa: S310 - https address from the environment
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:  # noqa: S310
                rows: list[dict[str, Any]] = json.loads(reply.read().decode("utf-8")).get("data", [])
                return rows
        except (OSError, ValueError) as error:
            errors.append(f"{path}: {type(error).__name__}")
    raise SystemExit("no listing answered: " + "; ".join(errors))


def main() -> int:
    """Print how each matching name is routed, against the reference name."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--reference", default="claude-sonnet-4-5")
    parser.add_argument("--match")
    args = parser.parse_args()
    term = (args.match or args.reference).lower()
    entries: dict[str, list[dict[str, Any]]] = {}
    for item in listing():
        entries.setdefault(str(item.get("model_name", "")), []).append(item.get("litellm_params") or {})
    if len(entries.get(args.reference, [])) != 1:
        raise SystemExit(f"{args.reference}: {len(entries.get(args.reference, []))} entries in the listing, not one")
    reference = entries[args.reference][0]
    for name in sorted(entries):
        if term not in name.lower():
            continue
        for params in entries[name]:
            differing = sorted(key for key in set(params) | set(reference) if params.get(key) != reference.get(key))
            print(json.dumps({
                "name": name,
                "entries_for_name": len(entries[name]),
                "upstream": params.get("model"),
                "location": next((params[key] for key in LOCATION_KEYS if key in params), None),
                "settings_equal_reference": not differing,
                "settings_that_differ": differing,
            }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

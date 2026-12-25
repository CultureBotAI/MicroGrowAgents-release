"""List the prices the institutional model gateway publishes for the models a second fault round might use.

Purpose: the owner decided (2026-12-05) to pursue a second fault round and to include Sonnet 4.5 through the gateway.
         Its cost needs prices; the first round's Codex records hold tokens but no cost. This script asks the gateway's
         LiteLLM model-information listing what it charges. It makes NO model call: it reads metadata only.
Inputs:  MGA_GATEWAY_TOKEN in the environment (never printed). --match terms select models by id (default: sonnet-4-5,
         opus, fable, gpt-6, gpt-5.6).
Outputs: one JSON line per matching model: id, the upstream model, and every *cost* field the listing carries;
         --output FILE also saves the list. Exit 1 if the listing has no cost fields at all.
Serves:  the second-round revision (proposal outside the repository). Date: 2026-12-05.
Route:   since 2026-12-05 (#1962) the gateway's address and key come from MGA_GATEWAY_BASE_URL and
         MGA_GATEWAY_TOKEN; the runs recorded on 2026-12-05 used a fixed address and another key variable.
Usage:   uv run python scripts/adhoc/list_gateway_model_prices_20261205.py [--output FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from pathlib import Path

def gateway_address() -> str:
    """The gateway's address, from the environment."""
    address = os.environ.get("MGA_GATEWAY_BASE_URL", "").strip().rstrip("/")
    if not address.startswith("https://"):
        raise SystemExit("MGA_GATEWAY_BASE_URL is not set to an https address")
    return address
PATHS = ("/model/info", "/v1/model/info")
DEFAULT_MATCH = ("sonnet-4-5", "opus", "fable", "gpt-6", "gpt-5.6")


def fetch(path: str, key: str) -> dict:
    """GET one listing path and parse it as JSON."""
    request = urllib.request.Request(gateway_address() + path, headers={"Authorization": f"Bearer {key}"})  # noqa: S310 - https address from the environment
    with urllib.request.urlopen(request, timeout=60) as reply:  # noqa: S310
        return json.loads(reply.read().decode("utf-8"))


def main() -> int:
    """Print the cost fields of the matching models."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--match", nargs="*", default=list(DEFAULT_MATCH))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    key = os.environ.get("MGA_GATEWAY_TOKEN")
    if not key:
        raise SystemExit("MGA_GATEWAY_TOKEN is not set")
    listing, used, errors = None, None, []
    for path in PATHS:
        try:
            listing, used = fetch(path, key), path
            break
        except (OSError, ValueError) as error:
            errors.append(f"{path}: {type(error).__name__}: {error}")
    if listing is None:
        raise SystemExit("no listing answered: " + "; ".join(errors))
    rows = []
    for item in listing.get("data", []):
        name = str(item.get("model_name", ""))
        if not any(term in name.lower() for term in args.match):
            continue
        info = item.get("model_info") or {}
        params = item.get("litellm_params") or {}
        costs = {k: v for k, v in {**params, **info}.items() if "cost" in k.lower() and v not in (None, 0, 0.0)}
        rows.append({"id": name, "upstream": params.get("model"), "costs": costs})
    for row in rows:
        print(json.dumps(row))
    print(json.dumps({"listing": used, "models_in_listing": len(listing.get("data", [])), "matched": len(rows),
                      "matched_with_cost": sum(bool(row["costs"]) for row in rows)}))
    if args.output:
        args.output.write_text(json.dumps({"listing": used, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    return 0 if any(row["costs"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())

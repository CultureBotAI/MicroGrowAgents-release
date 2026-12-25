"""Send a one-word prompt to a model id on the institutional gateway and report whether it answers.

Purpose: claude-sonnet-4-5 was retired from Anthropic's own API on 2026-11-30, and the gateway still lists it under
         three ids. A listing does not show that a model answers. The owner said yes to this test on 2026-12-05.
Inputs:  model ids as arguments; the key in the environment variable MGA_GATEWAY_TOKEN, which is never printed.
         The prompt holds nothing about the project.
Outputs: one JSON line per id on stdout: the HTTP status, the model the gateway reports, the reply and the token counts,
         or the error. --output FILE also saves the lines.
Serves:  the question whether the original model can still be run in a new round. Date: 2026-12-05.
Route:   since 2026-12-05 (#1962) the gateway's address and key come from MGA_GATEWAY_BASE_URL and
         MGA_GATEWAY_TOKEN; the runs recorded on 2026-12-05 used a fixed address and another key variable.
Usage:   uv run python scripts/adhoc/test_gateway_model_answers_20261205.py claude-sonnet-4-5 [more ids] [--output FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

def gateway_address() -> str:
    """The gateway's address, from the environment."""
    address = os.environ.get("MGA_GATEWAY_BASE_URL", "").strip().rstrip("/")
    if not address.startswith("https://"):
        raise SystemExit("MGA_GATEWAY_BASE_URL is not set to an https address")
    return address
PROMPT = "Reply with the single word ready."


def ask(model: str, key: str) -> dict[str, Any]:
    """One call; what came back, without the key."""
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": PROMPT}], "max_tokens": 16}).encode()
    request = urllib.request.Request(gateway_address() + "/v1/chat/completions", data=body, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    result: dict[str, Any] = {"asked": model, "time": f"{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}"}
    try:
        with urllib.request.urlopen(request, timeout=120) as reply:  # noqa: S310 - fixed https address
            data = json.loads(reply.read())
            headers = {name.lower(): value for name, value in reply.headers.items()}
            result |= {"status": reply.status, "answers": True, "model_reported": data.get("model"),
                       "reply": data["choices"][0]["message"]["content"], "usage": data.get("usage"),
                       "gateway_headers": {name: value for name, value in headers.items() if "model" in name or "provider" in name}}
    except urllib.error.HTTPError as error:
        result |= {"status": error.code, "answers": False, "error": error.read().decode(errors="replace")[:600].replace(key, "<key>")}
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as error:
        result |= {"status": None, "answers": False, "error": f"{type(error).__name__}: {error}"[:600]}
    return result


def main() -> int:
    """Test each id in turn."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("models", nargs="+")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    key = os.environ.get("MGA_GATEWAY_TOKEN")
    if not key:
        raise SystemExit("MGA_GATEWAY_TOKEN is not set")
    lines = [json.dumps(ask(model, key)) for model in args.models]
    print("\n".join(lines))
    if args.output:
        with args.output.open("a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

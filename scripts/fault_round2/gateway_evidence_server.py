"""The registered Claude evidence server, with specialists launched on the gateway route (#1962).

Every tool, the corpus boundary, the shared call budget, the receipts and the delegation
checks are those of ``scripts/prereg/claude_evidence_server.py``, used by import. That
server starts a specialist with ``run_claude_program.run_model``, which requires the
subscription login. Here that one function is replaced by the gateway route's
``run_model``, and only when an L3 coordinator delegates: the server of an L2 session or
of a specialist starts and serves exactly as the registered one does, without importing
the launcher.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import codex_evidence_server  # noqa: E402
from claude_evidence_server import DELEGATE, ClaudeEvidence  # noqa: E402


class GatewayEvidence(ClaudeEvidence):
    """The registered transport; a delegated specialist is a gateway-route session."""

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Point the registered delegation at the gateway launcher, then run it unchanged."""
        if name == DELEGATE[0] and self.config["arm"] == "L3":
            import gateway_runtime
            import run_claude_program

            run_claude_program.run_model = gateway_runtime.run_model  # type: ignore[assignment]
        return super().call(name, args)


def main() -> int:
    """Serve the reused JSON-RPC loop with the gateway transport."""
    codex_evidence_server.CodexEvidence = GatewayEvidence  # type: ignore[misc]
    return codex_evidence_server.main()


if __name__ == "__main__":
    raise SystemExit(main())

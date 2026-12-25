"""Closed evidence MCP transport for the Claude cohorts, with host-mediated L3 roles.

The unchanged ``EvidenceTools`` corpus boundary, budget file and receipts, and the
unchanged JSON-RPC loop, are reused from ``codex_evidence_server`` by import. Only two
things differ, as registered in ``claude_runtime_policy_v1.json``: the delegate tool
description names Claude Code instead of Codex, and a specialist is a fresh
same-model ``claude -p`` L2 session with a host-assigned session id.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import codex_evidence_server
from codex_evidence_server import DELEGATE as CODEX_DELEGATE
from codex_evidence_server import ROLES, CodexEvidence

DELEGATE = (
    CODEX_DELEGATE[0],
    CODEX_DELEGATE[1].replace("Codex", "Claude Code"),
    CODEX_DELEGATE[2],
)
CHILD_SCHEMA = {
    "type": "object",
    "properties": {
        "report": {"type": "string"},
        "sources": {"type": "array", "items": {"type": "string"}},
        "uncertainties": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["report", "sources", "uncertainties"],
    "additionalProperties": False,
}


class ClaudeEvidence(CodexEvidence):
    """The Codex transport with the Claude delegate text and child launch."""

    @property
    def definitions(self) -> list[tuple[str, str, dict[str, Any]]]:
        """Only the L3 coordinator sees the registered specialist launcher."""
        tools = [tool for tool in super().definitions if tool[0] != DELEGATE[0]]
        return tools + ([DELEGATE] if self.config["arm"] == "L3" else [])

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Reject extra roles and premature audit before any child model launch."""
        if name != "delegate_specialist":
            return super().call(name, args)
        if self.config["arm"] != "L3":
            raise ValueError("delegation requires the L3 coordinator")
        if set(args) != {"role", "task"} or args["role"] not in ROLES:
            raise ValueError("unregistered specialist role")
        if not isinstance(args["task"], str) or not 1 <= len(args["task"]) <= 30000:
            raise ValueError("specialist task outside registered bounds")
        role = args["role"]
        if role == "audit-specialist":
            for other in ROLES[:2]:
                record_path = self.work / "children" / other / "record.json"
                if (
                    not record_path.exists()
                    or json.loads(record_path.read_text())["status"] != "VALID"
                ):
                    raise ValueError(
                        "evidence and genome specialists must have completed successfully"
                    )
        child = self.work / "children" / role
        child.mkdir(parents=True, exist_ok=False)
        if time.time() >= self.config["deadline"]:
            raise ValueError("shared session deadline exhausted")
        from run_claude_program import run_model

        agents = json.loads(Path(self.config["agents_path"]).read_text())
        root_task = Path(self.config["root_input"]).read_text()
        system = Path(self.config["base_system"]).read_text() + "\n" + agents[role]["prompt"]
        prompt = root_task + "\n\nCoordinator delegation:\n" + args["task"]
        record = run_model(
            child,
            {**self.config, "work": str(child), "arm": "L2"},
            prompt,
            system,
            CHILD_SCHEMA,
            child=True,
        )
        return {
            "role": role,
            "thread_id": record.get("session_id"),
            "status": record["status"],
            "answer": json.loads((child / "answer.json").read_text())
            if record["status"] == "VALID"
            else None,
            "trace_errors": record.get("trace_errors", []),
        }


def main() -> int:
    """Serve the reused JSON-RPC loop with the Claude transport."""
    codex_evidence_server.CodexEvidence = ClaudeEvidence  # type: ignore[misc]
    return codex_evidence_server.main()


if __name__ == "__main__":
    raise SystemExit(main())

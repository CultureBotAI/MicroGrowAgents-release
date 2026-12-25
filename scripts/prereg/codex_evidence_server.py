"""Closed evidence MCP transport with three explicitly prospective Codex roles."""

from __future__ import annotations

import argparse
import json
import sys
import time
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from codex_runtime import value_hash
from evidence_server import EvidenceTools, _schema

ROLES = ("evidence-specialist", "genome-specialist", "audit-specialist")
DELEGATE = (
    "delegate_specialist",
    "Run one fresh Codex session for a registered role, once each. Evidence and genome must finish before audit. Pass the audit role your draft. Children cannot delegate; all sessions share 24 evidence calls.",
    _schema(
        {
            "role": {"type": "string", "enum": list(ROLES)},
            "task": {"type": "string", "minLength": 1, "maxLength": 30000},
        },
        ["role", "task"],
    ),
)


class CodexEvidence(EvidenceTools):
    """Reuse the immutable corpus boundary without inheriting historical CLI hooks."""

    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.work = Path(config["work"])
        super().__init__(
            Path(config["bundle"]),
            max_calls=config["max_calls"],
            budget_path=Path(config["budget_path"]),
            historical=config["historical"],
            allow_drift=config["allow_drift"],
            generated_dir=self.work / "generated",
        )

    @property
    def definitions(self) -> list[tuple[str, str, dict[str, Any]]]:
        """Only the L3 coordinator sees the registered specialist launcher."""
        return super().definitions + ([DELEGATE] if self.config["arm"] == "L3" else [])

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
        from run_codex_program import run_model

        agents = json.loads(Path(self.config["agents_path"]).read_text())
        root_task = Path(self.config["root_input"]).read_text()
        system = Path(self.config["base_system"]).read_text() + "\n" + agents[role]["prompt"]
        prompt = root_task + "\n\nCoordinator delegation:\n" + args["task"]
        schema = {
            "type": "object",
            "properties": {
                "report": {"type": "string"},
                "sources": {"type": "array", "items": {"type": "string"}},
                "uncertainties": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["report", "sources", "uncertainties"],
            "additionalProperties": False,
        }
        record = run_model(
            child,
            {**self.config, "work": str(child), "arm": "L2"},
            prompt,
            system,
            schema,
            child=True,
        )
        return {
            "role": role,
            "thread_id": record.get("thread_id"),
            "status": record["status"],
            "answer": json.loads((child / "answer.json").read_text())
            if record["status"] == "VALID"
            else None,
            "trace_errors": record.get("trace_errors", []),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    tools = CodexEvidence(config)
    log = Path(config["work"]) / "server_tool_calls.jsonl"
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        method = request.get("method")
        if method == "initialize":
            result: dict[str, Any] = {
                "protocolVersion": request.get("params", {}).get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mga-codex-evidence", "version": "2.0.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {
                "tools": [
                    {
                        "name": name,
                        "description": description,
                        "inputSchema": schema,
                        "annotations": {
                            "readOnlyHint": name
                            not in {"delegate_specialist", "interpret_experimental_results"},
                            "destructiveHint": False,
                            "openWorldHint": name == "delegate_specialist",
                        },
                    }
                    for name, description, schema in tools.definitions
                ]
            }
        elif method == "tools/call":
            params = request.get("params", {})
            failed = False
            try:
                with redirect_stdout(sys.stderr):
                    value = tools.call(params.get("name"), params.get("arguments", {}))
            except (ValueError, OSError, KeyError) as exc:
                value, failed = {"status": "ERROR", "reason": str(exc)}, True
            result = {
                "content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}],
                "isError": failed,
            }
            with log.open("a") as stream:
                stream.write(
                    json.dumps(
                        {
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "rpc_id": request["id"],
                            "tool": params.get("name"),
                            "failed": failed,
                            "input_sha256": value_hash(params.get("arguments", {})),
                            "output_sha256": value_hash(value),
                        }
                    )
                    + "\n"
                )
        else:
            print(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": request["id"],
                        "error": {"code": -32601, "message": "Method not found"},
                    }
                ),
                flush=True,
            )
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

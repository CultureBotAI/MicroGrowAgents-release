"""A tool arm cannot query host files or undeclared evidence (#728)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from microgrowagents.analysis.agentic_evidence import freeze_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
from evidence_server import EvidenceTools  # noqa: E402


def bundle(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("compound,value\nPQQ,1\nMethanol,2\n")
    target = tmp_path / "evidence"
    freeze_files({"table.csv": source}, target)
    return target


def test_query_uses_only_manifest_members_and_plain_text_matching(tmp_path):
    tools = EvidenceTools(bundle(tmp_path), max_calls=5)
    result = tools.call("query_database", {"table": "table.csv", "term": "PQQ"})
    assert result["rows"] == [{"compound": "PQQ", "value": "1"}]
    with pytest.raises(ValueError, match="registered"):
        tools.call("read_evidence", {"file": "../../source.csv"})
    assert (
        tools.call("query_database", {"table": "table.csv", "term": "read_csv('/etc/passwd')"})[
            "rows"
        ]
        == []
    )
    with pytest.raises(ValueError, match="limit"):
        tools.call("query_database", {"table": "table.csv", "limit": -1})


def test_call_budget_is_enforced_before_processing_another_request(tmp_path):
    tools = EvidenceTools(bundle(tmp_path), max_calls=1)
    tools.call("list_evidence", {})
    with pytest.raises(ValueError, match="budget"):
        tools.call("read_evidence", {"file": "table.csv"})


def test_separate_delegate_servers_share_one_session_budget(tmp_path):
    directory = bundle(tmp_path)
    budget = tmp_path / "budget.txt"
    parent = EvidenceTools(directory, max_calls=1, budget_path=budget)
    child = EvidenceTools(directory, max_calls=1, budget_path=budget)
    parent.call("list_evidence", {})
    with pytest.raises(ValueError, match="budget"):
        child.call("read_evidence", {"file": "table.csv"})


def test_stdio_handshake_and_query_emit_valid_jsonrpc_without_log_noise(tmp_path):
    directory = bundle(tmp_path)
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "query_database",
                "arguments": {"table": "table.csv", "term": "PQQ"},
            },
        },
    ]
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/prereg/evidence_server.py"),
            "--bundle",
            str(directory),
            "--log",
            str(tmp_path / "server.jsonl"),
        ],
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    responses = [json.loads(line) for line in result.stdout.splitlines()]
    assert [r["id"] for r in responses] == [1, 2, 3]
    assert responses[0]["result"]["protocolVersion"] == "2024-11-05"
    assert json.loads(responses[2]["result"]["content"][0]["text"])["rows"][0]["compound"] == "PQQ"
    log = json.loads((tmp_path / "server.jsonl").read_text())
    assert log["rpc_id"] == 3 and len(log["output_sha256"]) == 64


def test_historical_embedding_tool_computes_from_registered_index(tmp_path):
    import numpy as np

    source = tmp_path / "index.npz"
    np.savez(
        source,
        embeddings=np.array([[1.0, 0.0], [0.8, 0.6]], dtype=np.float32),
        node_ids=np.array(["CHEBI:1", "CHEBI:2"]),
    )
    target = tmp_path / "historical"
    freeze_files({"index.npz": source}, target)
    tools = EvidenceTools(target, historical=True)
    result = tools.call("find_alternates", {"term": "CHEBI:1"})
    assert result["rows"][0]["neighbor_id"] == "CHEBI:2"
    assert result["rows"][0]["cosine_similarity"] == pytest.approx(0.8)


def test_historical_interpretation_tool_cannot_read_outside_registered_inputs(tmp_path):
    directory = bundle(tmp_path)
    tools = EvidenceTools(directory, historical=True, generated_dir=tmp_path / "generated")
    with pytest.raises(ValueError, match="registered"):
        tools.call("interpret_experimental_results", {"analysis_dir": "../../"})


def test_historical_interpretation_preserves_the_actual_skill_summary(tmp_path):
    source = tmp_path / "statistics.tsv"
    source.write_text(
        "Condition_ID\tmax_OD600_norm\tTotal_Phosphate_mM_first\t(NH4)2SO4_mM_first\tSuccinate_mM_first\tMethanol_mM_first\nfixture\t0.5\t1\t2\t3\t4\n"
    )
    directory = tmp_path / "historical"
    freeze_files({"analysis/fixture_replicate_statistics.tsv": source}, directory)
    tool = EvidenceTools(directory, historical=True, generated_dir=tmp_path / "generated")
    value = tool.call("interpret_experimental_results", {"analysis_dir": "analysis"})
    assert value["result"]["summary"]["n_conditions"] == 1
    assert len(value["artifacts"]) == 3

"""Agent smoke test: every agent must construct, and the methods that skills /
callers invoke on agents must exist with a signature that accepts the call.

Motivation: the subagent-API bugs (see docs/KNOWN_BUGS_subagent_api_mismatch.md)
were calls to agent methods that don't exist, or that reject their arguments —
all swallowed by a broad ``try/except`` in the skills, so a *described capability*
silently returned ``'unknown'`` and had never actually run. mypy catches these
statically; this is the runtime guard so a renamed/removed agent method (or a
capability that never runs) can't slip through to submission again.

Three layers:
  1. every agent constructs (needs the DuckDB knowledge base; skips without it);
  2. the capability methods callers rely on exist on each agent (no data needed);
  3. the described-capability calls bind against those methods' signatures
     (catches missing/renamed kwargs like the earlier ``query`` / ``tool`` bugs).

Layers 2–3 are pure introspection and run in CI. To add coverage, extend
``CAPABILITY_METHODS`` / ``CAPABILITY_CALLS`` with the calls a new skill makes.

Run: ``uv run pytest tests/test_agent_smoke.py -v``
"""
from __future__ import annotations

import importlib
import inspect
import pkgutil
from pathlib import Path

import pytest

import microgrowagents.agents as agents_pkg
from microgrowagents.agents.base_agent import BaseAgent
from tests.conftest import database_skip_reason

DB = Path(__file__).resolve().parents[1] / "data/processed/microgrow.duckdb"
DB_SKIP_REASON = database_skip_reason(
    DB, ("kg_nodes", "kg_edges", "media", "ingredients", "genome_metadata", "genome_annotations")
)


def _discover_agents() -> dict[str, type]:
    """All concrete BaseAgent subclasses, keyed by class name."""
    found: dict[str, type] = {}
    for m in pkgutil.walk_packages(agents_pkg.__path__, "microgrowagents.agents."):
        try:
            mod = importlib.import_module(m.name)
        except Exception:
            continue
        for name, obj in inspect.getmembers(mod, inspect.isclass):
            if issubclass(obj, BaseAgent) and obj is not BaseAgent and obj.__module__ == m.name:
                found[obj.__name__] = obj
    return found


AGENTS = _discover_agents()


def test_agents_were_discovered():
    # Guard against the discovery walk silently finding nothing.
    assert len(AGENTS) >= 20, f"only discovered {len(AGENTS)} agents"


# --------------------------------------------------------------------------- #
# Layer 1: every agent constructs (needs the DB)
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(DB_SKIP_REASON is not None, reason=DB_SKIP_REASON or "database available")
@pytest.mark.parametrize("name", sorted(AGENTS))
def test_agent_constructs(name, tmp_path, monkeypatch):
    # #983: only the explicit input database may come from the checkout.
    monkeypatch.chdir(tmp_path)
    cls = AGENTS[name]
    params = inspect.signature(cls.__init__).parameters
    kwargs: dict = {}
    if "csv_path" in params:
        csv = tmp_path / "in.csv"
        csv.write_text("id,name\n")
        kwargs["csv_path"] = csv
    if "db_path" in params:
        kwargs["db_path"] = DB
    if "embedding_path" in params:
        # #995: constructor coverage needs a real index, not a downloaded cache.
        import numpy as np

        embedding = tmp_path / "embeddings.npz"
        np.savez_compressed(
            embedding, node_ids=np.array(["CHEBI:1", "CHEBI:2"]),
            embeddings=np.array([[1.0, 0.0], [0.0, 1.0]]),
        )
        kwargs["embedding_path"] = embedding
    cls(**kwargs)  # must not raise


# --------------------------------------------------------------------------- #
# Layer 2: capability methods callers rely on must exist (no DB)
# --------------------------------------------------------------------------- #
# Methods that skills / orchestrating agents invoke on each agent. If one is
# renamed or removed, the described capability silently breaks — this pins the
# contract. (Only *existing, correct* methods belong here; blocked/not-yet-real
# ones are tracked in NEXT_TASKS.md, not asserted.)
CAPABILITY_METHODS: dict[str, list[str]] = {
    "GenomeFunctionAgent": [
        "find_enzymes", "detect_auxotrophies", "find_transporters",
        "find_cofactor_requirements", "check_pathway_completeness",
    ],
    "GrowthCodonAgent": [
        "predict_growth_cub", "predict_growth_fba", "predict_growth_hybrid",
    ],
    "GEMsemblerAgent": ["predict_growth", "detect_auxotrophies", "reconstruct_model"],
    "GapMindAgent": ["analyze_amino_acid_pathways"],
    "TransporterAgent": [
        "find_transporters", "annotate_transporters", "predict_transport_requirements",
    ],
    "MediaMatchAgent": ["run"],
    "ChemistryAgent": ["run"],
    "LiteratureAgent": ["run"],
}


@pytest.mark.parametrize(
    "name,method",
    [(a, m) for a, ms in CAPABILITY_METHODS.items() for m in ms],
)
def test_agent_has_capability_method(name, method):
    assert name in AGENTS, f"agent {name} not discovered"
    fn = getattr(AGENTS[name], method, None)
    assert callable(fn), (
        f"{name}.{method}() is missing but a caller relies on it — a described "
        f"capability would silently fail (see docs/KNOWN_BUGS_subagent_api_mismatch.md)"
    )


@pytest.mark.parametrize("name", sorted(AGENTS))
def test_every_agent_exposes_run(name):
    # BaseAgent contract: every agent has a callable run() entry point.
    assert callable(getattr(AGENTS[name], "run", None)), f"{name}.run() missing"


# --------------------------------------------------------------------------- #
# Layer 3: described-capability calls bind against the real signatures (no DB)
# --------------------------------------------------------------------------- #
# (agent, method, kwargs the caller passes). Binding must succeed — catches the
# earlier "missing required query" / wrong-kwarg bugs at the call boundary.
CAPABILITY_CALLS: list[tuple[str, str, dict]] = [
    ("GenomeFunctionAgent", "find_enzymes", dict(query="q", organism="o", ec_number="1.1.1.1")),
    ("GenomeFunctionAgent", "detect_auxotrophies", dict(query="q", organism="o")),
    ("GenomeFunctionAgent", "find_transporters", dict(query="q", organism="o")),
    ("GenomeFunctionAgent", "find_cofactor_requirements", dict(query="q", organism="o")),
    ("GenomeFunctionAgent", "check_pathway_completeness", dict(query="q", organism="o", pathway_id="p")),
    ("GrowthCodonAgent", "predict_growth_cub", dict(organism="o", temperature=30.0)),
    ("GEMsemblerAgent", "predict_growth", dict(organism="o", medium="m", fasta_path="f")),
]


def _bind_without_self(fn, kwargs) -> None:
    """Validate kwargs against fn's signature, ignoring the bound ``self``."""
    sig = inspect.signature(fn)
    params = [p for p in sig.parameters.values() if p.name != "self"]
    sig.replace(parameters=params).bind(**kwargs)


@pytest.mark.parametrize("name,method,kwargs", CAPABILITY_CALLS)
def test_capability_call_binds(name, method, kwargs):
    fn = getattr(AGENTS[name], method, None)
    assert callable(fn), f"{name}.{method}() missing"
    try:
        _bind_without_self(fn, kwargs)
    except TypeError as e:  # pragma: no cover - the failure message is the point
        pytest.fail(f"{name}.{method}({kwargs}) does not bind: {e}")

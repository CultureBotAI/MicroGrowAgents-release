"""Real constructor coverage for installed-data cache fixtures, without local data (#1113)."""

from pathlib import Path

import duckdb
import pytest

from microgrowagents.database.schema import create_schema
from tests.test_services.test_evidence_retrieval import isolated_evidence_cache  # noqa: F401


@pytest.mark.parametrize("agent_kind", ["evidence", "concentration", "formulation"])
def test_data_backed_fixtures_preserve_checkout_caches(agent_kind, tmp_path, monkeypatch):
    """Nested real constructors must neither open nor replace existing checkout files."""
    monkeypatch.chdir(tmp_path)
    cache_dir = tmp_path / "data/cache"
    cache_dir.mkdir(parents=True)
    sentinels = {}
    for name in ("evidence_cache.sqlite", "literature_cache.sqlite", "pubchem_cache.sqlite"):
        path = cache_dir / name
        path.write_bytes(b"preexisting checkout bytes must never be opened")
        sentinels[path] = (path.read_bytes(), path.stat())
    database = tmp_path / "fixture.duckdb"
    with duckdb.connect(str(database)) as connection:
        create_schema(connection)

    if agent_kind == "evidence":
        from microgrowagents.services.evidence_retrieval_service import EvidenceRetrievalService

        agent = EvidenceRetrievalService()
        assert Path(agent.CACHE_FILE) == tmp_path / "evidence.sqlite"
        assert (tmp_path / "evidence.sqlite").is_file()
    elif agent_kind == "concentration":
        from microgrowagents.agents.gen_media_conc_agent import GenMediaConcAgent

        agent = GenMediaConcAgent(database)
        assert Path(agent.chemistry_agent.pubchem_client.CACHE_FILE) == tmp_path / "pubchem.sqlite"
        assert (tmp_path / "pubchem.sqlite").is_file()
    else:
        from microgrowagents.agents.media_formulation_agent import MediaFormulationAgent

        agent = MediaFormulationAgent(database)
        assert Path(agent.lit_agent.CACHE_FILE) == tmp_path / "literature.sqlite"

    assert (tmp_path / "literature.sqlite").is_file()
    for path, (content, metadata) in sentinels.items():
        assert path.read_bytes() == content
        current = path.stat()
        for attribute in ("st_mode", "st_size", "st_ino", "st_mtime_ns", "st_ctime_ns"):
            assert getattr(current, attribute) == getattr(metadata, attribute)

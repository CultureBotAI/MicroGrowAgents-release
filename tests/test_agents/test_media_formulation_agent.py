"""Formulation contracts with real minimal evidence sources (#1062).

Whole-formulation checks cover selected ingredient identity and propagated genome
auxotrophy/cofactor evidence. Numeric ranges, KG node identity and PubMed records
are verified at their actual backend boundaries: projection into the formulation
is deferred in #1100, #1099 and #977 respectively. Container/goal/property tests do
not establish those missing integrations. Unavailable-source fallbacks are tested
separately and are not counted as evidence-backed formulation success.
"""

import socket
import sqlite3

import duckdb
import pytest
from requests.adapters import HTTPAdapter

from microgrowagents.agents.base_agent import BaseAgent
from microgrowagents.database.schema import create_schema
from tests.test_agents.test_literature_agent import PUBMED_ROUTES, _response

from microgrowagents.agents.media_formulation_agent import MediaFormulationAgent
from microgrowagents.agents.media_ph_calculator import MediaPhCalculator


@pytest.fixture
def local_transport(monkeypatch):
    """Replace only HTTP transport; keep real sessions, caches and response parsers."""
    attempts = []
    unexpected = []

    def send(adapter, request, **kwargs):
        attempts.append(request.url)
        for fragment, reply in PUBMED_ROUTES.items():
            if request.url.startswith("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/") and fragment in request.url:
                return _response(request, *reply)
        if request.url.startswith("https://api.semanticscholar.org/graph/v1/paper/search"):
            return _response(request, 200, b'{"data": []}')
        unexpected.append(request.url)
        raise AssertionError("unexpected HTTP request in formulation fixture")

    def forbidden_network(*args, **kwargs):
        unexpected.append("socket access")
        raise AssertionError("network forbidden in formulation fixture")

    monkeypatch.setattr(HTTPAdapter, "send", send)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden_network)
    monkeypatch.setattr(socket.socket, "connect", forbidden_network)
    yield attempts
    assert unexpected == []


@pytest.fixture
def closed_sqlite_handles(monkeypatch):
    """Audit real cache connections after the dependent agent fixture closes (#1102)."""
    connections = []
    connect = sqlite3.connect

    def tracked_connect(*args, **kwargs):
        connection = connect(*args, **kwargs)
        connections.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", tracked_connect)
    yield
    live = []
    for connection in connections:
        try:
            connection.execute("SELECT 1")
        except sqlite3.ProgrammingError:
            continue
        live.append(connection)
    # Contain a failing cleanup regression within its owned temporary fixture.
    for connection in live:
        connection.close()
    assert connections, "the real cache backends must open SQLite connections"
    assert not live, f"fixture leaked {len(live)} SQLite connections"


@pytest.fixture
def evidence_agent(tmp_path, monkeypatch, local_transport, closed_sqlite_handles):
    """One disposable schema and explicit rows; no project-data gate or defaults."""
    monkeypatch.chdir(tmp_path)
    database = tmp_path / "formulation.duckdb"
    with duckdb.connect(str(database)) as connection:
        create_schema(connection)
        connection.execute("INSERT INTO media(id, name) VALUES ('mp_medium_template', 'fixture MP')")
        connection.execute("INSERT INTO ingredients(id, name, chebi_id, molecular_weight) "
                           "VALUES ('CHEBI:17790', 'Methanol', 'CHEBI:17790', 32.04)")
        connection.execute("INSERT INTO media_ingredients(id, media_id, ingredient_id, amount, unit, role) "
                           "VALUES (1, 'mp_medium_template', 'CHEBI:17790', 30, 'mM', 'essential')")
        connection.execute("INSERT INTO ingredient_effects(id, ingredient_id, concentration_low, "
                           "concentration_high, unit, source, evidence, evidence_organism, evidence_snippet) "
                           "VALUES (1, 'CHEBI:17790', 12, 24, 'mM', 'fixture range', '10.5555/range', "
                           "'Escherichia coli', 'synthetic range marker')")
        connection.execute("INSERT INTO organisms(id, name, rank) "
                           "VALUES ('NCBITaxon:562', 'Escherichia coli', 'species')")
        connection.execute("INSERT INTO kg_nodes(id, category, name) "
                           "VALUES ('NCBITaxon:562', 'biolink:OrganismTaxon', 'Escherichia coli')")
        connection.execute("INSERT INTO genome_metadata(genome_id, organism_name, organism_id) "
                           "VALUES ('FIXTURE1', 'Escherichia coli', 'NCBITaxon:562')")
        connection.executemany("INSERT INTO genome_annotations(genome_id, feature_id, feature_type, ec_numbers) "
                               "VALUES ('FIXTURE1', ?, 'CDS', ?)",
                               [("fixture-enzyme", "1.1.1.1"), ("thiamine-1", "2.7.6.2"), ("thiamine-2", "2.5.1.3")])
    agent = MediaFormulationAgent(database)
    yield agent
    # Nested agents own real connections and HTTP caches; close all of those
    # created by this fixture before pytest removes its disposable directory.
    pending = [agent]
    seen = set()
    while pending:
        child = pending.pop()
        if id(child) in seen:
            continue
        seen.add(id(child))
        pending.extend(value for value in vars(child).values() if isinstance(value, BaseAgent))
        close_fn = getattr(child, "close", None)
        if callable(close_fn):
            close_fn()
        connection = getattr(child, "conn", None)
        if isinstance(connection, duckdb.DuckDBPyConnection):
            connection.close()
        session = getattr(child, "session", None)
        if session is not None:
            session.close()
        pubchem_client = getattr(child, "pubchem_client", None)
        if pubchem_client is not None:
            pubchem_client.session.close()


def assert_genome_evidence(evidence):
    """Require contributions that empty containers or an unrelated genome cannot meet."""
    counts = {item["cofactor"]: item["enzyme_count"] for item in evidence["cofactors"]}
    assert counts["nad"] == 1
    assert counts["nadp"] == 1
    auxotrophies = {item["pathway"]: item for item in evidence["auxotrophies"]}
    assert auxotrophies["ko00270"]["genes_missing"] == 3
    assert auxotrophies["ko00270"]["completeness"] == 0.0
    assert "ko00730" not in auxotrophies  # both real thiamine enzyme rows are present


def assert_database_range(result):
    """Check exact fixture provenance at the concentration backend boundary."""
    assert result["success"]
    prediction, = result["data"]
    assert prediction["ingredient_id"] == "CHEBI:17790"
    assert prediction["has_db_concentration"] is True
    database, = prediction["evidence"]
    assert database["source"] == "database" and database["type"] == "ingredient_effects"
    source, = database["ranges"]
    assert (source["low"], source["high"], source["unit"]) == (12.0, 24.0, "mM")
    assert source["evidence"] == "10.5555/range"
    assert source["evidence_snippet"] == "synthetic range marker"


class TestMediaFormulationAgent:
    """Test media formulation recommendation."""

    @pytest.fixture
    def agent(self, evidence_agent):
        """Use the explicit minimal evidence fixture for every formulation test."""
        return evidence_agent

    def test_agent_initialization(self, agent):
        """Test agent initialization."""
        assert agent is not None
        assert agent.kg_agent is not None
        assert agent.conc_agent is not None
        assert agent.role_agent is not None
        assert agent.chem_agent is not None
        assert agent.lit_agent is not None

    def test_basic_formulation_recommendation(self, agent):
        """Test basic formulation recommendation without organism."""
        result = agent.run(
            query="Recommend a minimal defined medium",
            formulation_goals=["minimal", "defined"]
        )

        assert result["success"]
        assert "formulation" in result["data"]
        assert "rationale" in result["data"]
        assert "evidence" in result["data"]
        assert "metadata" in result

        formulation = result["data"]["formulation"]
        assert "name" in formulation
        assert "ingredients" in formulation
        assert "properties" in formulation

    def test_organism_specific_formulation(self, agent):
        """Test organism-specific formulation recommendation."""
        result = agent.run(
            query="Recommend medium for methanotrophic bacteria",
            organism="Methylococcus capsulatus",
            growth_conditions={
                "temperature": 42,
                "pH": 6.8,
                "oxygen": "aerobic",
                "carbon_source": "methane"
            },
            formulation_goals=["defined"]
        )

        assert result["success"]
        assert "formulation" in result["data"]

        formulation = result["data"]["formulation"]
        assert formulation["organism"] == "Methylococcus capsulatus"
        assert "methane" in str(formulation).lower() or "carbon_source" in formulation.get("growth_conditions", {})

    def test_aerobic_formulation(self, agent):
        """Test aerobic medium formulation."""
        result = agent.run(
            query="Aerobic medium for general use",
            growth_conditions={"oxygen": "aerobic"},
            formulation_goals=["defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        assert formulation["growth_conditions"]["oxygen"] == "aerobic"

    def test_anaerobic_formulation(self, agent):
        """Test anaerobic medium formulation includes reducing agent."""
        result = agent.run(
            query="Anaerobic medium",
            growth_conditions={"oxygen": "anaerobic"},
            formulation_goals=["defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        assert formulation["growth_conditions"]["oxygen"] == "anaerobic"

        # Check that essential roles includes reducing agent
        essential_roles = result["data"]["essential_roles"]
        role_names = list(essential_roles.keys())
        assert "Reducing Agent" in role_names

    def test_minimal_medium_goals(self, agent):
        """Test minimal medium formulation has fewer trace elements."""
        result = agent.run(
            query="Minimal medium",
            formulation_goals=["minimal"]
        )

        assert result["success"]

        # Check goals in formulation
        formulation = result["data"]["formulation"]
        assert "minimal" in formulation["goals"]

    def test_high_yield_goals(self, agent):
        """Test high-yield medium formulation."""
        result = agent.run(
            query="High-yield production medium",
            formulation_goals=["high_yield", "complex"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        assert "high_yield" in formulation["goals"] or "complex" in formulation["goals"]

    def test_essential_roles_coverage(self, agent):
        """Test that essential nutrient roles are identified."""
        result = agent.run(
            query="General purpose medium",
            formulation_goals=["defined"]
        )

        assert result["success"]
        essential_roles = result["data"]["essential_roles"]

        # Check core essential roles are present
        assert "Carbon Source" in essential_roles
        assert "Nitrogen Source" in essential_roles
        assert "Phosphate Source" in essential_roles
        assert "Essential Macronutrient (Mg)" in essential_roles
        assert "Trace Element (Fe)" in essential_roles

        # Check role properties
        for role, info in essential_roles.items():
            assert "priority" in info
            assert "required" in info
            assert "rationale" in info

    def test_concentration_predictions(self, agent):
        """Test that concentrations are predicted for ingredients."""
        result = agent.run(
            query="Standard medium",
            formulation_goals=["defined"]
        )

        assert result["success"]
        ingredients = result["data"]["formulation"]["ingredients"]

        assert len(ingredients) > 0

        # Full-formulation values remain a shape contract until #1100; prove
        # the actual database range at its backend boundary without mocking it.
        assert_database_range(agent.conc_agent.execute("Methanol", include_ph=False))
        for ingredient in ingredients:
            assert "ingredient" in ingredient
            assert "role" in ingredient
            assert "concentration" in ingredient
            assert "unit" in ingredient
            assert "confidence" in ingredient

    def test_chemical_compatibility_validation(self, agent):
        """Test chemical compatibility validation."""
        result = agent.run(
            query="Complete medium with trace elements",
            formulation_goals=["defined"]
        )

        assert result["success"]
        evidence = result["data"]["evidence"]

        assert "compatibility" in evidence
        compatibility = evidence["compatibility"]
        assert "compatible" in compatibility
        assert "notes" in compatibility or "issues" in compatibility

    def test_alternative_ingredients(self, agent):
        """Test alternative ingredient suggestions."""
        result = agent.run(
            query="Medium with alternatives",
            formulation_goals=["defined"],
            include_alternatives=True
        )

        assert result["success"]
        alternatives = result["data"]["alternatives"]

        # Should have alternatives for at least some ingredients
        assert isinstance(alternatives, dict)

    def test_no_alternatives(self, agent):
        """Test formulation without alternatives."""
        result = agent.run(
            query="Medium without alternatives",
            formulation_goals=["defined"],
            include_alternatives=False
        )

        assert result["success"]
        alternatives = result["data"]["alternatives"]

        # Should be empty dict
        assert alternatives == {}

    def test_kg_evidence_collection(self, agent):
        """Test KG-Microbe evidence collection."""
        result = agent.run(
            query="Medium for E. coli",
            organism="Escherichia coli",
            formulation_goals=["defined"]
        )

        assert result["success"]
        evidence = result["data"]["evidence"]

        assert "kg_microbe" in evidence
        kg_evidence = evidence["kg_microbe"]

        assert "organism_info" in kg_evidence
        assert "pathways" in kg_evidence
        assert "metabolites" in kg_evidence
        assert_genome_evidence(kg_evidence)
        # KG lookup projection is separately deferred in #1099; these keys
        # establish container shape, not a successful graph contribution.

    def test_literature_evidence_collection(self, agent):
        """Test literature evidence collection."""
        result = agent.run(
            query="Medium for model organism",
            organism="Escherichia coli",
            formulation_goals=["defined"]
        )

        assert result["success"]
        evidence = result["data"]["evidence"]

        assert "literature" in evidence
        lit_evidence = evidence["literature"]

        assert "organism_studies" in lit_evidence
        assert "ingredient_studies" in lit_evidence
        # The container projection is deferred in #977. The real backend must
        # still parse the explicit transport records; empty mocks cannot pass.
        papers = agent.lit_agent.execute("fixture literature", search_type="pubmed")
        assert papers["success"]
        assert [paper["pmid"] for paper in papers["results"]["pubmed"]] == ["12345678", "87654321"]
        assert papers["results"]["pubmed"][0]["doi"] == "doi:10.1234/test"

    def test_confidence_scoring(self, agent):
        """Test confidence score calculation."""
        result = agent.run(
            query="Medium with good evidence",
            organism="Escherichia coli",
            formulation_goals=["defined"]
        )

        assert result["success"]
        metadata = result["metadata"]

        assert "confidence" in metadata
        assert metadata["confidence"] in ["low", "medium", "high"]

    def test_rationale_generation(self, agent):
        """Test rationale text generation."""
        result = agent.run(
            query="Medium for testing",
            organism="Escherichia coli",
            formulation_goals=["defined"]
        )

        assert result["success"]
        rationale = result["data"]["rationale"]

        assert isinstance(rationale, str)
        assert len(rationale) > 0
        assert "Escherichia coli" in rationale or "organism" in rationale.lower()

    def test_formulation_name_generation(self, agent):
        """Test formulation name generation."""
        result = agent.run(
            query="Test medium",
            organism="Methylococcus capsulatus",
            formulation_goals=["minimal", "defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]

        name = formulation["name"]
        assert isinstance(name, str)
        assert len(name) > 0
        # Should include genus name
        assert "Methylococcus" in name or "Medium" in name
        # Should include goal descriptors
        assert "Minimal" in name or "Defined" in name

    def test_medium_properties_calculation(self, agent):
        """Test medium properties calculation."""
        result = agent.run(
            query="Standard medium",
            growth_conditions={"pH": 7.0, "temperature": 37},
            formulation_goals=["defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        properties = formulation["properties"]

        # Should have predicted properties
        assert "target_pH" in properties
        assert "target_temperature" in properties
        assert "oxygen_requirement" in properties

    def test_cost_effective_goal(self, agent):
        """Test cost-effective formulation goal."""
        result = agent.run(
            query="Cost-effective medium",
            formulation_goals=["cost_effective", "defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        assert "cost_effective" in formulation["goals"]

    def test_selective_goal(self, agent):
        """Test selective medium formulation goal."""
        result = agent.run(
            query="Selective medium",
            formulation_goals=["selective", "defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        assert "selective" in formulation["goals"]

    def test_error_handling_empty_query(self, agent):
        """Test error handling for empty query."""
        result = agent.run(
            query="",
            formulation_goals=["defined"]
        )

        # Should still work with empty query
        assert result is not None

    def test_metadata_sources(self, agent):
        """Test metadata includes source information."""
        result = agent.run(
            query="Standard medium",
            formulation_goals=["defined"]
        )

        assert result["success"]
        metadata = result["metadata"]

        assert "sources" in metadata
        sources = metadata["sources"]
        assert isinstance(sources, list)
        assert len(sources) > 0

    def test_multiple_goals(self, agent):
        """Test formulation with multiple goals."""
        result = agent.run(
            query="Multi-goal medium",
            formulation_goals=["defined", "cost_effective", "high_yield"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]
        goals = formulation["goals"]

        assert len(goals) >= 2
        assert "defined" in goals or "cost_effective" in goals or "high_yield" in goals

    def test_custom_carbon_source(self, agent):
        """Test custom carbon source specification."""
        result = agent.run(
            query="Medium with custom carbon source",
            growth_conditions={"carbon_source": "methanol"},
            formulation_goals=["defined"]
        )

        assert result["success"]
        formulation = result["data"]["formulation"]

        # Check that methanol is in the carbon source
        growth_conds = formulation.get("growth_conditions", {})
        assert growth_conds.get("carbon_source") == "methanol"

    def test_different_temperatures(self, agent):
        """Test formulation at different temperatures."""
        # Mesophilic
        result_meso = agent.run(
            query="Mesophilic medium",
            growth_conditions={"temperature": 30},
            formulation_goals=["defined"]
        )

        # Thermophilic
        result_thermo = agent.run(
            query="Thermophilic medium",
            growth_conditions={"temperature": 60},
            formulation_goals=["defined"]
        )

        assert result_meso["success"]
        assert result_thermo["success"]

        # Both should carry the requested temperature through to properties
        meso_props = result_meso["data"]["formulation"]["properties"]
        thermo_props = result_thermo["data"]["formulation"]["properties"]
        assert "target_temperature" in meso_props
        assert "target_temperature" in thermo_props
        assert meso_props["target_temperature"] == 30
        assert thermo_props["target_temperature"] == 60

    def test_different_ph_values(self, agent):
        """Test formulation at different pH values."""
        # Acidic
        result_acid = agent.run(
            query="Acidic medium",
            growth_conditions={"pH": 5.0},
            formulation_goals=["defined"]
        )

        # Alkaline
        result_alk = agent.run(
            query="Alkaline medium",
            growth_conditions={"pH": 9.0},
            formulation_goals=["defined"]
        )

        assert result_acid["success"]
        assert result_alk["success"]

        acid_props = result_acid["data"]["formulation"]["properties"]
        alk_props = result_alk["data"]["formulation"]["properties"]
        assert "target_pH" in acid_props
        assert "target_pH" in alk_props
        assert acid_props["target_pH"] == 5.0
        assert alk_props["target_pH"] == 9.0


class TestMediaFormulationHelperMethods:
    """Test helper methods of MediaFormulationAgent."""

    @pytest.fixture
    def agent(self, evidence_agent):
        """Use the explicit minimal evidence fixture for every formulation test."""
        return evidence_agent

    def test_identify_essential_roles_minimal(self, agent):
        """Test essential roles identification for minimal medium."""
        roles = agent._identify_essential_roles(
            organism=None,
            growth_conditions={},
            goals=["minimal"]
        )

        assert "Carbon Source" in roles
        assert "Nitrogen Source" in roles
        assert "Phosphate Source" in roles

        # Minimal shouldn't have many trace elements
        trace_elements = [k for k in roles.keys() if "Trace Element" in k]
        assert len(trace_elements) <= 2  # Only essential ones

    def test_identify_essential_roles_complex(self, agent):
        """Test essential roles identification for complex medium."""
        roles = agent._identify_essential_roles(
            organism=None,
            growth_conditions={},
            goals=["complex", "high_yield"]
        )

        assert "Carbon Source" in roles
        assert "Nitrogen Source" in roles

        # Complex should have vitamins
        assert "Vitamin/Cofactor Precursor" in roles

    def test_identify_essential_roles_anaerobic(self, agent):
        """Test essential roles for anaerobic conditions."""
        roles = agent._identify_essential_roles(
            organism=None,
            growth_conditions={"oxygen": "anaerobic"},
            goals=["defined"]
        )

        # Should include reducing agent
        assert "Reducing Agent" in roles

    def test_calculate_confidence_high(self, agent):
        """Test confidence calculation - high confidence."""
        kg_evidence = {
            "organism_info": {"id": "test"},
            "pathways": [1, 2, 3],
            "metabolites": [1, 2]
        }
        literature = {
            "organism_studies": [1, 2, 3],
            "ingredient_studies": {"glucose": [1]}
        }
        concentrations = [
            {"confidence": "high"},
            {"confidence": "high"},
            {"confidence": "high"}
        ]

        confidence = agent._calculate_confidence(kg_evidence, literature, concentrations)
        assert confidence == "high"

    def test_calculate_confidence_low(self, agent):
        """Test confidence calculation - low confidence."""
        kg_evidence = {}
        literature = {}
        concentrations = [
            {"confidence": "low"},
            {"confidence": "low"}
        ]

        confidence = agent._calculate_confidence(kg_evidence, literature, concentrations)
        assert confidence == "low"

    def test_generate_formulation_name(self, agent):
        """Test formulation name generation."""
        name1 = agent._generate_formulation_name("Escherichia coli", ["minimal"])
        assert "Escherichia" in name1 or "Minimal" in name1

        name2 = agent._generate_formulation_name("Bacillus subtilis", ["defined", "selective"])
        assert "Bacillus" in name2 or "Defined" in name2 or "Selective" in name2

        name3 = agent._generate_formulation_name(None, ["complex"])
        assert "Complex" in name3 or "Custom" in name3


def _mutate_fixture_db(agent: MediaFormulationAgent, sql: str) -> None:
    """Mutate the disposable fixture DB while read-only KG agents are attached (#680)."""
    kg_agents = [agent.kg_agent, agent.cofactor_agent.kg_agent]
    for kg in kg_agents:
        kg.close()
    with duckdb.connect(str(agent.db_path), read_only=False) as conn:
        conn.execute(sql)
    for kg in kg_agents:
        kg.conn = duckdb.connect(str(kg.db_path), read_only=True)
        kg.graph_builder.conn = duckdb.connect(str(kg.db_path), read_only=True)
        kg.patterns.conn = duckdb.connect(str(kg.db_path), read_only=True)


@pytest.mark.parametrize("table", ["genome_metadata", "genome_annotations"])
def test_missing_genome_table_has_explicit_evidence_fallback(evidence_agent, table):
    agent = evidence_agent
    assert_genome_evidence(agent._get_kg_requirements("Escherichia coli", "fixture"))
    _mutate_fixture_db(agent, f"DROP TABLE {table}")
    backend = agent.genome_agent.find_cofactor_requirements("fixture", organism="Escherichia coli")
    assert backend["success"] is False and table in backend["error"]
    fallback = agent._get_kg_requirements("Escherichia coli", "fixture")
    assert fallback["cofactors"] == []
    assert fallback["auxotrophies"] == []


def test_genome_annotation_mutation_changes_formulation_evidence(evidence_agent):
    agent = evidence_agent
    baseline = agent.run("fixture formulation", organism="Escherichia coli", include_alternatives=False)
    assert baseline["success"]
    assert_genome_evidence(baseline["data"]["evidence"]["kg_microbe"])
    _mutate_fixture_db(agent, "DELETE FROM genome_annotations WHERE feature_id='fixture-enzyme'")
    changed = agent.run("fixture formulation", organism="Escherichia coli", include_alternatives=False)
    assert changed["success"]
    assert "nad" not in {item["cofactor"] for item in changed["data"]["evidence"]["kg_microbe"]["cofactors"]}
    _mutate_fixture_db(agent, "DELETE FROM genome_annotations WHERE feature_id LIKE 'thiamine-%'")
    incomplete = agent._get_kg_requirements("Escherichia coli", "fixture")
    thiamine = next(item for item in incomplete["auxotrophies"] if item["pathway"] == "ko00730")
    assert thiamine["genes_missing"] == 2 and thiamine["completeness"] == 0.0


def test_mp_template_rows_determine_selected_ingredient_identity(evidence_agent):
    agent = evidence_agent
    initial = agent.run("fixture formulation", include_alternatives=False)
    assert initial["success"]
    assert [item["ingredient"] for item in initial["data"]["formulation"]["ingredients"]] == ["Methanol"]
    _mutate_fixture_db(agent, "UPDATE ingredients SET name='Methanol fixture variant' WHERE id='CHEBI:17790'")
    changed = agent.run("fixture formulation", include_alternatives=False)
    assert changed["success"]
    assert [item["ingredient"] for item in changed["data"]["formulation"]["ingredients"]] == ["Methanol fixture variant"]


def test_absent_template_is_an_explicit_empty_selection_fallback(evidence_agent):
    agent = evidence_agent
    assert agent._select_ingredients({}, None, {}, [], "MP") == {"Carbon Source": "Methanol"}
    _mutate_fixture_db(agent, "DELETE FROM media_ingredients")
    assert agent._select_ingredients({}, None, {}, [], "MP") == {}
    assert agent._select_ingredients({}, None, {"carbon_source": "glucose"}, [], "MP") == {"Carbon Source": "glucose"}


def test_missing_range_table_uses_backend_heuristics_without_citation(evidence_agent):
    agent = evidence_agent
    assert_database_range(agent.conc_agent.execute("Methanol", include_ph=False))
    _mutate_fixture_db(agent, "DROP TABLE ingredient_effects")
    fallback = agent.conc_agent.execute("Methanol", include_ph=False)
    assert fallback["success"]
    prediction, = fallback["data"]
    assert prediction["has_db_concentration"] is False
    assert prediction["evidence"] == []
    assert any("heuristics only" in warning for warning in fallback["warnings"])


def test_organism_table_controls_backend_organism_context(evidence_agent):
    agent = evidence_agent
    known = agent.conc_agent.execute("Methanol", organism="Escherichia coli", include_ph=False)
    assert known["success"]
    assert known["organism"]["id"] == "NCBITaxon:562"
    assert known["organism"]["name"] == "Escherichia coli"
    _mutate_fixture_db(agent, "DROP TABLE organisms")
    fallback = agent.conc_agent.execute("Methanol", organism="Escherichia coli", include_ph=False)
    assert fallback["success"]
    assert fallback["organism"] is None and fallback["method"] == "general"


def test_real_graph_backend_requires_fixture_node(evidence_agent):
    # Positive graph source contract; formulation projection is deferred in #1099.
    agent = evidence_agent
    lookup = agent.kg_agent.execute("lookup NCBITaxon:562")
    assert lookup["success"]
    assert lookup["node_id"] == "NCBITaxon:562" and lookup["name"] == "Escherichia coli"
    _mutate_fixture_db(agent, "DELETE FROM kg_nodes")
    missing = agent.kg_agent.execute("lookup NCBITaxon:562")
    assert missing["success"] is False and "Node not found" in missing["error"]


def test_unknown_organism_does_not_reuse_other_genome_evidence(evidence_agent):
    agent = evidence_agent
    assert_genome_evidence(agent._get_kg_requirements("Escherichia coli", "fixture"))
    unknown = agent._get_kg_requirements("unrepresented fixture organism", "fixture")
    assert unknown["cofactors"] == [] and unknown["auxotrophies"] == []


@pytest.mark.parametrize(
    "unit,concentration",
    [
        ("mM", "N/A"),
        ("M", "N/A"),
        ("µM", "N/A"),
        ("g/L", "N/A"),
        ("mM", ""),
        ("mM", None),
        ("mM", float("nan")),
        ("mM", True),
    ],
)
def test_media_ph_calculator_skips_non_numeric_concentrations(unit, concentration):
    """MediaPhCalculator must skip non-numeric concentrations instead of raising TypeError (#700)."""
    calc = MediaPhCalculator()
    ph, details = calc.calculate_ph(
        ingredients=[{"name": "PIPES", "concentration": concentration, "unit": unit}]
    )
    assert ph == 7.0
    assert details["system_type"] == "water"
    assert details["n_buffers"] == 0
    assert details["n_salts"] == 0


def test_media_ph_calculator_handles_mixed_and_numeric_string_concentrations():
    """MediaPhCalculator computes buffer pH when valid numeric or numeric-string ingredients accompany 'N/A' (#700)."""
    calc = MediaPhCalculator()
    ph, details = calc.calculate_ph(
        ingredients=[
            {"name": "Methanol", "concentration": "N/A", "unit": "mM"},
            {"name": "PIPES", "concentration": "30", "unit": "mM"},
        ]
    )
    assert 6.0 < ph < 7.5
    assert details["system_type"] == "buffered"
    assert details["dominant_buffer"] == "PIPES"
    assert details["buffer_concentration"] == 30.0


def test_calculate_properties_handles_non_numeric_and_numeric_concentrations(evidence_agent):
    """_calculate_properties avoids TypeError and computes pH/ionic strength from numeric entries (#700)."""
    agent = evidence_agent
    na_only = agent._calculate_properties(
        [{"ingredient": "PIPES", "concentration": "N/A", "unit": "mM"}],
        {"pH": "6.8", "temperature": "30°C", "oxygen": "aerobic"},
    )
    assert na_only["pH"] == "6.8"
    assert na_only["ionic_strength_estimate"] == "0.0 mM"

    mixed = agent._calculate_properties(
        [
            {"ingredient": "PIPES", "concentration": 30, "unit": "mM"},
            {"ingredient": "Methanol", "concentration": "N/A", "unit": "mM"},
            {"ingredient": "Trace flag", "concentration": True, "unit": "mM"},
        ],
        {"pH": "6.8", "temperature": "30°C", "oxygen": "aerobic"},
    )
    assert float(mixed["pH"]) == pytest.approx(6.76, abs=0.05)
    assert mixed["ionic_strength_estimate"] == "30.0 mM"


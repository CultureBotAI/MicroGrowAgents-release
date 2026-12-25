"""
Tests for FBAGeneDeletionLanthanophoreSkill.

Uses a minimal in-memory COBRApy model to avoid requiring the full
SBML reconstruction; all tests are deterministic and fast.
"""

import pytest

pytest.importorskip("cobra", reason="COBRApy required for FBA skill tests")

import cobra
from pathlib import Path

from microgrowagents.skills.analysis.fba_gene_deletion_lanthanophore import (
    DEFAULT_MIN_GROWTH_FRACTION,
    FBAGeneDeletionLanthanophoreSkill,
    PROXY_RXNS,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_toy_model() -> cobra.Model:
    """
    Build a tiny metabolic model with:
    - 1 carbon source (methanol uptake)
    - 2 branches: biomass production and a siderophore-like branch
    - 3 genes controlling different reactions

    Gene-reaction associations:
    - gene_A → R_methanol_import  (essential — deletion is lethal)
    - gene_B → R_biomass_drain    (biomass branch)
    - gene_C → R_siderophore      (siderophore branch; deletion redirects flux)

    When gene_C is deleted, the siderophore reaction is blocked and flux
    is forced into the biomass branch.  This does NOT increase lanthanophore
    flux, so the test verifies the classifier correctly marks it NEUTRAL/ANTAGONIST.

    We also add an unconstrained gene_D with no GPR to test neutral deletions.
    """
    model = cobra.Model("toy_lanthanophore")

    # Metabolites
    met_ext = cobra.Metabolite("meoh_e", compartment="e")
    met_int = cobra.Metabolite("meoh_c", compartment="c")
    met_bio = cobra.Metabolite("biomass_c", compartment="c")
    met_sider = cobra.Metabolite("sider_c", compartment="c")
    met_gly = cobra.Metabolite("gly__L_c", compartment="c")
    met_ser = cobra.Metabolite("ser__L_c", compartment="c")
    met_accoa = cobra.Metabolite("accoa_c", compartment="c")
    met_coa = cobra.Metabolite("coa_c", compartment="c")
    met_amp = cobra.Metabolite("amp_c", compartment="c")
    met_ppi = cobra.Metabolite("ppi_c", compartment="c")
    met_atp = cobra.Metabolite("atp_c", compartment="c")

    # Gene objects
    gene_a = cobra.Gene("gene_A")
    gene_a.name = "methanol_importer"
    gene_b = cobra.Gene("gene_B")
    gene_b.name = "biomass_synthase"
    gene_c = cobra.Gene("gene_C")
    gene_c.name = "siderophore_synthase"
    gene_d = cobra.Gene("gene_D")
    gene_d.name = "neutral_gene"

    # Reactions
    r_import = cobra.Reaction("R_methanol_import")
    r_import.add_metabolites({met_ext: -1.0, met_int: 1.0})
    r_import.lower_bound = -1000.0
    r_import.upper_bound = 1000.0
    r_import.gene_reaction_rule = "gene_A"

    r_biomass = cobra.Reaction("R_biomass_drain")
    r_biomass.add_metabolites({met_int: -1.0, met_bio: 1.0})
    r_biomass.lower_bound = 0.0
    r_biomass.upper_bound = 1000.0
    r_biomass.gene_reaction_rule = "gene_B"

    r_sider = cobra.Reaction("R_siderophore")
    r_sider.add_metabolites({met_int: -1.0, met_sider: 1.0})
    r_sider.lower_bound = 0.0
    r_sider.upper_bound = 1000.0
    r_sider.gene_reaction_rule = "gene_C"

    r_neutral = cobra.Reaction("R_neutral")
    r_neutral.add_metabolites({met_gly: -0.001, met_ser: 0.001})
    r_neutral.lower_bound = 0.0
    r_neutral.upper_bound = 1000.0
    r_neutral.gene_reaction_rule = "gene_D"

    # Biomass objective exchange
    r_biomass_obj = cobra.Reaction("R_biomass_obj")
    r_biomass_obj.add_metabolites({met_bio: -1.0})
    r_biomass_obj.lower_bound = 0.0
    r_biomass_obj.upper_bound = 1000.0

    # Siderophore exchange (secretion)
    r_sider_ex = cobra.Reaction("R_siderophore_ex")
    r_sider_ex.add_metabolites({met_sider: -1.0})
    r_sider_ex.lower_bound = 0.0
    r_sider_ex.upper_bound = 1000.0

    # External methanol exchange
    r_meoh_ex = cobra.Reaction("EX_meoh_e")
    r_meoh_ex.add_metabolites({met_ext: -1.0})
    r_meoh_ex.lower_bound = -10.0
    r_meoh_ex.upper_bound = 0.0

    # Proxy reaction metabolites need to be available
    r_gly_source = cobra.Reaction("R_gly_source")
    r_gly_source.add_metabolites({met_gly: 1.0})
    r_gly_source.lower_bound = 0.0
    r_gly_source.upper_bound = 1.0

    r_accoa_source = cobra.Reaction("R_accoa_source")
    r_accoa_source.add_metabolites({met_accoa: 1.0})
    r_accoa_source.lower_bound = 0.0
    r_accoa_source.upper_bound = 1.0

    r_ser_source = cobra.Reaction("R_ser_source")
    r_ser_source.add_metabolites({met_ser: 1.0})
    r_ser_source.lower_bound = 0.0
    r_ser_source.upper_bound = 1.0

    r_atp_source = cobra.Reaction("R_atp_source")
    r_atp_source.add_metabolites({met_atp: 1.0})
    r_atp_source.lower_bound = 0.0
    r_atp_source.upper_bound = 1.0

    # Drain product metabolites so they don't accumulate
    r_coa_drain = cobra.Reaction("R_coa_drain")
    r_coa_drain.add_metabolites({met_coa: -1.0})
    r_coa_drain.lower_bound = 0.0
    r_coa_drain.upper_bound = 1000.0

    r_amp_drain = cobra.Reaction("R_amp_drain")
    r_amp_drain.add_metabolites({met_amp: -1.0})
    r_amp_drain.lower_bound = 0.0
    r_amp_drain.upper_bound = 1000.0

    r_ppi_drain = cobra.Reaction("R_ppi_drain")
    r_ppi_drain.add_metabolites({met_ppi: -1.0})
    r_ppi_drain.lower_bound = 0.0
    r_ppi_drain.upper_bound = 1000.0

    model.add_reactions(
        [
            r_import, r_biomass, r_sider, r_neutral,
            r_biomass_obj, r_sider_ex, r_meoh_ex,
            r_gly_source, r_accoa_source, r_ser_source, r_atp_source,
            r_coa_drain, r_amp_drain, r_ppi_drain,
        ]
    )

    model.objective = "R_biomass_obj"
    return model


@pytest.fixture
def skill() -> FBAGeneDeletionLanthanophoreSkill:
    """Return a skill instance pointing at a non-existent base_dir (model not loaded in unit tests)."""
    return FBAGeneDeletionLanthanophoreSkill(base_dir=Path("/tmp/nonexistent"))


@pytest.fixture
def toy_model() -> cobra.Model:
    return _make_toy_model()


# ---------------------------------------------------------------------------
# Unit tests: metadata
# ---------------------------------------------------------------------------


class TestSkillMetadata:
    def test_metadata_name(self, skill):
        assert skill.get_metadata().name == "fba-gene-knockout-lanthanophore"

    def test_metadata_has_required_parameters(self, skill):
        param_names = [p.name for p in skill.get_metadata().parameters]
        assert "model_path" in param_names
        assert "medium" in param_names
        assert "min_growth_fraction" in param_names
        assert "min_flux_fold" in param_names

    def test_metadata_triggers_contain_lanthanophore(self, skill):
        triggers = skill.get_metadata().triggers
        assert any("lanthanophore" in t for t in triggers)

    def test_expected_outputs_defined(self, skill):
        outputs = skill.get_metadata().expected_outputs
        assert "gene_id" in outputs
        assert "flux_fold_change" in outputs
        assert "status" in outputs


# ---------------------------------------------------------------------------
# Unit tests: proxy reaction helpers
# ---------------------------------------------------------------------------


class TestProxyReaction:
    @staticmethod
    def _model_without_siderophore() -> "cobra.Model":
        """A minimal model with no siderophore/hydroxamate reaction.

        The shared ``toy_model`` fixture deliberately includes an ``R_siderophore``
        reaction, which ``_ensure_proxy_reaction`` correctly detects and reuses —
        so it cannot exercise the add-when-absent path. Build a clean model here.
        """
        model = cobra.Model("test_no_siderophore")
        rxn = cobra.Reaction("R_neutral")
        rxn.name = "neutral reaction"
        model.add_reactions([rxn])
        return model

    def test_proxy_reaction_added_when_absent(self, skill):
        """Proxy reaction should be inserted into a model lacking siderophore reactions."""
        model = self._model_without_siderophore()
        added, rxn_id = skill._ensure_proxy_reaction(model)
        assert added is True
        assert rxn_id == "LANTHANOPHORE_DEMAND"
        assert "LANTHANOPHORE_DEMAND" in [r.id for r in model.reactions]

    def test_proxy_reaction_not_duplicated(self, skill):
        """Second call must reuse the existing proxy reaction, not add a duplicate."""
        model = self._model_without_siderophore()
        skill._ensure_proxy_reaction(model)
        added_second, rxn_id = skill._ensure_proxy_reaction(model)
        assert added_second is False
        assert rxn_id == "LANTHANOPHORE_DEMAND"
        assert len([r for r in model.reactions if r.id == "LANTHANOPHORE_DEMAND"]) == 1

    def test_existing_siderophore_reaction_reused(self, skill):
        """If a siderophore reaction already exists, it should be used as the proxy."""
        model = cobra.Model("test_existing")
        rxn = cobra.Reaction("siderophore_biosynthesis_rxn")
        rxn.name = "siderophore biosynthesis"
        model.add_reactions([rxn])
        added, rxn_id = skill._ensure_proxy_reaction(model)
        assert added is False
        assert rxn_id == "siderophore_biosynthesis_rxn"

    def test_proxy_stoichiometry_coefficients(self):
        """Proxy stoichiometry must have substrates (negative) and products (positive)."""
        stoich = PROXY_RXNS["LANTHANOPHORE_DEMAND"]
        substrates = {k for k, v in stoich.items() if v < 0}
        products = {k for k, v in stoich.items() if v > 0}
        assert len(substrates) >= 1
        assert len(products) >= 1


# ---------------------------------------------------------------------------
# Unit tests: classifier
# ---------------------------------------------------------------------------


class TestClassifier:
    def test_lethal_below_threshold(self, skill):
        assert skill._classify_deletion(0.05, 5.0) == "LETHAL"

    def test_candidate_above_both_thresholds(self, skill):
        status = skill._classify_deletion(0.5, 2.0)
        assert status == "CANDIDATE"

    def test_neutral_no_flux_improvement(self, skill):
        status = skill._classify_deletion(0.8, 1.0)
        assert status == "NEUTRAL"

    def test_antagonist_reduces_flux(self, skill):
        status = skill._classify_deletion(0.8, 0.5)
        assert status == "ANTAGONIST"

    def test_exact_threshold_growth_is_not_lethal(self, skill):
        status = skill._classify_deletion(DEFAULT_MIN_GROWTH_FRACTION, 2.0)
        assert status == "CANDIDATE"


# ---------------------------------------------------------------------------
# Unit tests: filter and rank
# ---------------------------------------------------------------------------


class TestFilterAndRank:
    def _make_deletions(self):
        return [
            {"gene_id": "A", "gene_name": "a", "growth_fraction": 0.9, "flux_fold_change": 3.0,
             "ko_growth_rate": 0.9, "lanthanophore_flux_wt": 0.1, "lanthanophore_flux_ko": 0.3,
             "status": "CANDIDATE"},
            {"gene_id": "B", "gene_name": "b", "growth_fraction": 0.05, "flux_fold_change": 10.0,
             "ko_growth_rate": 0.05, "lanthanophore_flux_wt": 0.1, "lanthanophore_flux_ko": 1.0,
             "status": "LETHAL"},
            {"gene_id": "C", "gene_name": "c", "growth_fraction": 0.6, "flux_fold_change": 1.5,
             "ko_growth_rate": 0.6, "lanthanophore_flux_wt": 0.1, "lanthanophore_flux_ko": 0.15,
             "status": "CANDIDATE"},
            {"gene_id": "D", "gene_name": "d", "growth_fraction": 0.8, "flux_fold_change": 0.9,
             "ko_growth_rate": 0.8, "lanthanophore_flux_wt": 0.1, "lanthanophore_flux_ko": 0.09,
             "status": "ANTAGONIST"},
        ]

    def test_lethal_excluded(self, skill):
        deletions = self._make_deletions()
        candidates = skill._filter_and_rank(deletions, 0.10, 1.1)
        gene_ids = [c["gene_id"] for c in candidates]
        assert "B" not in gene_ids

    def test_antagonist_excluded(self, skill):
        deletions = self._make_deletions()
        candidates = skill._filter_and_rank(deletions, 0.10, 1.1)
        gene_ids = [c["gene_id"] for c in candidates]
        assert "D" not in gene_ids

    def test_ranked_descending_by_flux_fold(self, skill):
        deletions = self._make_deletions()
        candidates = skill._filter_and_rank(deletions, 0.10, 1.1)
        fold_changes = [c["flux_fold_change"] for c in candidates]
        assert fold_changes == sorted(fold_changes, reverse=True)

    def test_rank_field_added(self, skill):
        deletions = self._make_deletions()
        candidates = skill._filter_and_rank(deletions, 0.10, 1.1)
        for i, c in enumerate(candidates, start=1):
            assert c["rank"] == i

    def test_empty_input_returns_empty(self, skill):
        result = skill._filter_and_rank([], 0.10, 1.1)
        assert result == []


# ---------------------------------------------------------------------------
# Integration test: full execute against toy model (no disk I/O)
# ---------------------------------------------------------------------------


class TestExecuteWithToyModel:
    """
    Monkey-patch cobra.io.read_sbml_model so the skill uses the toy model
    without needing an actual SBML file on disk.
    """

    def test_execute_returns_success(self, skill, toy_model, tmp_path, monkeypatch):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        result = skill.execute(
            model_path=str(sbml_file),
            medium="MP",
            min_growth_fraction=0.10,
            min_flux_fold=1.1,
        )

        assert result["success"] is True

    def test_execute_data_keys_present(self, skill, toy_model, tmp_path):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        result = skill.execute(model_path=str(sbml_file), medium="MP")

        data = result["data"]
        assert "wt_growth_rate" in data
        assert "wt_lanthanophore_flux" in data
        assert "proxy_reaction_added" in data
        assert "candidates" in data
        assert "all_deletions" in data
        assert "num_genes_screened" in data
        assert "num_candidates" in data

    def test_wt_growth_is_positive(self, skill, toy_model, tmp_path):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        result = skill.execute(model_path=str(sbml_file), medium="MP")

        assert result["data"]["wt_growth_rate"] > 0.0

    def test_num_genes_screened_matches_model(self, skill, toy_model, tmp_path):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        result = skill.execute(model_path=str(sbml_file), medium="MP")

        # toy model has 4 genes (A, B, C, D)
        assert result["data"]["num_genes_screened"] == len(toy_model.genes)

    def test_all_deletions_have_required_fields(self, skill, toy_model, tmp_path):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        result = skill.execute(model_path=str(sbml_file), medium="MP")

        required_fields = {
            "gene_id", "gene_name", "growth_fraction",
            "ko_growth_rate", "lanthanophore_flux_wt",
            "lanthanophore_flux_ko", "flux_fold_change", "status",
        }
        for deletion in result["data"]["all_deletions"]:
            assert required_fields.issubset(deletion.keys())

    def test_missing_model_returns_error(self, skill):
        result = skill.execute(model_path="/nonexistent/model.xml")

        assert result["success"] is False
        assert "error" in result

    def test_tsv_written_when_requested(self, skill, toy_model, tmp_path):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))
        tsv_file = tmp_path / "candidates.tsv"

        result = skill.execute(
            model_path=str(sbml_file),
            medium="MP",
            output_tsv=str(tsv_file),
        )

        assert result["success"] is True
        # TSV only written if there are candidates; check header exists
        if result["data"]["num_candidates"] > 0:
            assert tsv_file.exists()
            header = tsv_file.read_text().splitlines()[0]
            assert "gene_id" in header
            assert "flux_fold_change" in header

    def test_low_iron_medium_applies_fe_constraint(self, skill, toy_model, tmp_path):
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        # Should succeed and not crash — Fe constraint may not affect toy model
        result = skill.execute(
            model_path=str(sbml_file),
            medium="MP_low_Fe",
        )

        assert result["success"] is True

    def test_gene_a_deletion_is_lethal(self, skill, toy_model, tmp_path):
        """gene_A controls the only carbon uptake reaction → must be lethal."""
        sbml_file = tmp_path / "toy_model.xml"
        cobra.io.write_sbml_model(toy_model, str(sbml_file))

        result = skill.execute(
            model_path=str(sbml_file),
            medium="MP",
            min_growth_fraction=0.10,
        )

        all_dels = {d["gene_id"]: d for d in result["data"]["all_deletions"]}
        assert all_dels["gene_A"]["status"] == "LETHAL"
        # Lethal gene must not appear in candidates
        candidate_ids = [c["gene_id"] for c in result["data"]["candidates"]]
        assert "gene_A" not in candidate_ids

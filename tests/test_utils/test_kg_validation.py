"""
Unit tests for KG-Microbe validation utilities.

Tests the critical validation methods that prevent over-trusting database results.
"""

import pytest
from microgrowagents.utils.kg_validation import KGValidationHelper, get_domain_expertise_sources


class TestKGValidationHelper:
    """Test suite for KGValidationHelper class."""

    @pytest.fixture
    def validator(self):
        """Create validator instance for tests."""
        return KGValidationHelper()

    # ==================== Test validate_ingredient_absence ====================

    def test_validate_ingredient_absence_trace_cofactor_pqq(self, validator):
        """
        Test PQQ absence is flagged as trace cofactor issue.

        Critical lesson from MP_plus_v2: PQQ found in 0/3,141 media but is
        ALREADY in MP-Nd-10 at 0.5 μM. Absence means "not tracked", not "not needed".
        """
        result = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM"
        )

        # Should be flagged as trace cofactor
        assert result['is_trace_cofactor'] is True, "PQQ should be detected as trace cofactor"

        # Absence should NOT be significant (database limitation)
        assert result['is_significant'] is False, "PQQ absence should not be significant"

        # Should have low confidence
        assert result['confidence'] in ['low', 'very_low'], f"Expected low/very_low confidence, got {result['confidence']}"

        # Should warn about trace cofactor limitation
        assert len(result['warnings']) > 0, "Should have warnings"
        assert "trace cofactor" in result['warnings'][0].lower(), "Should mention trace cofactor"

        # Should recommend genome validation
        assert len(result['recommendations']) > 0, "Should have recommendations"
        assert "genome" in result['recommendations'][0].lower(), "Should recommend genome query"

    def test_validate_ingredient_absence_with_current_formulation_pqq(self, validator):
        """
        Test PQQ absence when ALREADY in current formulation.

        Critical: If ingredient is in current formulation, absence in MediaDive
        is CRITICAL warning - means database doesn't track it.
        """
        result = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM",
            current_formulation={"PQQ": "0.5 μM", "citrate": "12 mM"}
        )

        # Should flag that it's in current formulation
        assert result['is_significant'] is False
        assert result['confidence'] == 'very_low', "Should have very low confidence"

        # Should have CRITICAL warning
        warnings_text = " ".join(result['warnings'])
        assert "CRITICAL" in warnings_text, "Should have CRITICAL warning"
        assert "ALREADY in current formulation" in warnings_text, "Should mention current formulation"

    def test_validate_ingredient_absence_trace_biotin(self, validator):
        """Test biotin (another trace cofactor) is flagged correctly."""
        result = validator.validate_ingredient_absence(
            ingredient="biotin",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.1,
            unit="μM"
        )

        assert result['is_trace_cofactor'] is True
        assert result['is_significant'] is False
        assert "trace cofactor" in result['warnings'][0].lower()

    def test_validate_ingredient_absence_non_trace_macronutrient(self, validator):
        """Test that macronutrients (mM range) are NOT flagged as trace."""
        result = validator.validate_ingredient_absence(
            ingredient="glucose",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=10,
            unit="mM"  # Millimolar, not micromolar
        )

        # Should NOT be flagged as trace
        assert result['is_trace_cofactor'] is False

        # Absence IS significant for macronutrients
        assert result['is_significant'] is True
        assert result['confidence'] == 'medium'

    def test_validate_ingredient_absence_moderate_presence(self, validator):
        """Test ingredient found in some media (moderate presence)."""
        result = validator.validate_ingredient_absence(
            ingredient="malate",
            mediadive_count=12,
            total_media=3141,
            typical_concentration=5,
            unit="mM"
        )

        # Should be significant and high confidence
        assert result['is_significant'] is True
        assert result['confidence'] == 'high'

        # Should have coverage info
        assert result['mediadive_coverage'] == "12/3141"

    def test_validate_ingredient_absence_high_presence(self, validator):
        """Test ingredient found in many media (citrate case: 37 media)."""
        result = validator.validate_ingredient_absence(
            ingredient="citrate",
            mediadive_count=37,
            total_media=3141,
            typical_concentration=12,
            unit="mM"
        )

        assert result['is_significant'] is True
        assert result['confidence'] == 'high'
        assert result['mediadive_coverage'] == "37/3141"

    # ==================== Test validate_chelation_decision ====================

    def test_validate_chelation_citrate_nd_increase_rejected(self, validator):
        """
        Test citrate increase for Nd³⁺ is REJECTED.

        Critical lesson from MP_plus_v2: Agent recommended increasing citrate
        from 12 mM to 15-25 mM, but this WORSENS over-chelation, reducing
        Nd bioavailability for cellular uptake.
        """
        result = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=20,
            unit="mM",
            rationale="Increase citrate from 12 mM to 20 mM to prevent Nd-phosphate precipitation"
        )

        # Should NOT be approved
        assert result['approved'] is False, "Citrate increase should be rejected"

        # Should require expert review
        assert result['requires_expert_review'] is True, "Should require expert review"

        # Should have concerns about over-chelation
        concerns_text = " ".join(result['concerns'])
        assert "REJECTED" in concerns_text, "Should explicitly reject increase"
        assert "over-chelation" in concerns_text.lower(), "Should mention over-chelation"
        assert "UNAVAILABLE" in concerns_text or "unavailable" in concerns_text.lower(), "Should mention unavailability"

        # Should suggest alternatives
        assert len(result['alternative_chelators']) > 0, "Should suggest alternative chelators"
        alternatives_text = " ".join(result['alternative_chelators'])
        assert "malate" in alternatives_text.lower(), "Should suggest malate as alternative"

    def test_validate_chelation_citrate_lanthanides(self, validator):
        """Test citrate is flagged for all lanthanides (La, Ce, Pr, Nd)."""
        lanthanides = ["La³⁺", "Ce³⁺", "Pr³⁺", "Nd³⁺"]

        for lanthanide in lanthanides:
            result = validator.validate_chelation_decision(
                ingredient="citrate",
                metal_ion=lanthanide,
                proposed_concentration=15,
                unit="mM",
                rationale="Increase citrate to prevent precipitation"
            )

            assert result['requires_expert_review'] is True, f"Should flag citrate for {lanthanide}"
            concerns_text = " ".join(result['concerns'])
            assert "lanthanide" in concerns_text.lower() or lanthanide in concerns_text, \
                f"Should mention lanthanides for {lanthanide}"

    def test_validate_chelation_edta_very_strong(self, validator):
        """Test EDTA is flagged as very strong chelator."""
        result = validator.validate_chelation_decision(
            ingredient="EDTA",
            metal_ion="Fe³⁺",
            proposed_concentration=1,
            unit="mM",
            rationale="Add EDTA to prevent metal precipitation"
        )

        # Should flag as strong chelator in concerns
        # Note: Expert review is mainly triggered for lanthanides
        concerns_text = " ".join(result['concerns'])
        assert "STRONG CHELATOR" in concerns_text, "Should identify as strong chelator"
        assert "Very strong" in concerns_text or "Extremely strong" in concerns_text, \
            "Should note strength"

        # For lanthanides, EDTA should require expert review
        result_lanthanide = validator.validate_chelation_decision(
            ingredient="EDTA",
            metal_ion="Nd³⁺",
            proposed_concentration=1,
            unit="mM",
            rationale="Add EDTA"
        )
        assert result_lanthanide['requires_expert_review'] is True, \
            "EDTA with lanthanides should require expert review"

    def test_validate_chelation_weak_chelator_approved(self, validator):
        """Test weak chelators (malate, succinate) are not flagged."""
        # Test malate (weak chelator)
        result = validator.validate_chelation_decision(
            ingredient="malate",
            metal_ion="Nd³⁺",
            proposed_concentration=10,
            unit="mM",
            rationale="Use malate as weaker alternative to citrate"
        )

        # Malate is not in STRONG_CHELATORS, so should not require expert review
        # (approved should be True since requires_expert_review is False)
        assert result['approved'] is True, "Weak chelators should be approved"

    def test_validate_chelation_precipitation_vs_bioavailability_tradeoff(self, validator):
        """Test trade-off detection between precipitation and bioavailability."""
        result = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=12,
            unit="mM",
            rationale="Citrate prevents Nd-phosphate precipitation while maintaining solubility"
        )

        # Should detect trade-off
        concerns_text = " ".join(result['concerns'])
        assert "trade-off" in concerns_text.lower() or "compromise" in concerns_text.lower(), \
            "Should detect precipitation vs bioavailability trade-off"

    # ==================== Test validate_biosynthesis_claim ====================

    def test_validate_biosynthesis_no_genome_query_rejected(self, validator):
        """
        Test biosynthesis claim without genome query is REJECTED.

        Critical lesson from MP_plus_v2: Agent claimed PQQ was "likely biosynthesized,
        not required" based solely on MediaDive absence (0/3,141), without querying genome.
        """
        result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            mediadive_count=0,
            genome_query_performed=False,
            biosynthesis_genes_found=None
        )

        # Claim should NOT be valid
        assert result['claim_valid'] is False, "Claim without genome query should be invalid"

        # Should have no confidence
        assert result['confidence'] == 'none', "Should have no confidence without genome query"

        # Should require genome validation
        assert len(result['required_actions']) > 0, "Should have required actions"
        actions_text = " ".join(result['required_actions'])
        assert "MISSING VALIDATION" in actions_text, "Should flag missing validation"
        assert "genome" in actions_text.lower(), "Should mention genome query needed"

    def test_validate_biosynthesis_genes_found_claim_valid(self, validator):
        """Test biosynthesis claim is VALID when genes are found."""
        result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            mediadive_count=0,
            genome_query_performed=True,
            biosynthesis_genes_found=["pqqA", "pqqB", "pqqC", "pqqD", "pqqE"]
        )

        # Claim should be valid
        assert result['claim_valid'] is True, "Claim should be valid when genes found"

        # Should have high confidence
        assert result['confidence'] == 'high', "Should have high confidence with gene evidence"

        # Should acknowledge genome validation
        assert result['genome_validated'] is True

    def test_validate_biosynthesis_genes_not_found_claim_invalid(self, validator):
        """Test biosynthesis claim is INVALID when NO genes found."""
        result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            mediadive_count=0,
            genome_query_performed=True,
            biosynthesis_genes_found=[]  # NO genes found
        )

        # Claim should be invalid
        assert result['claim_valid'] is False, "Claim should be invalid when no genes found"

        # Should have high confidence in the negative result
        assert result['confidence'] == 'high', "Should have high confidence in negative result"

        # Should warn that supplementation is REQUIRED
        actions_text = " ".join(result['required_actions'])
        assert "CANNOT biosynthesize" in actions_text or "NO" in actions_text, \
            "Should indicate organism cannot biosynthesize"
        assert "REQUIRED" in actions_text, "Should indicate supplementation required"

    def test_validate_biosynthesis_mediadive_absence_warning(self, validator):
        """Test warning about MediaDive absence not proving biosynthesis."""
        result = validator.validate_biosynthesis_claim(
            ingredient="biotin",
            mediadive_count=0,  # Not found in MediaDive
            genome_query_performed=True,
            biosynthesis_genes_found=["bioA", "bioB"]
        )

        # Should warn that MediaDive absence doesn't prove biosynthesis
        actions_text = " ".join(result['required_actions'])
        assert "0 MediaDive" in actions_text or "MediaDive" in actions_text, \
            "Should mention MediaDive limitation"

    # ==================== Test validate_current_formulation_analysis ====================

    def test_validate_current_formulation_remove_high_risk(self, validator):
        """
        Test removing ingredient from current formulation is HIGH RISK.

        Critical: If ingredient is in current formulation, removal needs strong justification.
        """
        result = validator.validate_current_formulation_analysis(
            ingredient="PQQ",
            action="remove",
            current_formulation={"PQQ": "0.5 μM", "citrate": "12 mM"},
            current_performance={"Nd_depletion": 92}
        )

        # Should be high risk
        assert result['risk_level'] == 'high', "Removal should be high risk"

        # Should NOT be justified initially
        assert result['justified'] is False, "Removal should not be automatically justified"

        # Should require analysis
        assert len(result['analysis_required']) > 0, "Should require analysis"
        analysis_text = " ".join(result['analysis_required'])
        assert "HIGH RISK" in analysis_text, "Should flag high risk"
        assert "WHY" in analysis_text, "Should ask why it was included"

    def test_validate_current_formulation_increase_with_suboptimal_performance(self, validator):
        """Test increasing ingredient when performance is suboptimal."""
        result = validator.validate_current_formulation_analysis(
            ingredient="citrate",
            action="increase",
            current_formulation={"citrate": "12 mM"},
            current_performance={"Nd_depletion": 92}  # <95% target
        )

        # Should be medium risk
        assert result['risk_level'] == 'medium', "Increase should be medium risk"

        # Should require investigation
        analysis_text = " ".join(result['analysis_required'])
        assert "INVESTIGATE" in analysis_text or "investigate" in analysis_text.lower(), \
            "Should recommend investigation"
        assert "COMPROMISE" in analysis_text or "compromise" in analysis_text.lower(), \
            "Should mention current level may be compromise"

    def test_validate_current_formulation_add_new_low_risk(self, validator):
        """Test adding NEW ingredient (not in current) is LOW RISK."""
        result = validator.validate_current_formulation_analysis(
            ingredient="malate",
            action="add",
            current_formulation={"citrate": "12 mM", "PQQ": "0.5 μM"},
            current_performance={"Nd_depletion": 92}
        )

        # Should be low risk
        assert result['risk_level'] == 'low', "Adding new ingredient should be low risk"

        # Should be justified
        assert result['justified'] is True, "Adding new should be justified"

        # Should indicate it's not in current
        assert result['ingredient_in_current'] is False

    # ==================== Test generate_validation_report ====================

    def test_generate_validation_report_pqq_complete(self, validator):
        """Test comprehensive validation report for PQQ case."""
        mediadive_results = {
            'count': 0,
            'total_media': 3141,
            'min_conc': None,
            'max_conc': None,
            'avg_conc': 0.5,
            'unit': 'μM'
        }

        genome_results = {
            'genes_found': 0,
            'gene_names': []
        }

        current_formulation = {"PQQ": "0.5 μM", "citrate": "12 mM"}

        report = validator.generate_validation_report(
            ingredient="PQQ",
            mediadive_results=mediadive_results,
            genome_results=genome_results,
            current_formulation=current_formulation,
            proposed_action="remove"
        )

        # Should be markdown format
        assert "# Validation Report: PQQ" in report, "Should have markdown header"

        # Should include sections
        assert "## MediaDive Evidence" in report, "Should have MediaDive section"
        assert "## ⚠️ Validation Warnings" in report, "Should have warnings section"
        assert "## 🧬 Genome Validation" in report, "Should have genome section"
        assert "## 🔬 Current Formulation Analysis" in report, "Should have formulation section"
        assert "## 📋 Recommendations" in report, "Should have recommendations section"

        # Should include key information
        assert "0 media" in report, "Should show MediaDive count"
        assert "CANNOT biosynthesize" in report, "Should indicate no biosynthesis genes"
        assert "HIGH" in report, "Should show high risk level"
        assert "trace cofactor" in report.lower(), "Should mention trace cofactor"

    def test_generate_validation_report_citrate_chelation(self, validator):
        """Test validation report for citrate chelation case."""
        mediadive_results = {
            'count': 37,
            'total_media': 3141,
            'min_conc': 0.01,
            'max_conc': 150,
            'avg_conc': 5.05,
            'unit': 'g/L'
        }

        report = validator.generate_validation_report(
            ingredient="citrate",
            mediadive_results=mediadive_results,
            current_formulation={"citrate": "12 mM"},
            proposed_action="increase"
        )

        # Should show MediaDive evidence
        assert "37 media" in report, "Should show media count"

        # Should show current formulation analysis
        assert "MEDIUM" in report or "medium" in report.lower(), "Should indicate risk level"

    # ==================== Test _is_trace_ingredient ====================

    def test_is_trace_ingredient_by_name_pqq(self, validator):
        """Test PQQ is detected as trace ingredient by name."""
        is_trace = validator._is_trace_ingredient(
            ingredient="PQQ",
            concentration=None,
            unit=None
        )
        assert is_trace is True, "PQQ should be detected by name"

    def test_is_trace_ingredient_by_concentration_micromolar(self, validator):
        """Test trace detection by concentration (<10 μM)."""
        is_trace = validator._is_trace_ingredient(
            ingredient="unknown_cofactor",
            concentration=0.5,
            unit="μM"
        )
        assert is_trace is True, "Should be detected by concentration"

    def test_is_trace_ingredient_millimolar_not_trace(self, validator):
        """Test millimolar concentrations are NOT trace."""
        is_trace = validator._is_trace_ingredient(
            ingredient="glucose",
            concentration=10,
            unit="mM"
        )
        assert is_trace is False, "Millimolar should not be trace"

    def test_is_trace_ingredient_high_micromolar_not_trace(self, validator):
        """Test high micromolar (>10 μM) is NOT trace."""
        is_trace = validator._is_trace_ingredient(
            ingredient="some_nutrient",
            concentration=50,
            unit="μM"
        )
        assert is_trace is False, "High micromolar should not be trace"


class TestDomainExpertiseSources:
    """Test domain expertise sources function."""

    def test_get_domain_expertise_sources(self):
        """Test domain expertise sources are returned correctly."""
        sources = get_domain_expertise_sources()

        # Should have required keys
        assert 'papers_repository' in sources, "Should have papers repository"
        assert 'web_search_available' in sources, "Should have web search flag"
        assert 'expert_review_process' in sources, "Should have expert review process"
        assert 'recommended_sources' in sources, "Should have recommended sources"

        # Should have at least 3 recommended sources
        assert len(sources['recommended_sources']) >= 3, "Should have multiple recommended sources"

        # Papers repository should be a Path
        from pathlib import Path
        assert isinstance(sources['papers_repository'], Path), "Papers repository should be Path"


# ==================== Integration-like tests ====================

class TestValidationWorkflows:
    """Test complete validation workflows combining multiple methods."""

    @pytest.fixture
    def validator(self):
        """Create validator instance."""
        return KGValidationHelper()

    def test_workflow_pqq_complete_validation(self, validator):
        """
        Complete validation workflow for PQQ case from MP_plus_v2.

        Simulates the full validation process:
        1. Check MediaDive (0 found)
        2. Check if trace cofactor (yes)
        3. Check current formulation (present)
        4. Check biosynthesis (no genes)
        5. Generate report
        """
        # Step 1: Check ingredient absence
        absence_result = validator.validate_ingredient_absence(
            ingredient="PQQ",
            mediadive_count=0,
            total_media=3141,
            typical_concentration=0.5,
            unit="μM",
            current_formulation={"PQQ": "0.5 μM", "citrate": "12 mM"}
        )

        assert absence_result['is_trace_cofactor'] is True
        assert absence_result['confidence'] == 'very_low'

        # Step 2: Check biosynthesis claim
        biosynthesis_result = validator.validate_biosynthesis_claim(
            ingredient="PQQ",
            mediadive_count=0,
            genome_query_performed=True,
            biosynthesis_genes_found=[]  # No genes found
        )

        assert biosynthesis_result['claim_valid'] is False
        assert "CANNOT biosynthesize" in " ".join(biosynthesis_result['required_actions'])

        # Step 3: Check current formulation
        formulation_result = validator.validate_current_formulation_analysis(
            ingredient="PQQ",
            action="remove",
            current_formulation={"PQQ": "0.5 μM"},
            current_performance={"Nd_depletion": 92}
        )

        assert formulation_result['risk_level'] == 'high'
        assert formulation_result['justified'] is False

        # Step 4: Generate comprehensive report
        report = validator.generate_validation_report(
            ingredient="PQQ",
            mediadive_results={
                'count': 0,
                'total_media': 3141,
                'avg_conc': 0.5,
                'unit': 'μM'
            },
            genome_results={'genes_found': 0},
            current_formulation={"PQQ": "0.5 μM"},
            proposed_action="remove"
        )

        assert "VERY_LOW" in report or "very_low" in report.lower()
        assert "HIGH" in report  # Risk level

    def test_workflow_citrate_chelation_validation(self, validator):
        """
        Complete validation workflow for citrate chelation case from MP_plus_v2.

        Validates the decision to increase citrate for Nd³⁺.
        """
        # Step 1: Validate chelation decision
        chelation_result = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=20,
            unit="mM",
            rationale="Increase citrate from 12 mM to 20 mM to prevent Nd-phosphate precipitation"
        )

        assert chelation_result['approved'] is False
        assert chelation_result['requires_expert_review'] is True
        assert len(chelation_result['alternative_chelators']) > 0

        # Step 2: Check current formulation
        formulation_result = validator.validate_current_formulation_analysis(
            ingredient="citrate",
            action="increase",
            current_formulation={"citrate": "12 mM"},
            current_performance={"Nd_depletion": 92}
        )

        assert formulation_result['risk_level'] == 'medium'

        # Alternative: Test reduction instead
        reduction_chelation = validator.validate_chelation_decision(
            ingredient="citrate",
            metal_ion="Nd³⁺",
            proposed_concentration=8,
            unit="mM",
            rationale="Reduce citrate from 12 mM to 8 mM to improve Nd bioavailability"
        )

        # Reduction might still flag for expert review, but should not have "REJECTED"
        concerns_text = " ".join(reduction_chelation.get('concerns', []))
        # Should not explicitly reject reduction
        assert "REJECTED" not in concerns_text or "increase" in reduction_chelation.get('rationale', '').lower()


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])

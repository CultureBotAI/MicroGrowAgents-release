"""Regression tests for AM1 curated model gene-reaction rules (#1207)."""

from __future__ import annotations

import cobra
from cobra import Metabolite

import scripts.build_am1_curated_v1 as am1_builder


def _minimal_scaffold() -> cobra.Model:
    """Create a minimal COBRA model containing the core2 metabolites referenced by build()."""
    model = cobra.Model("minimal_am1_scaffold")
    core_metabolites = [
        ("b2coa_c", "c"),
        ("co2_c", "c"),
        ("h_c", "c"),
        ("nadph_c", "c"),
        ("nadp_c", "c"),
        ("h2o_c", "c"),
        ("glx_c", "c"),
        ("ppcoa_c", "c"),
        ("nad_c", "c"),
        ("nadh_c", "c"),
        ("meoh_e", "e"),
        ("meoh_c", "c"),
        ("fald_c", "c"),
        ("o2_c", "c"),
        ("ca2_c", "c"),
        ("atp_c", "c"),
        ("tyr__L_c", "c"),
        ("glu__L_c", "c"),
        ("amp_c", "c"),
        ("pi_c", "c"),
    ]
    model.add_metabolites(
        [Metabolite(mid, name=mid, compartment=comp) for mid, comp in core_metabolites]
    )
    return model


def test_am1_curated_gene_rules_match_refseq_and_irp911() -> None:
    """Verify all 10 curated AM1 GPRs match RefSeq GCF_000022685.1 and iRP911 v1.1 (#1207)."""
    model = _minimal_scaffold()
    am1_builder.build(model)

    expected_gprs = {
        "AM1_CCR": "META1_0178",
        "AM1_EMC_EPI": "META1_2520",
        "AM1_ECM": "META1_0180",
        "AM1_MCD": "META1_4847",
        "AM1_MCH": "META1_3384",
        "AM1_MCL": "META1_1733",
        "AM1_PQQ_BIOSYNTH": (
            "META1_1752 and META1_1750 and META1_1749 and "
            "META1_1748 and META1_1747 and META1_2956"
        ),
        "AM1_MxaF_MDH": "META1_4538",
        "AM1_ND3tpp": "META1_1745",
        "AM1_XoxF_MDH": "META1_1740",
    }

    for rxn_id, expected_rule in expected_gprs.items():
        rxn = model.reactions.get_by_id(rxn_id)
        assert rxn.gene_reaction_rule == expected_rule, rxn_id

    # Ensure none of the 8 previously misassigned locus tags remain in the model.
    wrong_tags = {
        "META1_2174",
        "META1_1149",
        "META1_3741",
        "META1_1830",
        "META1_3683",
        "META1_2161",
        "META1_2162",
        "META1_2163",
        "META1_2164",
        "META1_2165",
        "META1_2166",
        "META1_4534",
        "META1_2169",
    }
    assert wrong_tags.isdisjoint({gene.id for gene in model.genes})


def test_am1_evaluate_scenarios_reports_indeterminate_on_nan_or_none_objective(
    monkeypatch,
) -> None:
    """Verify evaluate_scenarios reports indeterminate rather than optimal zero growth on NaN/None objectives."""
    from types import SimpleNamespace

    model = _minimal_scaffold()
    am1_builder.build(model)

    solutions = iter(
        [
            SimpleNamespace(
                status="optimal",
                objective_value=float("nan"),
                fluxes={"AM1_MxaF_MDH": 7.0, "AM1_XoxF_MDH": 0.0, "EX_meoh_e": -7.0},
            ),
            SimpleNamespace(
                status="optimal",
                objective_value=None,
                fluxes={"AM1_MxaF_MDH": 7.0, "AM1_XoxF_MDH": 0.0, "EX_meoh_e": -7.0},
            ),
            SimpleNamespace(
                status="optimal",
                objective_value=0.36,
                fluxes={
                    "AM1_MxaF_MDH": 0.0,
                    "AM1_XoxF_MDH": float("nan"),
                    "EX_meoh_e": -7.0,
                },
            ),
            SimpleNamespace(
                status="infeasible",
                objective_value=0.0,
                fluxes={},
            ),
            SimpleNamespace(
                status="optimal",
                objective_value=0.36,
                fluxes={"AM1_MxaF_MDH": 7.0, "AM1_XoxF_MDH": 0.0, "EX_meoh_e": -7.0},
            ),
        ]
    )
    monkeypatch.setattr(model, "optimize", lambda: next(solutions))

    scenarios = am1_builder.evaluate_scenarios(model)

    for key in (
        "A_minimal_methanol_no_Nd",
        "B_minimal_methanol_with_Nd",
        "C_MxaF_knockout_Nd_only",
    ):
        assert scenarios[key]["fba_status"] == "indeterminate", key
        assert scenarios[key]["growth_rate"] is None, key
        assert scenarios[key]["AM1_MxaF_MDH_flux"] is None, key
        assert scenarios[key]["AM1_XoxF_MDH_flux"] is None, key
        assert scenarios[key]["meoh_uptake"] is None, key

    assert scenarios["D_both_MDHs_blocked"]["fba_status"] == "infeasible"
    assert scenarios["D_both_MDHs_blocked"]["growth_rate"] == 0.0

    assert scenarios["E_round3_baseline_Ca_only"]["fba_status"] == "optimal"
    assert scenarios["E_round3_baseline_Ca_only"]["growth_rate"] == 0.36
    assert scenarios["E_round3_baseline_Ca_only"]["AM1_MxaF_MDH_flux"] == 7.0


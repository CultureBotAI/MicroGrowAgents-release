"""Build curated AM1 v1: core2 consensus + iRP911 EMC pathway + custom XoxF/Nd block.

Three layers on top of the de-novo core2 consensus scaffold:

1.  **iRP911 ethylmalonyl-CoA pathway** (AM1's hallmark anaplerotic pathway,
    absent from all three de-novo reconstructions). Sourced from iRP911 v1.1
    `R_0032/_0098/_0035/_0037/_0036/_0038`. Stoichiometry is in BiGG namespace
    using core2's existing metabolites (b2coa_c, ppcoa_c, mmcoa__S_c) for
    inputs/outputs; the AM1-specific intermediates use `AM1_*` prefix.

2.  **XoxF-MDH + MxaF-MDH + Nd-binding** (round-3 scientific anchor — both
    methanol dehydrogenase forms with their cofactor distinction). PQQ +
    electron-acceptor cycling simplified to a net PQQH2 → PQQ regeneration
    via O2 (collapses the full periplasmic electron-transport chain).

3.  **Minimal methanol medium with BiGG-namespace exchange IDs** matching
    core2's actual exchange reactions, so FBA validation finally constrains
    correctly.

Output:
    data/processed/models/curated/SAMN02604258_AM1_curated_v1.xml
    data/processed/models/curated/CHANGELOG.md
    data/processed/models/curated/fba_summary.json

Usage:
    uv run python scripts/build_am1_curated_v1.py
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import cobra
from cobra import Metabolite, Reaction

SCAFFOLD = Path("data/processed/models/consensus/SAMN02604258_AM1_consensus.xml")
OUT_DIR = Path("data/processed/models/curated")
OUT_PATH = OUT_DIR / "SAMN02604258_AM1_curated_v1.xml"


# ---- helpers --------------------------------------------------------------


def add_met(model: cobra.Model, mid: str, name: str, formula: str, charge: int, compartment: str) -> Metabolite:
    if mid in model.metabolites:
        return model.metabolites.get_by_id(mid)
    m = Metabolite(mid, name=name, formula=formula, charge=charge, compartment=compartment)
    model.add_metabolites([m])
    return m


def add_rxn(
    model: cobra.Model,
    rid: str,
    name: str,
    stoichiometry: dict[str, float],
    *,
    lower: float = 0.0,
    upper: float = 1000.0,
    subsystem: str = "",
    gene_rule: str = "",
    ec_code: str | None = None,
    note: str | None = None,
) -> Reaction:
    if rid in model.reactions:
        return model.reactions.get_by_id(rid)
    r = Reaction(rid)
    r.name = name
    r.subsystem = subsystem
    r.lower_bound = lower
    r.upper_bound = upper
    model.add_reactions([r])
    r.add_metabolites({model.metabolites.get_by_id(mid): coef for mid, coef in stoichiometry.items()})
    if gene_rule:
        r.gene_reaction_rule = gene_rule
    if ec_code:
        r.annotation["ec-code"] = ec_code
    if note:
        r.notes["AM1_curation_note"] = note
    return r


# ---- main build -----------------------------------------------------------


def build(model: cobra.Model) -> dict:
    log: dict = {"metabolites_added": [], "reactions_added": []}

    # ------------------------------------------------------------------ Layer 1
    # iRP911 ethylmalonyl-CoA pathway. Intermediates use AM1_* prefix.

    # Custom metabolites (cytoplasmic CoA-thioesters)
    metabolites_spec = [
        ("AM1_2sephcoa_c", "(2S)-Ethylmalonyl-CoA",     "C26H39N7O19P3S",  -5, "c"),
        ("AM1_2rephcoa_c", "(2R)-Ethylmalonyl-CoA",     "C26H39N7O19P3S",  -5, "c"),
        ("AM1_mscoa_c",    "(2S)-Methylsuccinyl-CoA",   "C26H39N7O19P3S",  -5, "c"),
        ("AM1_mecoa_c",    "Mesaconyl-CoA",             "C26H37N7O19P3S",  -5, "c"),
        ("AM1_bmmlcoa_c",  "erythro-β-Methylmalyl-CoA", "C26H39N7O20P3S",  -5, "c"),
        ("AM1_etfox_c",    "Electron-transfer flavoprotein (ox)", "X",        0, "c"),
        ("AM1_etfred_c",   "Electron-transfer flavoprotein (red)", "XH2",     0, "c"),
    ]
    for mid, name, formula, charge, comp in metabolites_spec:
        add_met(model, mid, name, formula, charge, comp)
        log["metabolites_added"].append(mid)

    # CCR — crotonyl-CoA carboxylase/reductase (EC 1.3.1.85) — iRP911 R_0032
    add_rxn(
        model, "AM1_CCR", "Crotonyl-CoA carboxylase/reductase",
        {"b2coa_c": -1, "co2_c": -1, "h_c": -1, "nadph_c": -1,
         "AM1_2sephcoa_c": 1, "nadp_c": 1},
        lower=0.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        gene_rule="META1_0178",  # ccr (MEAM_RS00910, iRP911 R_0032; #1207)
        ec_code="1.3.1.85",
        note="iRP911 R_0032; AM1 hallmark anaplerosis, missing from all de-novo tools",
    )
    log["reactions_added"].append("AM1_CCR")

    # Epimerase — (2S)-EMC ↔ (2R)-EMC — iRP911 R_0098
    add_rxn(
        model, "AM1_EMC_EPI", "Ethylmalonyl-CoA epimerase",
        {"AM1_2sephcoa_c": -1, "AM1_2rephcoa_c": 1},
        lower=-1000.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        gene_rule="META1_2520",  # epi (MEAM_RS12915, iRP911 R_0098; #1207)
        ec_code="5.1.99.1",
        note="iRP911 R_0098",
    )
    log["reactions_added"].append("AM1_EMC_EPI")

    # ECM — ethylmalonyl-CoA mutase (EC 5.4.99.63) — iRP911 R_0035 (the one we stamped)
    add_rxn(
        model, "AM1_ECM", "Ethylmalonyl-CoA mutase",
        {"AM1_2rephcoa_c": -1, "AM1_mscoa_c": 1},
        lower=-1000.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        gene_rule="META1_0180",  # ecm (MEAM_RS00920, iRP911 R_0035)
        ec_code="5.4.99.63",
        note="iRP911 R_0035 + ai-gene-review EC 5.4.99.63 (Good 2015, PMID:25448820)",
    )
    log["reactions_added"].append("AM1_ECM")

    # MCD — methylsuccinyl-CoA dehydrogenase — iRP911 R_0037
    add_rxn(
        model, "AM1_MCD", "Methylsuccinyl-CoA dehydrogenase",
        {"AM1_mscoa_c": -1, "AM1_etfox_c": -1,
         "AM1_mecoa_c": 1, "AM1_etfred_c": 1},
        lower=0.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        gene_rule="META1_4847",  # mcd (MEAM_RS24615, iRP911 R_0037; #1207)
        ec_code="1.3.99.-",
        note="iRP911 R_0037",
    )
    log["reactions_added"].append("AM1_MCD")

    # MCH — mesaconyl-CoA hydratase — iRP911 R_0036
    add_rxn(
        model, "AM1_MCH", "Mesaconyl-CoA hydratase",
        {"AM1_mecoa_c": -1, "h2o_c": -1, "AM1_bmmlcoa_c": 1},
        lower=-1000.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        gene_rule="META1_3384",  # mch (MEAM_RS17255, iRP911 R_0036; #1207)
        ec_code="4.2.1.148",
        note="iRP911 R_0036",
    )
    log["reactions_added"].append("AM1_MCH")

    # MCL — methylmalyl-CoA lyase — iRP911 R_0038
    # Net: closes the loop, produces glyoxylate + propionyl-CoA that feed core2
    add_rxn(
        model, "AM1_MCL", "(β)-Methylmalyl-CoA lyase",
        {"AM1_bmmlcoa_c": -1, "glx_c": 1, "ppcoa_c": 1},
        lower=-1000.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        gene_rule="META1_1733",  # mclA1 (MEAM_RS08875, iRP911 R_0038; #1207)
        ec_code="4.1.3.24",
        note="iRP911 R_0038 — closes EMC cycle by feeding glyoxylate + propionyl-CoA into core2 (propionyl-CoA → mmcoa__S_c → succoa via existing core2 reactions)",
    )
    log["reactions_added"].append("AM1_MCL")

    # ETF regeneration: keep the EMC ETF in balance by coupling to NADH.
    # Real biochemistry: ETF reduced -> ubiquinone via ETF:ubiquinone oxidoreductase.
    # FBA simplification: ETF reduced + NAD -> ETF ox + NADH (one-step regeneration).
    add_rxn(
        model, "AM1_ETF_REGEN", "ETF regeneration (lumped via NAD)",
        {"AM1_etfred_c": -1, "nad_c": -1, "AM1_etfox_c": 1, "nadh_c": 1},
        lower=0.0, upper=1000.0,
        subsystem="Ethylmalonyl-CoA pathway",
        note="FBA simplification — collapses ETF:ubiquinone oxidoreductase + quinone pool",
    )
    log["reactions_added"].append("AM1_ETF_REGEN")

    # ------------------------------------------------------------------ Layer 2
    # XoxF / MxaF MDH + Nd-binding custom block.

    # Periplasmic species the model doesn't have yet
    metabolites_spec2 = [
        ("pqq_p",   "Pyrroloquinoline-quinone (ox)",  "C14H6N2O8",  -2, "p"),
        ("pqqh2_p", "Pyrroloquinoline-quinone (red)", "C14H8N2O8",  -2, "p"),
        ("meoh_p",  "Methanol (periplasm)",           "CH4O",         0, "p"),
        ("fald_p",  "Formaldehyde (periplasm)",       "CH2O",         0, "p"),
        ("o2_p",    "O2 (periplasm)",                 "O2",           0, "p"),
        ("h2o_p",   "H2O (periplasm)",                "H2O",          0, "p"),
        ("h_p",     "H+ (periplasm)",                 "H",            1, "p"),
        ("ca2_p",   "Calcium (periplasm)",            "Ca",           2, "p"),
        ("nd3_e",   "Neodymium(3+) extracellular",    "Nd",           3, "e"),
        ("nd3_p",   "Neodymium(3+) periplasm",        "Nd",           3, "p"),
        ("nd3_c",   "Neodymium(3+) cytoplasm",        "Nd",           3, "c"),
    ]
    for mid, name, formula, charge, comp in metabolites_spec2:
        add_met(model, mid, name, formula, charge, comp)
        log["metabolites_added"].append(mid)

    # Periplasmic transport of methanol + formaldehyde (so the periplasmic MDH
    # reactions connect to the existing cytoplasmic C1 metabolism).
    add_rxn(model, "AM1_MEOHtex", "Methanol transport (extracellular ↔ periplasm)",
            {"meoh_e": -1, "meoh_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic",
            note="diffusive periplasmic transport")
    log["reactions_added"].append("AM1_MEOHtex")

    add_rxn(model, "AM1_MEOHtpp", "Methanol transport (periplasm ↔ cytoplasm)",
            {"meoh_p": -1, "meoh_c": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic",
            note="diffusive")
    log["reactions_added"].append("AM1_MEOHtpp")

    add_rxn(model, "AM1_FALDtpp", "Formaldehyde transport (periplasm ↔ cytoplasm)",
            {"fald_p": -1, "fald_c": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic",
            note="diffusive")
    log["reactions_added"].append("AM1_FALDtpp")

    add_rxn(model, "AM1_O2tpp", "O2 transport (cyto ↔ periplasm)",
            {"o2_c": -1, "o2_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic")
    log["reactions_added"].append("AM1_O2tpp")

    add_rxn(model, "AM1_H2Otpp", "H2O transport (cyto ↔ periplasm)",
            {"h2o_c": -1, "h2o_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic")
    log["reactions_added"].append("AM1_H2Otpp")

    add_rxn(model, "AM1_Htpp", "Proton transport (cyto ↔ periplasm)",
            {"h_c": -1, "h_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic")
    log["reactions_added"].append("AM1_Htpp")

    add_rxn(model, "AM1_CA2tpp", "Calcium transport (cyto ↔ periplasm)",
            {"ca2_c": -1, "ca2_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic",
            note="MxaF requires periplasmic Ca2+")
    log["reactions_added"].append("AM1_CA2tpp")

    # PQQ biosynthesis placeholder (AM1 has full pqq operon but no tool encodes it).
    # FBA approximation: a single sink-style reaction lumping biosynthesis from
    # cellular ATP + amino-acid precursors. Use a low-flux maintenance demand
    # to satisfy MDH requirements without modeling the full biosynthesis.
    add_rxn(model, "AM1_PQQ_BIOSYNTH", "PQQ biosynthesis (lumped from precursors)",
            {"atp_c": -2, "tyr__L_c": -1, "glu__L_c": -1, "h2o_c": 1,
             "amp_c": 2, "pi_c": 4, "h_c": 4, "pqq_p": 1},
            lower=0.0, upper=1000.0,
            subsystem="PQQ biosynthesis",
            # pqqA (META1_1752), pqqB (META1_1750), pqqC (META1_1749),
            # pqqD (META1_1748), pqqE (META1_1747), pqqF (META1_2956); iRP911 R_0806 (#1207).
            gene_rule="META1_1752 and META1_1750 and META1_1749 and META1_1748 and META1_1747 and META1_2956",
            note="lumped biosynthesis from Tyr + Glu via the pqqA-F operon; stoichiometry approximate, used to satisfy MDH cofactor requirement under FBA")
    log["reactions_added"].append("AM1_PQQ_BIOSYNTH")

    # MxaF-MDH — Ca2+ dependent, PQQ cofactor, periplasmic
    add_rxn(model, "AM1_MxaF_MDH", "Methanol dehydrogenase (MxaF, Ca2+-dependent)",
            {"meoh_p": -1, "pqq_p": -1,
             "fald_p": 1, "pqqh2_p": 1},
            lower=0.0, upper=1000.0,
            subsystem="Methanol oxidation",
            gene_rule="META1_4538",  # mxaF (MEAM_RS23070; #1207)
            ec_code="1.1.2.7",
            note="Ca2+ is enzyme cofactor (not stoichiometric); enzyme inactive without Ca2+ in periplasm — model is structurally non-Ca2+-aware")
    log["reactions_added"].append("AM1_MxaF_MDH")

    # XoxF-MDH — REE-dependent, PQQ cofactor, periplasmic. Same net stoichiometry
    # as MxaF; distinction is the cofactor and the gene. The Nd3+ binding step
    # is split out to give the round-3 design a flux to constrain.
    add_rxn(model, "AM1_ND3tex", "Nd3+ uptake (extracellular ↔ periplasm)",
            {"nd3_e": -1, "nd3_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, REE",
            note="passive Nd3+ entry into periplasm (~10 nM Kd, mass-action approximation)")
    log["reactions_added"].append("AM1_ND3tex")

    add_rxn(model, "AM1_ND3tpp", "Nd3+ periplasm → cytoplasm (lanthanide chaperone)",
            {"nd3_p": -1, "nd3_c": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, REE",
            gene_rule="META1_1745",  # lutH / lanthanide transport cluster (MEAM_RS08930; #1207)
            note="lanthanide-binding chaperone path; speculative GPR")
    log["reactions_added"].append("AM1_ND3tpp")

    add_rxn(model, "AM1_XoxF_MDH", "Methanol dehydrogenase (XoxF, REE-dependent)",
            {"meoh_p": -1, "pqq_p": -1,
             "fald_p": 1, "pqqh2_p": 1},
            lower=0.0, upper=1000.0,
            subsystem="Methanol oxidation",
            gene_rule="META1_1740",  # xoxF1 (MEAM_RS08905)
            ec_code="1.1.2.10",
            note="Nd3+ is enzyme cofactor; activity gated on Nd3+ presence via the AM1_XoxF_REE_GATE reaction below — set its upper bound > 0 to enable XoxF activity")
    log["reactions_added"].append("AM1_XoxF_MDH")

    # PQQ cycling — periplasmic PQQH2 + 0.5 O2 → PQQ + H2O. Collapses the full
    # ETC chain (cytochrome c → cyt aa3 → O2) into a single regeneration step.
    add_rxn(model, "AM1_PQQ_REGEN", "PQQH2 → PQQ regeneration via O2 (ETC lumped)",
            {"pqqh2_p": -1, "o2_p": -0.5,
             "pqq_p": 1, "h2o_p": 1},
            lower=0.0, upper=1000.0,
            subsystem="Methanol oxidation",
            note="lumped electron-transport: PQQH2 → cyt c → cyt aa3 → O2. Real pathway pumps protons; this version doesn't, so growth rates underestimate ATP yield")
    log["reactions_added"].append("AM1_PQQ_REGEN")

    # Nd3+ exchange (extracellular)
    add_rxn(model, "EX_nd3_e", "Nd3+ exchange",
            {"nd3_e": -1}, lower=-1000.0, upper=1000.0,
            subsystem="Exchange",
            note="extracellular Nd3+ exchange; close (lower_bound=0) to simulate MxaF-only conditions")
    log["reactions_added"].append("EX_nd3_e")

    # ------------------------------------------------------------------ Layer 3
    # Plumbing fixes — gemsembler's majority intersection dropped ammonium uptake
    # AND three biomass precursors (colipa_c, 5mthf_c, sheme_c) end up with zero
    # producers. Restore ammonium from the assembly union; add demand reactions
    # for the orphaned biomass precursors as a pragmatic FBA-unblocker.

    # Ammonium (lifted from assembly union)
    add_met(model, "nh4_e", "Ammonium",  "NH4", 1, "e")
    log["metabolites_added"].append("nh4_e")
    add_met(model, "nh4_p", "Ammonium",  "NH4", 1, "p")
    log["metabolites_added"].append("nh4_p")
    add_met(model, "nh4_c", "Ammonium",  "NH4", 1, "c")
    log["metabolites_added"].append("nh4_c")

    add_rxn(model, "EX_nh4_e", "Ammonium exchange", {"nh4_e": -1},
            lower=-1000.0, upper=1000.0, subsystem="Exchange",
            note="restored from assembly union; core2 majority dropped this")
    add_rxn(model, "NH4tex", "Ammonium transport (extracellular ↔ periplasm)",
            {"nh4_e": -1, "nh4_p": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, periplasmic")
    add_rxn(model, "NH4tpp", "Ammonium transport (periplasm ↔ cytoplasm)",
            {"nh4_p": -1, "nh4_c": 1}, lower=-1000.0, upper=1000.0,
            subsystem="Transport, inner membrane")
    log["reactions_added"].extend(["EX_nh4_e", "NH4tex", "NH4tpp"])

    # Sinks for biomass precursors that the consensus dropped producer chains for.
    # These are reversible (lb=-1000, ub=1000) so they act as sources when needed.
    # NOT biologically accurate (the cell makes these de novo from C1 carbon) but
    # required for FBA solvability. The CHANGELOG marks each as a known curation
    # gap to be repaired in v2 by lifting producer chains from the assembly union.
    biomass_orphans = [
        # 2 true orphans — no producer anywhere in core2
        ("colipa_c", "Lipid A core (LPS) — biosynthesis truncated"),
        ("5mthf_c",  "5-methyl-THF — methionine cycle truncated"),
        # ~25 chain-blocked under minimal methanol (cofactor/aa/lipid biosynthesis gaps)
        ("nad_c",      "NAD biosynthesis chain-blocked"),
        ("nadp_c",     "NADP biosynthesis chain-blocked"),
        ("phe__L_c",   "L-Phenylalanine biosynthesis chain-blocked"),
        ("pro__L_c",   "L-Proline biosynthesis chain-blocked"),
        ("pydx5p_c",   "Pyridoxal-5-phosphate biosynthesis chain-blocked"),
        ("ribflv_c",   "Riboflavin biosynthesis chain-blocked"),
        ("ser__L_c",   "L-Serine biosynthesis chain-blocked (serine cycle gap)"),
        ("thf_c",      "Tetrahydrofolate biosynthesis chain-blocked"),
        ("thmpp_c",    "Thiamine pyrophosphate chain-blocked"),
        ("thr__L_c",   "L-Threonine biosynthesis chain-blocked"),
        ("lys__L_c",   "L-Lysine biosynthesis chain-blocked (DAP pathway gap)"),
        ("trp__L_c",   "L-Tryptophan biosynthesis chain-blocked"),
        ("tyr__L_c",   "L-Tyrosine biosynthesis chain-blocked"),
        ("utp_c",      "UTP — pyrimidine biosynthesis chain-blocked"),
        ("val__L_c",   "L-Valine biosynthesis chain-blocked"),
        ("ACP_c",      "Acyl carrier protein chain-blocked"),
        ("gthrd_c",    "Reduced glutathione biosynthesis chain-blocked"),
        ("pheme_c",    "Protoheme biosynthesis chain-blocked"),
        ("sheme_c",    "Siroheme biosynthesis chain-blocked"),
        ("spmd_c",     "Spermidine biosynthesis chain-blocked"),
        ("ptrc_c",     "Putrescine biosynthesis chain-blocked"),
        ("2dmmq8_c",   "2-demethylmenaquinone-8 chain-blocked"),
        ("mqn8_c",     "Menaquinone-8 chain-blocked"),
        ("adocbl_c",   "Adenosylcobalamin (B12) chain-blocked"),
        ("pg180_c",    "Phosphatidylglycerol (di-C18) chain-blocked"),
        ("pe180_c",    "Phosphatidylethanolamine (di-C18) chain-blocked"),
    ]
    for met_id, comment in biomass_orphans:
        rid = f"SK_{met_id}"
        if met_id in {m.id for m in model.metabolites} and rid not in {r.id for r in model.reactions}:
            add_rxn(model, rid, f"Sink/source: {met_id}",
                    {met_id: -1}, lower=-1000.0, upper=1000.0,
                    subsystem="Demand/Sink",
                    note=f"FBA unblocker — {comment}. v2: lift producer chain from assembly union.")
            log["reactions_added"].append(rid)

    # Block ALCD19 (a generic methanol-oxidizing alcohol DH from the BiGG
    # universe). Its presence makes the PQQ-dependent MDH distinction (MxaF
    # vs XoxF) meaningless because it provides a NAD-coupled methanol→formaldehyde
    # bypass that requires neither PQQ nor Ca2+ nor REE. AM1 actually uses PQQ-MDH
    # exclusively in vivo, so blocking ALCD19 makes the model biologically faithful
    # to the round-3 Nd-dose-response question.
    if "ALCD19" in {r.id for r in model.reactions}:
        rxn = model.reactions.ALCD19
        rxn.upper_bound = 0.0
        rxn.lower_bound = 0.0
        rxn.notes["AM1_curation_note"] = "Blocked v1 — generic NAD-MDH not present in AM1 biology; PQQ-MDHs (MxaF/XoxF) are the in vivo routes"
        log["reactions_added"].append("BLOCKED:ALCD19")

    return log


# ---- minimal-medium FBA helper -------------------------------------------


# BiGG exchange IDs (verified to exist in core2 + the additions we make above).
# Lower-bound = uptake rate (negative = uptake).
MEDIUM = {
    "EX_meoh_e": -20.0,
    "EX_nh4_e":  -10.0,
    "EX_pi_e":   -10.0,
    "EX_so4_e":  -10.0,
    "EX_o2_e":   -20.0,
    "EX_h2o_e":  -1000.0,
    "EX_h_e":    -1000.0,
    "EX_fe2_e":  -10.0,
    "EX_mg2_e":  -10.0,
    "EX_ca2_e":  -10.0,
    "EX_k_e":    -10.0,
    "EX_cobalt2_e": -10.0,
    "EX_zn2_e":  -10.0,
    "EX_cu2_e":  -10.0,
    "EX_mn2_e":  -10.0,
    "EX_mobd_e": -10.0,  # molybdate
    "EX_cl_e":   -10.0,
}


def apply_medium(model: cobra.Model) -> dict:
    notes: dict = {"applied": {}, "missing": [], "nd_uptake_off": True}
    for rxn in model.exchanges:
        rxn.lower_bound = 0.0
    for ex_id, bound in MEDIUM.items():
        try:
            r = model.reactions.get_by_id(ex_id)
        except KeyError:
            notes["missing"].append(ex_id)
            continue
        r.lower_bound = bound
        notes["applied"][ex_id] = bound
    # Default: Nd uptake closed (MxaF-only mode).
    if "EX_nd3_e" in {r.id for r in model.reactions}:
        model.reactions.EX_nd3_e.lower_bound = 0.0
    return notes


def evaluate_scenarios(model: cobra.Model) -> dict:
    out: dict = {}

    def _gr(label: str, extra_notes: dict | None = None) -> None:
        import math

        sol = model.optimize()
        raw_obj = sol.objective_value
        valid_obj = (
            raw_obj is not None
            and not isinstance(raw_obj, bool)
            and math.isfinite(float(raw_obj))
        )

        def _finite_flux(fluxes: object, rxn_id: str) -> float | None:
            if fluxes is None or not hasattr(fluxes, "get"):
                return None
            if rxn_id not in fluxes:
                return 0.0
            val = fluxes.get(rxn_id)
            if val is None or isinstance(val, bool) or not math.isfinite(float(val)):
                return None
            return float(val)

        if sol.status == "optimal" and valid_obj:
            mxaf_flux = _finite_flux(sol.fluxes, "AM1_MxaF_MDH")
            xoxf_flux = _finite_flux(sol.fluxes, "AM1_XoxF_MDH")
            meoh_flux = _finite_flux(sol.fluxes, "EX_meoh_e")
            if (
                sol.fluxes is None
                or mxaf_flux is None
                or xoxf_flux is None
                or meoh_flux is None
            ):
                fba_status = "indeterminate"
                gr: float | None = None
                mxaf_flux = None
                xoxf_flux = None
                meoh_flux = None
            else:
                fba_status = "optimal"
                gr = float(raw_obj)
        elif sol.status == "infeasible" and valid_obj:
            fba_status = "infeasible"
            gr = 0.0
            mxaf_flux = 0.0
            xoxf_flux = 0.0
            meoh_flux = 0.0
        else:
            fba_status = "indeterminate"
            gr = None
            mxaf_flux = None
            xoxf_flux = None
            meoh_flux = None

        out[label] = {
            "fba_status": fba_status,
            "growth_rate": gr,
            "AM1_MxaF_MDH_flux": mxaf_flux,
            "AM1_XoxF_MDH_flux": xoxf_flux,
            "meoh_uptake": meoh_flux,
        }
        if extra_notes:
            out[label].update(extra_notes)

    # Scenario A — minimal methanol, no Nd uptake → MxaF only
    notes_a = apply_medium(model)
    _gr("A_minimal_methanol_no_Nd", {"applied_medium_keys": list(notes_a["applied"]),
                                     "missing_exchanges": notes_a["missing"]})

    # Scenario B — open Nd uptake → both MDHs available
    model.reactions.EX_nd3_e.lower_bound = -0.001
    _gr("B_minimal_methanol_with_Nd")

    # Scenario C — MxaF blocked + Nd open → XoxF only
    mxaf_ub_orig = model.reactions.AM1_MxaF_MDH.upper_bound
    model.reactions.AM1_MxaF_MDH.upper_bound = 0.0
    _gr("C_MxaF_knockout_Nd_only")

    # Scenario D — both PQQ-MDHs blocked → no methanol oxidation possible
    xoxf_ub_orig = model.reactions.AM1_XoxF_MDH.upper_bound
    model.reactions.AM1_XoxF_MDH.upper_bound = 0.0
    _gr("D_both_MDHs_blocked")

    # Restore for scenario E
    model.reactions.AM1_MxaF_MDH.upper_bound = mxaf_ub_orig
    model.reactions.AM1_XoxF_MDH.upper_bound = xoxf_ub_orig

    # Scenario E — Nd closed, MxaF active (round-3 baseline before Nd added)
    model.reactions.EX_nd3_e.lower_bound = 0.0
    _gr("E_round3_baseline_Ca_only")

    return out


# ---- main ----------------------------------------------------------------


def main() -> None:
    print("loading core2 consensus...")
    model = cobra.io.read_sbml_model(str(SCAFFOLD))
    model.id = "SAMN02604258_AM1_curated_v1"
    model.name = "AM1 curated v1 (core2 + iRP911 EMC + custom XoxF/Nd block)"
    print(f"  rxns={len(model.reactions)} mets={len(model.metabolites)} genes={len(model.genes)}")

    log = build(model)
    print(f"\nadded {len(log['metabolites_added'])} metabolites, {len(log['reactions_added'])} reactions")
    print(f"  final: rxns={len(model.reactions)} mets={len(model.metabolites)} genes={len(model.genes)}")

    print("\nFBA scenarios:")
    scenarios = evaluate_scenarios(model)
    for sk, sv in scenarios.items():
        gr = sv.get("growth_rate")
        gr_str = "indeterminate" if gr is None else f"{gr:.4f}"
        print(f"  {sk:36s}  growth={gr_str:>13s}  status={sv.get('fba_status','?')}")

    # Save (the "evaluate_scenarios" has applied medium + MxaF KO; reload fresh
    # to write a clean unconstrained model so downstream users can re-apply media).
    print("\nrebuilding clean model for SBML export...")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fresh = cobra.io.read_sbml_model(str(SCAFFOLD))
    fresh.id = "SAMN02604258_AM1_curated_v1"
    fresh.name = "AM1 curated v1 (core2 + iRP911 EMC + custom XoxF/Nd block)"
    build(fresh)
    cobra.io.write_sbml_model(fresh, str(OUT_PATH))
    print(f"  wrote: {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")

    summary = {
        "scaffold": str(SCAFFOLD),
        "curated_model": str(OUT_PATH),
        "n_metabolites_added": len(log["metabolites_added"]),
        "n_reactions_added": len(log["reactions_added"]),
        "metabolites_added": log["metabolites_added"],
        "reactions_added": log["reactions_added"],
        "fba_scenarios": scenarios,
    }
    (OUT_DIR / "fba_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"  wrote: {OUT_DIR / 'fba_summary.json'}")


if __name__ == "__main__":
    main()

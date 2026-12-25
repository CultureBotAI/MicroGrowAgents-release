"""Step F: FBA validation of the AM1 consensus + comparison to single-tool models.

For each model:
  1. Load with COBRApy.
  2. Run default FBA (whatever bounds the model was built with).
  3. Apply a minimal methanol medium (MP-medium-like: methanol + NH4SO4 + phosphate
     + sulfate + Co/Mo trace + Fe/Mg/Ca/K + water + protons + O2) and re-run.
  4. Report growth rate, model scope, and presence of AM1 hallmark pathways
     (methanol oxidation, ethylmalonyl-CoA, serine cycle, PQQ biosynthesis,
      lanthanide-dependent XoxF).

Output:
    data/processed/models/consensus/fba_validation_report.md  (human-readable)
    data/processed/models/consensus/fba_validation_report.json (machine-readable)
"""
from __future__ import annotations

import json
import warnings
from collections.abc import Iterable
from pathlib import Path

warnings.filterwarnings("ignore")

import cobra

MODELS = [
    ("CarveMe", "data/processed/models/carveme/SAMN02604258_AM1.xml"),
    ("ModelSEED", "data/processed/models/modelseed/SAMN02604258_AM1.xml"),
    ("gapseq", "data/processed/models/gapseq/SAMN02604258_AM1.xml"),
    ("consensus (core2 majority)", "data/processed/models/consensus/SAMN02604258_AM1_consensus.xml"),
    ("consensus (core3 strict)", "data/processed/models/consensus/SAMN02604258_AM1_consensus/core3.xml"),
    ("consensus (assembly union)", "data/processed/models/consensus/SAMN02604258_AM1_consensus/assembly.xml"),
]

# AM1 minimal methanol medium — best-effort match to MP medium components.
# Each tool uses different metabolite IDs, so we check several common aliases.
MEDIUM_COMPONENTS = {
    "methanol":      ["meoh_e", "meoh[e]", "EX_meoh_e", "EX_cpd00116_e0", "cpd00116_e0", "meoh_e0"],
    "ammonium":      ["nh4_e", "EX_nh4_e", "EX_cpd00013_e0", "cpd00013_e0", "nh4_e0"],
    "phosphate":     ["pi_e", "EX_pi_e",  "EX_cpd00009_e0", "cpd00009_e0", "pi_e0"],
    "sulfate":       ["so4_e", "EX_so4_e", "EX_cpd00048_e0", "cpd00048_e0", "so4_e0"],
    "iron":          ["fe2_e", "EX_fe2_e", "EX_cpd10515_e0", "cpd10515_e0", "fe3_e", "EX_cpd10516_e0"],
    "magnesium":     ["mg2_e", "EX_mg2_e", "EX_cpd00254_e0", "cpd00254_e0", "mg2_e0"],
    "calcium":       ["ca2_e", "EX_ca2_e", "EX_cpd00063_e0", "cpd00063_e0", "ca2_e0"],
    "potassium":     ["k_e", "EX_k_e", "EX_cpd00205_e0", "cpd00205_e0", "k_e0"],
    "cobalt":        ["cobalt2_e", "EX_cobalt2_e", "EX_cpd00149_e0", "cpd00149_e0"],
    "water":         ["h2o_e", "EX_h2o_e", "EX_cpd00001_e0", "cpd00001_e0", "h2o_e0"],
    "proton":        ["h_e", "EX_h_e", "EX_cpd00067_e0", "cpd00067_e0", "h_e0"],
    "O2":            ["o2_e", "EX_o2_e", "EX_cpd00007_e0", "cpd00007_e0", "o2_e0"],
}

# AM1 hallmark pathways — pattern matches on reaction.id + reaction.name.
HALLMARKS = {
    "methanol oxidation (MDH)": ["methanol", "meoh", "mxa", "xox", "alcohol_dehydrogenase_methanol"],
    "ethylmalonyl-CoA pathway": ["ethylmalonyl", "crotonyl_coa_carbox", "mesaconyl", "methylsuccinyl", "5.4.99.63"],
    "serine cycle": ["serine_glyoxylate", "malyl_coa", "hydroxypyruvate_reductase", "phosphoserine_phosphatase"],
    "PQQ biosynthesis": ["pqq", "pyrroloquinoline"],
    "lanthanide / XoxF": ["lanthan", "xoxf", "rare_earth", "neodymium", "cerium"],
    "formate / C1 metabolism": ["formate_dehydrogenase", "formaldehyde", "tetrahydromethanopterin", "ftfl"],
}


def first_present(model: cobra.Model, aliases: Iterable[str]) -> str | None:
    for a in aliases:
        if a in {r.id for r in model.reactions}:
            return a
        if a.startswith("EX_") and a[3:] in {m.id for m in model.metabolites}:
            return a
    return None


def apply_methanol_medium(model: cobra.Model) -> dict:
    """Restrict the model to a minimal methanol medium; return notes."""
    notes = {"openable": {}, "missing": []}
    # Close all exchange reactions first.
    for rxn in model.exchanges:
        rxn.lower_bound = 0.0
    for label, aliases in MEDIUM_COMPONENTS.items():
        ex = first_present(model, aliases)
        if ex is None:
            notes["missing"].append(label)
            continue
        try:
            rxn = model.reactions.get_by_id(ex)
        except KeyError:
            notes["missing"].append(label)
            continue
        rxn.lower_bound = -10.0 if label != "methanol" else -20.0
        notes["openable"][label] = ex
    return notes


def hallmark_coverage(model: cobra.Model) -> dict:
    out = {}
    for label, patterns in HALLMARKS.items():
        hits = []
        for r in model.reactions:
            n = (r.name or "").lower()
            rid = r.id.lower()
            ec = str(r.annotation.get("ec-code", ""))
            if any(p in n or p in rid for p in patterns) or any(p in ec for p in patterns):
                hits.append(r.id)
        out[label] = len(hits)
    return out


def evaluate(label: str, path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {"label": label, "loaded": False, "error": "file not found"}
    try:
        model = cobra.io.read_sbml_model(str(p))
    except Exception as exc:
        return {"label": label, "loaded": False, "error": f"load failed: {type(exc).__name__}: {str(exc)[:160]}"}

    out: dict = {
        "label": label,
        "path": str(p),
        "loaded": True,
        "reactions": len(model.reactions),
        "metabolites": len(model.metabolites),
        "genes": len(model.genes),
        "compartments": sorted(model.compartments.keys() if hasattr(model.compartments, "keys") else model.compartments),
    }

    try:
        sol = model.optimize()
        out["default_fba_status"] = sol.status
        out["default_growth_rate"] = float(sol.objective_value or 0.0)
    except Exception as exc:
        out["default_fba_status"] = f"error: {type(exc).__name__}"
        out["default_growth_rate"] = None

    medium_notes = apply_methanol_medium(model)
    out["methanol_medium_openable"] = medium_notes["openable"]
    out["methanol_medium_missing"] = medium_notes["missing"]
    try:
        sol = model.optimize()
        out["methanol_fba_status"] = sol.status
        out["methanol_growth_rate"] = float(sol.objective_value or 0.0)
    except Exception as exc:
        out["methanol_fba_status"] = f"error: {type(exc).__name__}"
        out["methanol_growth_rate"] = None

    out["hallmark_coverage"] = hallmark_coverage(model)
    return out


def main() -> None:
    out_dir = Path("data/processed/models/consensus")
    out_dir.mkdir(parents=True, exist_ok=True)

    results = [evaluate(label, path) for label, path in MODELS]

    (out_dir / "fba_validation_report.json").write_text(json.dumps(results, indent=2))

    # Human-readable markdown
    lines = ["# AM1 FBA validation — single-tool vs consensus\n"]
    lines.append("All growth rates in 1/h. Methanol medium constrains exchanges to a")
    lines.append("methanol + minimal-salts set; growth rate of 0 on methanol means the")
    lines.append("tool's universe lacks the methanol-→-biomass routing.\n")

    lines.append("| model | rxns | mets | genes | default growth | methanol growth | missing components |")
    lines.append("|---|---:|---:|---:|---:|---:|---|")
    for r in results:
        if not r.get("loaded"):
            lines.append(f"| {r['label']} | — | — | — | — | — | _{r.get('error')}_ |")
            continue
        miss = ", ".join(r["methanol_medium_missing"]) or "none"
        lines.append(
            f"| {r['label']} | {r['reactions']} | {r['metabolites']} | {r['genes']} | "
            f"{(r.get('default_growth_rate') or 0):.4f} | "
            f"{(r.get('methanol_growth_rate') or 0):.4f} | {miss} |"
        )

    lines.append("\n## AM1 hallmark pathway coverage (reaction-count matches)\n")
    lines.append("| pathway | " + " | ".join(r["label"] for r in results if r.get("loaded")) + " |")
    lines.append("|---|" + ":---:|" * sum(1 for r in results if r.get("loaded")))
    pathways = list(HALLMARKS)
    for pw in pathways:
        cells = [str(r["hallmark_coverage"].get(pw, 0)) for r in results if r.get("loaded")]
        lines.append(f"| {pw} | " + " | ".join(cells) + " |")

    (out_dir / "fba_validation_report.md").write_text("\n".join(lines) + "\n")
    print("Wrote:")
    print(f"  {out_dir / 'fba_validation_report.json'}")
    print(f"  {out_dir / 'fba_validation_report.md'}")

    # Quick summary to stdout.
    print()
    for r in results:
        if not r.get("loaded"):
            print(f"  {r['label']}: FAILED to load — {r.get('error')}")
            continue
        d = r.get("default_growth_rate") or 0
        m = r.get("methanol_growth_rate") or 0
        print(f"  {r['label']:34s} | rxns={r['reactions']:5d} | default={d:7.4f} | methanol={m:7.4f}")


if __name__ == "__main__":
    main()

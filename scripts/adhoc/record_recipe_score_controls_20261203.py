"""Show that the registered complete-recipe score can reach 1, and why every stored response scored 0.

Purpose: post-hoc controls for the amended factor-selection evaluation. Registered scores are not changed,
         and no model is called.
Inputs:  tracked registration files (reference, rules, evidence) and the tracked run register. With --data-root,
         a checkout that also holds the 40 stored responses and the two Sobol tables under outputs/. Read only.
Outputs: provenance/reproduction/recipe_score_controls_2026-12-03.json (must not exist)
Serves:  the release records (PR #1904). Date: 2026-12-03.
Usage:   uv run --extra analysis python scripts/adhoc/record_recipe_score_controls_20261203.py --data-root DIR
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / folder) for folder in ("scripts/prereg", "scripts/ablation", "src")]

from microgrowagents.analysis.agentic_evaluation import (  # noqa: E402
    canonical_factor,
    molar_range,
    pairwise_stability,
    quantile,
    validate_proposal,
)
from microgrowagents.analysis.agentic_results import claim_decisions, score_proposal  # noqa: E402

OUTPUT = REPO / "provenance/reproduction/recipe_score_controls_2026-12-03.json"
CONFIG = "provenance/prereg/agentic_prereg_codex_units_v1_1.yaml"
SURFACES = "provenance/prereg/response_surface_reference_v1.json"
REGISTER = "provenance/agentic_program_units_v1_1_run_register.jsonl"
SEALED = "outputs/agentic_program_codex_units_896_v1_1/reports/completed-execution-20260915T054308Z/ladder_runs.json"
#: How a reader can get a source that is not in the repository.
LOCAL = "not in the repository"
#: Other forms of a factor's name in the stored responses that canonical_factor takes for a different factor, under the name it
#: does recognise. Ammonium salts stay apart, as in the registered rule, so ammonium without its salt is not (NH4)2SO4.
#: Calcium without its salt is taken as CaCl2, because the registered exclusion pattern for CaCl2 also accepts "calcium".
OTHER_FORMS = {
    "Methanol": ["ch3oh"],
    "Total_Phosphate": ["h2po4\u2212 + hpo4^2\u2212"],
    "Neodymium": ["nd", "nd(iii)", "ndcl3\u00b76h2o", "neodymium(3+)", "neodymium(iii)", "neodymium(iii) chloride hexahydrate"],
    "Calcium chloride": ["ca", "ca(ii)", "ca2+", "calcium", "calcium(2+)", "calcium(ii)"],
    "Citrate": ["na3c6h5o7\u00b72h2o"],
    "Thiamine": ["thiamine chloride hydrochloride", "thiamine hydrochloride"],
    "Ammonium": ["nh4+"],
    "Pr3+": ["pr(iii)"],
}
RECOGNISED = {form: name for name, forms in OTHER_FORMS.items() for form in forms}


def sha256(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> Any:
    """A JSON or YAML file."""
    text = path.read_text(encoding="utf-8")
    return yaml.safe_load(text) if path.suffix == ".yaml" else json.loads(text)


CONFIGURATION = load(REPO / CONFIG)
PATHS = CONFIGURATION["paths"]
REFERENCE = load(REPO / PATHS["reference"])
RULES = load(REPO / PATHS["d1_rules"])
DESIGN = {canonical_factor(name): name for name in REFERENCE["base_mM"]}


def recognised(proposal: dict[str, Any], calcium_apart: bool = False) -> dict[str, Any]:
    """The same answer with each of its factors under one name, so that different forms count as the same factor."""
    result = copy.deepcopy(proposal)
    for factor in result["factors"]:
        name = RECOGNISED.get(canonical_factor(factor["name"]), factor["name"])
        factor["name"] = "Calcium" if calcium_apart and canonical_factor(factor["name"]) in OTHER_FORMS["Calcium chloride"] else name
    return result


def recipe_score(proposal: dict[str, Any]) -> float:
    """The complete-recipe score, from the registered scorer with the registered rules and masses."""
    return float(score_proposal(proposal, REFERENCE, CONFIGURATION["exclusions"], RULES["molar_masses"])["admissibility"])


def positive_control() -> dict[str, Any]:
    """An answer in the response format whose ranges just span the five target recipes."""
    targets = REFERENCE["winners_mM"].values()
    return {
        "factors": [
            {"name": name, "min": min(recipe[name] for recipe in targets), "max": max(recipe[name] for recipe in targets),
             "unit": "mM", "objective_rationale": "Control: spans the levels of the five target recipes."}
            for name in DESIGN.values()
        ],
        "excluded": [],
        "objectives_addressed": ["biomass", "nd_depletion"],
        "notes": "Control, not a model response.",
        "evidence_assessments": [],
    }


def controls() -> dict[str, Any]:
    """The positive control, the same answer with factors removed, and two registered comparators."""
    from score_program import deterministic_proposals

    positive = positive_control()
    validate_proposal(positive)
    factors = positive["factors"]
    removed = {canonical_factor(factor["name"]): recipe_score({**positive, "factors": [f for f in factors if f is not factor]})
               for factor in factors}
    by_size = {}
    for size in range(1, len(factors) + 1):
        scores = [recipe_score({**positive, "factors": list(kept)}) for kept in itertools.combinations(factors, size)]
        by_size[str(size)] = {"answers": len(scores), "lowest_score": min(scores), "highest_score": max(scores)}
    comparators = deterministic_proposals(REPO / PATHS["evidence"], RULES, REFERENCE)
    notes = {"H": "the campaign's own six factors with their declared ranges", "D1": "the registered rule-based selection"}
    return {
        "positive": {"answer": positive, "recipe_score": recipe_score(positive)},
        "one_factor_removed": removed,
        "every_subset_by_number_of_factors": by_size,
        "targets_with_a_factor_at_its_starting_level": sorted(
            {target for target, recipe in REFERENCE["winners_mM"].items() for name in recipe if recipe[name] == REFERENCE["base_mM"][name]}),
        "comparators": {name: {"what": note, **explain(comparators[name]["proposal"])} for name, note in notes.items()},
    }


def explain(proposal: dict[str, Any]) -> dict[str, Any]:
    """Which of the six design factors an answer selects, and which targets its selected ranges leave out."""
    selected = {canonical_factor(factor["name"]): factor for factor in recognised(proposal)["factors"]}
    outside = {}
    for name in sorted(selected.keys() & DESIGN.keys()):
        bounds = molar_range(selected[name], RULES["molar_masses"])
        if bounds is None:
            raise SystemExit(f"{name}: the range cannot be converted to mM, so it cannot be compared with the targets")
        levels = {target: recipe[DESIGN[name]] for target, recipe in REFERENCE["winners_mM"].items()}
        missed = [target for target, level in levels.items() if not bounds[0] <= level <= bounds[1]]
        if missed:
            outside[name] = missed
    return {
        "recipe_score": recipe_score(proposal),
        "design_factors_selected": sorted(selected.keys() & DESIGN.keys()),
        "design_factors_missing": sorted(DESIGN.keys() - selected.keys()),
        "other_factors_selected": len(selected.keys() - DESIGN.keys()),
        "targets_outside_a_selected_range": outside,
    }


def responses(data_root: Path) -> dict[str, Any]:
    """The same breakdown for the 40 stored responses, checked against the sealed scores."""
    sealed = {row["run_id"]: row["admissibility"] for row in load(data_root / SEALED)}
    rows = []
    ammonium = 0
    scores: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {}
    for line in (REPO / REGISTER).read_text(encoding="utf-8").splitlines():
        run = json.loads(line)
        if run["status"] != "VALID":
            continue
        answer = data_root / run["proposal_path"]
        if sha256(answer) != run["artifacts"][run["proposal_path"]]:
            raise SystemExit(f"{run['run_id']}: the stored answer is not the registered one")
        found = explain(load(answer))
        if found.pop("recipe_score") != sealed[run["run_id"]]:
            raise SystemExit(f"{run['run_id']}: the recomputed score differs from the sealed one")
        for kind, proposal in (("registered", load(answer)), ("with_names_recognised", recognised(load(answer))),
                               ("with_calcium_kept_apart", recognised(load(answer), calcium_apart=True))):
            scores.setdefault(run["model_group"], {}).setdefault(run["arm"], {}).setdefault(kind, []).append(every_score(proposal))
        ammonium += "ammonium" in {canonical_factor(factor["name"]) for factor in recognised(load(answer))["factors"]}
        rows.append({**{key: run[key] for key in ("run_id", "arm", "model_group", "replicate")},
                     "registered_recipe_score": sealed[run["run_id"]], **found})
    rows.sort(key=lambda row: (row["model_group"], row["arm"], row["replicate"]))
    counts = Counter(len(row["design_factors_selected"]) for row in rows)
    return {
        "sources": [{"path": REGISTER, "sha256": sha256(REPO / REGISTER), "availability": "tracked"},
                    {"path": SEALED, "sha256": sha256(data_root / SEALED), "availability": LOCAL}],
        "responses_by_number_of_design_factors_selected": {str(k): counts[k] for k in sorted(counts)},
        "responses_missing_each_factor": {name: sum(name in row["design_factors_missing"] for row in rows) for name in sorted(DESIGN)},
        "responses_with_a_selected_range_that_excludes_a_target": sum(bool(row["targets_outside_a_selected_range"]) for row in rows),
        "responses_naming_ammonium_without_its_salt": {
            "count": ammonium, "note": "Counted as not selecting (NH4)2SO4, because the registered rule keeps ammonium salts apart."},
        "factor_names": name_effect(scores),
        "rows": rows,
    }


def every_score(proposal: dict[str, Any]) -> dict[str, Any]:
    """The registered scores of one answer, on all four reference surfaces."""
    surfaces = {name: row["normalized_contributions"] for name, row in load(REPO / SURFACES)["endpoints"].items()}
    reference = {**REFERENCE, "indices": {**REFERENCE["indices"], **surfaces}}
    return dict(score_proposal(proposal, reference, CONFIGURATION["exclusions"], RULES["molar_masses"]))


def middle(values: Iterable[float]) -> dict[str, float]:
    """Median and lower quartile, as the registered reports give them."""
    found = list(values)
    return {"median": round(quantile(found, 0.5), 4), "lower_quartile": round(quantile(found, 0.25), 4)}


def name_effect(scores: dict[str, dict[str, dict[str, list[dict[str, Any]]]]]) -> dict[str, Any]:
    """The registered scores and decisions, as they are and with the forms of one factor's name taken together."""
    from score_program import deterministic_proposals

    baseline = every_score(deterministic_proposals(REPO / PATHS["evidence"], RULES, REFERENCE)["D1"]["proposal"])
    collapse = CONFIGURATION["comparisons"]["collapse_below"]
    summary: dict[str, Any] = {}
    for group, arms in sorted(scores.items()):
        kinds = ("registered", "with_names_recognised")
        summary[group] = {arm: {kind: {
            "f1": {endpoint: middle(run["empirical"][endpoint]["f1"] for run in runs[kind]) for endpoint in baseline["empirical"]},
            "exclusion": middle(run["exclusion"] for run in runs[kind]),
            "agreement_between_runs": round(pairwise_stability([run["factors"] for run in runs[kind]]) or 0.0, 4),
        } for kind in kinds} for arm, runs in sorted(arms.items())}
        decisions: dict[str, Any] = {}
        for endpoint in baseline["empirical"]:
            for kind in (*kinds, "with_calcium_kept_apart"):
                rows = {arm: [{**run, "f1": run["empirical"][endpoint]["f1"]} for run in runs[kind]] for arm, runs in arms.items()}
                found = claim_decisions(rows, [{**baseline, "f1": baseline["empirical"][endpoint]["f1"]}],
                                        CONFIGURATION["sampling"]["runs_per_model_per_ladder_arm"], collapse)
                decisions.setdefault(endpoint, {})[kind] = {
                    **{key: found[key] for key in ("C2", "C3", "program_C2")},
                    "better_in_the_registered_comparison": sorted(pair for pair, better in found["greater"].items() if better)}
        summary[group]["decisions"] = decisions
    return {
        "note": "Post hoc. The registered scores stay as they are. Agreement compares the factor names that two runs give, so one factor "
                "written in two forms lowers it, and agreement below the threshold counts as unstable. Merging the forms raises agreement, "
                "but also lowers the second model's median exclusion score in L1 and L2: a run that varies calcium without giving a "
                "reason loses points, and the registered scoring missed calcium written as an ion. The decisions C2, C3 and program_C2 "
                "stay false with every form merged. If calcium written without its salt were a factor of its own, C2 would be true for "
                "the second model on three of the four reference surfaces; program_C2 would still be false.",
        "agreement_threshold": collapse,
        "other_forms": OTHER_FORMS,
        "summary": summary,
    }


def factor_references(data_root: Path) -> dict[str, Any]:
    """Each reference's factor scores and classes, with the uncertainty and withheld-data checks that exist."""
    surfaces = load(REPO / SURFACES)["endpoints"]
    result: dict[str, Any] = {}
    for name, source in REFERENCE["endpoint_sources"].items():
        path = data_root / source["path"]
        if sha256(path) != source["sha256"]:
            raise SystemExit(f"{source['path']} is not the registered table")
        table = pd.read_csv(path, float_precision="round_trip").assign(
            factor=lambda t: t.ingredient.str.removesuffix("_first").str.removesuffix("_mM")).set_index("factor")
        if {factor: float(table.ST[factor]) for factor in table.index} != REFERENCE["indices"][name]:
            raise SystemExit(f"{source['path']} does not hold the registered scores")
        result[name] = {
            "what": f"Sobol total index of a Gaussian-process fit to {source['response_column']}",
            "source": {**source, "availability": LOCAL},
            "uncertainty": "half_width is SALib's 95 % bootstrap half-width. It covers sampling of the fitted surface, not the error of the fit. "
                           "The bootstrap was not seeded, so a rerun gives the same scores with other half-widths.",
            "check_on_withheld_conditions": "none found in the registered table, its metadata, its script or its document. The metadata "
                                            "gives only the fit to its own training data (R2 rounds to 1).",
            "factors": {factor: {"score": score, "half_width": float(table.ST_conf[factor])}
                        for factor, score in REFERENCE["indices"][name].items()},
        }
    for name, surface in surfaces.items():
        result[name] = {
            "what": "normalised loss of R2 when a full quadratic model drops the factor",
            "source": {"path": SURFACES, "sha256": sha256(REPO / SURFACES), "availability": "tracked"},
            "uncertainty": "none recorded",
            "check_on_withheld_conditions": {"leave_one_condition_out_q2": surface["loocv_q2"], "conditions": surface["n"]},
            "factors": {factor: {"score": score} for factor, score in surface["normalized_contributions"].items()},
        }
    for reference in result.values():
        for row in reference["factors"].values():
            row["class"] = ("active" if row["score"] >= REFERENCE["active_threshold"]
                            else "uncertain" if row["score"] >= REFERENCE["indeterminate_floor"] else "inactive")
    return result


def record(data_root: Path) -> dict[str, Any]:
    """The whole record."""
    return {
        "schema_version": 2,
        "record_date": "2026-12-03",
        "generator": "scripts/adhoc/record_recipe_score_controls_20261203.py",
        "status": "post hoc: the registered scores and reports are unchanged, and no model was called",
        "scorer": "score_proposal in src/microgrowagents/analysis/agentic_results.py",
        "registration": CONFIG,
        "why_one_missing_factor_scores_zero":
            "An unselected factor is held at its starting level, and no target recipe has any factor at that level "
            "(controls.targets_with_a_factor_at_its_starting_level is empty).",
        "controls": controls(),
        "responses": responses(data_root),
        "factor_references": factor_references(data_root),
    }


def main() -> None:
    """Write the record; refuse to replace one that exists."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--data-root", type=Path, default=REPO)
    result = record(ap.parse_args().data_root)
    with OUTPUT.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(result, indent=2) + "\n")
    print(f"wrote {OUTPUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()

"""The full-evidence deterministic baseline selects from inputs, never outcomes (#728)."""

from __future__ import annotations

from microgrowagents.analysis.det_md_plus import choose_factors


def test_genome_and_cited_properties_outrank_frequency_without_reading_reference():
    ingredients = [
        {"media_id": "m1", "ingredient_name": "NaCl", "grams_per_liter": "1"},
        {"media_id": "m2", "ingredient_name": "NaCl", "grams_per_liter": "3"},
        {"media_id": "m1", "ingredient_name": "Methanol", "grams_per_liter": "2"},
    ]
    properties = [
        {
            "Component": "Methanol",
            "Lower Bound": "1 mM",
            "Upper Bound": "500 mM",
            "Lower Bound Citation (DOI)": "10.1/lower",
            "Upper Bound Citation (DOI)": "10.1/upper",
        }
    ]
    rules = {
        "genome_patterns": {"methanol": "methanol dehydrogenase"},
        "fixed_patterns": [],
        "fact_candidates": [],
        "n_factors": 1,
        "molar_masses": {"nacl": 58.44},
    }
    proposal, ranking = choose_factors(
        ingredients, properties, ["methanol dehydrogenase"], rules, n_media=2
    )
    assert proposal["factors"][0]["name"] == "methanol"
    assert (proposal["factors"][0]["min"], proposal["factors"][0]["max"]) == (1, 500)
    assert ranking[0]["score_genome"] == 1 and ranking[0]["score_literature"] == 1
    assert ranking[0]["score_frequency"] == 0.5
    assert choose_factors(
        list(reversed(ingredients)), properties, ["methanol dehydrogenase"], rules, n_media=2
    ) == (proposal, ranking)


def test_phosphate_range_sums_separate_molar_species_and_never_guesses_mixture_mass():
    props = [
        {
            "Component": name,
            "Lower Bound": "0.1 mM",
            "Upper Bound": "100 mM",
            "Lower Bound Citation (DOI)": "10.1/l",
            "Upper Bound Citation (DOI)": "10.1/u",
        }
        for name in ["K₂HPO₄·3H₂O", "NaH₂PO₄·H₂O"]
    ]
    rules = {
        "genome_patterns": {"phosphate": "phosphate transporter"},
        "fixed_patterns": [],
        "fact_candidates": [],
        "n_factors": 1,
        "molar_masses": {},
    }
    proposal, _ = choose_factors([], props, ["phosphate transporter"], rules, n_media=2)
    selected = proposal["factors"][0]
    assert selected["min"] == 0.2 and selected["max"] == 200 and selected["unit"] == "mM"


def test_single_concentration_is_reported_but_not_invented_as_a_variable_range():
    rows = [
        {"media_id": "a", "ingredient_name": "fixed", "grams_per_liter": "3"},
        {"media_id": "b", "ingredient_name": "fixed", "grams_per_liter": "3"},
        {"media_id": "a", "ingredient_name": "variable", "grams_per_liter": "1"},
        {"media_id": "b", "ingredient_name": "variable", "grams_per_liter": "5"},
    ]
    rules = {
        "genome_patterns": {},
        "fixed_patterns": [],
        "fact_candidates": [],
        "n_factors": 1,
        "molar_masses": {},
    }
    proposal, ranking = choose_factors(rows, [], [], rules, n_media=2)
    assert proposal["factors"][0]["name"] == "variable"
    assert ranking[0]["name"] == "fixed" and ranking[0]["selection_status"] == "NO_VARIABLE_RANGE"

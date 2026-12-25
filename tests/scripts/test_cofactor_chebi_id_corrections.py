"""Pin the #685 ChEBI id corrections so they cannot silently drift back.

#685: 18 cofactor/lanthanide entries carried wrong ChEBI ids -- hand-typed on
the assumption that lanthanide ids run in atomic-number order (they nearly do,
but four gaps shift three elements by one), and 13 more elsewhere with no
verification at all, because `fetch_chebi_data()` in
`scripts/enhance_cofactor_references_v3.py` is a stub that never contacts
ChEBI. Every value asserted here was independently confirmed against the live
ChEBI database before the fix landed.
"""

import re
from pathlib import Path

import pytest
import yaml

from scripts.enhance_cofactor_references_v3 import LANTHANIDE_DATA

REPO_ROOT = Path(__file__).resolve().parents[2]

# cofactor_id -> corrected CHEBI id, for src/microgrowagents/data/cofactor_hierarchy.yaml
HIERARCHY_CORRECTIONS = {
    "cobalamin": "CHEBI:176843",
    "pantothenic_acid": "CHEBI:7916",
    "molybdenum_cofactor": "CHEBI:21437",
    "tungsten_ion": "CHEBI:27998",
    "praseodymium": "CHEBI:49828",
    "dysprosium": "CHEBI:33377",
    "methanofuran": "CHEBI:17448",
    "tetrahydromethanopterin": "CHEBI:17321",
    "coenzyme_m": "CHEBI:17905",
    "coenzyme_b": "CHEBI:28890",
    "siroheme": "CHEBI:28599",
    "mycofactocin": "CHEBI:167637",
    "f420": "CHEBI:16848",
    "methanophenazine": "CHEBI:29118",
}

# The corrected lanthanide ids, keyed by element name (LANTHANIDE_DATA and the
# cofactor_hierarchy.yaml lanthanides subset both use these).
LANTHANIDE_CORRECTIONS = {
    "praseodymium": "CHEBI:49828",
    "europium": "CHEBI:32999",
    "gadolinium": "CHEBI:33375",
    "terbium": "CHEBI:33376",
    "dysprosium": "CHEBI:33377",
}


def _load_hierarchy():
    with open(REPO_ROOT / "src/microgrowagents/data/cofactor_hierarchy.yaml") as f:
        return yaml.safe_load(f)["cofactor_hierarchy"]


def _find_cofactor(hierarchy, cofactor_id):
    for category in hierarchy.values():
        cofactors = category.get("cofactors", {})
        if cofactor_id in cofactors:
            return cofactors[cofactor_id]
    raise KeyError(cofactor_id)


class TestCofactorHierarchyChebiIds:
    def test_corrected_ids_are_present(self):
        hierarchy = _load_hierarchy()
        for cofactor_id, expected_chebi in HIERARCHY_CORRECTIONS.items():
            actual = _find_cofactor(hierarchy, cofactor_id)["id"]
            assert actual == expected_chebi, (
                f"{cofactor_id}: expected {expected_chebi}, got {actual}"
            )

    def test_precursor_id_propagation_fixed(self):
        """CHEBI:16646 (the wrong pantothenic-acid id) also leaked into two
        CoA-family precursor_id fields; both must carry the correction too."""
        hierarchy = _load_hierarchy()
        for cofactor_id in ("coenzyme_a", "acetyl_coa"):
            precursor_id = _find_cofactor(hierarchy, cofactor_id)["precursor_id"]
            assert precursor_id == "CHEBI:7916", (
                f"{cofactor_id}.precursor_id: expected CHEBI:7916, got {precursor_id}"
            )

    def test_biotin_carboxyl_carrier_protein_has_no_chebi_id(self):
        """A protein has no valid ChEBI mapping; must not carry a wrong one."""
        hierarchy = _load_hierarchy()
        entry = _find_cofactor(hierarchy, "biotin_carboxyl_carrier_protein")
        assert entry["id"] == ""

    def test_hierarchy_lanthanide_subset_corrected(self):
        hierarchy = _load_hierarchy()
        for element in ("praseodymium", "dysprosium"):
            actual = _find_cofactor(hierarchy, element)["id"]
            assert actual == LANTHANIDE_CORRECTIONS[element]

    def test_no_wrong_id_survives_anywhere_in_the_hierarchy(self):
        """None of the 16 wrong ids this issue found (the 13 hierarchy-side
        entries plus the 3 lanthanides also duplicated here) should appear
        anywhere in the file -- catches a fix landing in one spot but not a
        duplicate copy elsewhere in the same file."""
        wrong_ids = {
            "CHEBI:16335", "CHEBI:16646", "CHEBI:25374", "CHEBI:30154",
            "CHEBI:24024", "CHEBI:15361", "CHEBI:17755", "CHEBI:15721",
            "CHEBI:61202", "CHEBI:28788", "CHEBI:145862", "CHEBI:28343",
            "CHEBI:62733", "CHEBI:33401", "CHEBI:33373",
        }
        text = (REPO_ROOT / "src/microgrowagents/data/cofactor_hierarchy.yaml").read_text()
        found = {wid for wid in wrong_ids if re.search(rf'"{wid}"', text)}
        assert not found, f"wrong ChEBI ids still present: {found}"


class TestLanthanideDataChebiIds:
    def test_five_offset_lanthanides_corrected(self):
        for element, expected_chebi in LANTHANIDE_CORRECTIONS.items():
            assert LANTHANIDE_DATA[element]["chebi_id"] == expected_chebi

    def test_unaffected_lanthanides_unchanged(self):
        """The other nine lanthanides in the dict were already correct (#685)
        -- a correction pass must not perturb them."""
        unaffected = {
            "lanthanum": "CHEBI:33336",
            "cerium": "CHEBI:33369",
            "neodymium": "CHEBI:33372",
            "samarium": "CHEBI:33374",
            "holmium": "CHEBI:49648",
            "erbium": "CHEBI:33379",
            "thulium": "CHEBI:33380",
            "ytterbium": "CHEBI:33381",
            "lutetium": "CHEBI:33382",
        }
        for element, expected in unaffected.items():
            assert LANTHANIDE_DATA[element]["chebi_id"] == expected


class TestIngredientCofactorMappingChebiIds:
    """scripts/generate_ingredient_cofactor_mapping.py hardcodes its own copy
    of the molybdenum_cofactor and cobalamin ids, independent of
    cofactor_hierarchy.yaml -- both carried the same #685 errors."""

    def test_no_wrong_hardcoded_ids(self):
        text = (REPO_ROOT / "scripts/generate_ingredient_cofactor_mapping.py").read_text()
        assert '"CHEBI:25374"' not in text
        assert '"CHEBI:16335"' not in text

    def test_corrected_hardcoded_ids_present(self):
        text = (REPO_ROOT / "scripts/generate_ingredient_cofactor_mapping.py").read_text()
        assert '("molybdenum_cofactor", "CHEBI:21437")' in text
        assert '("cobalamin", "CHEBI:176843")' in text


class TestCofactorReferenceDocChebiIds:
    """docs/COFACTOR_REFERENCE.md duplicates the lanthanide ids in prose;
    #685 found the same praseodymium/dysprosium errors there."""

    @pytest.mark.parametrize("wrong_id", ["CHEBI:33401", "CHEBI:33373"])
    def test_wrong_ids_absent(self, wrong_id):
        text = (REPO_ROOT / "docs/COFACTOR_REFERENCE.md").read_text()
        assert wrong_id not in text

    def test_corrected_ids_present(self):
        text = (REPO_ROOT / "docs/COFACTOR_REFERENCE.md").read_text()
        assert "CHEBI:49828" in text
        assert "CHEBI:33377" in text

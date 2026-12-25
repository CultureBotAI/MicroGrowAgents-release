"""Det-MD factor canonicalization must not merge NH4Cl into (NH4)2SO4 (#718).

`factor_canonical()` had `n == "nh4cl"` inside the (NH4)2SO4 branch, ahead of its
own dedicated NH4Cl branch, so the exact string "NH4Cl" -- which is what Det-MD-B
selects -- was counted as a factor shared with MGA's (NH4)2SO4. Ammonium chloride
and ammonium sulfate are different compounds. Under chemical identity Det-MD-B
shares two factors with MGA (Jaccard 0.20), not three (0.333).

The functional-bucket reading ("both pipelines chose to vary an ammonium source")
is defensible but has to be a named, deliberate choice, so it is reported as a
separate metric with the bucket named in the output.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ablation"))

import det_md_baseline as dmb  # noqa: E402

# The historical selections, verbatim from outputs/ablation_det_md/RESULTS.json.
MGA_FACTORS = ["Total_Phosphate", "(NH4)2SO4", "CoCl2", "Succinate", "Methanol", "PQQ"]
DET_MD_A = ["Total_Phosphate", "NaCl", "CoCl2 x 6 H2O", "NH42SO4", "Methanol", "Glucose"]
DET_MD_B = ["Total_Phosphate", "NaCl", "NH4Cl", "Na2S x 9 H2O", "Methanol", "NaHCO3"]


def _arm(names: list[str]) -> dict:
    return {"factors": [{"name": n} for n in names]}


class TestChemicalIdentity:
    def test_nh4cl_and_ammonium_sulfate_are_distinct(self):
        assert dmb.factor_canonical("NH4Cl") != dmb.factor_canonical("(NH4)2SO4")

    @pytest.mark.parametrize("name", ["NH4Cl", "nh4cl", "Ammonium chloride", "NH4Cl (1 g/L)"])
    def test_ammonium_chloride_spellings_canonicalize_to_nh4cl(self, name):
        assert dmb.factor_canonical(name) == "NH4Cl"

    @pytest.mark.parametrize("name", ["(NH4)2SO4", "NH42SO4", "Ammonium sulfate"])
    def test_ammonium_sulfate_spellings_are_untouched(self, name):
        assert dmb.factor_canonical(name) == "(NH4)2SO4"

    def test_det_md_b_shares_two_factors_with_mga_under_chemical_identity(self):
        m = dmb.compute_metrics(MGA_FACTORS, _arm(DET_MD_B))
        assert m["shared_factors"] == ["methanol", "phosphate"]
        assert m["M1_factor_jaccard"] == pytest.approx(2 / 10)
        assert "(NH4)2SO4" in m["mga_only_factors"]
        assert "NH4Cl" in m["det_only_factors"]

    def test_det_md_a_is_unaffected(self):
        m = dmb.compute_metrics(MGA_FACTORS, _arm(DET_MD_A))
        assert m["shared_factors"] == ["(NH4)2SO4", "CoCl2", "methanol", "phosphate"]
        assert m["M1_factor_jaccard"] == pytest.approx(0.5)

    def test_winner_factor_coverage_counts_two_for_det_md_b(self):
        cov = dmb.winner_factor_coverage(_arm(DET_MD_B), MGA_FACTORS)
        assert cov["n_covered_of_6"] == 2
        assert cov["coverage"]["(NH4)2SO4"] is False


class TestNamedFunctionalBucket:
    def test_the_ammonium_bucket_is_named_in_the_output(self):
        m = dmb.compute_metrics(MGA_FACTORS, _arm(DET_MD_B))
        assert m["functional_buckets"] == {"ammonium_source": ["(NH4)2SO4", "NH4Cl"]}

    def test_bucket_reading_reproduces_the_historical_one_third_for_det_md_b(self):
        m = dmb.compute_metrics(MGA_FACTORS, _arm(DET_MD_B))
        assert m["shared_functional_buckets"] == ["ammonium_source", "methanol", "phosphate"]
        assert m["M1_functional_bucket_jaccard"] == pytest.approx(1 / 3)

    def test_bucket_reading_leaves_det_md_a_at_one_half(self):
        m = dmb.compute_metrics(MGA_FACTORS, _arm(DET_MD_A))
        assert m["M1_functional_bucket_jaccard"] == pytest.approx(0.5)

    def test_bucket_is_reported_as_a_bucket_not_as_a_compound(self):
        assert dmb.factor_functional_bucket("NH4Cl") == "ammonium_source"
        assert dmb.factor_functional_bucket("(NH4)2SO4") == "ammonium_source"
        assert dmb.factor_functional_bucket("methanol") == "methanol"


def test_default_output_dir_is_not_the_archived_manuscript_run(monkeypatch):
    """#741: a bare invocation must never write into outputs/ablation_det_md/, the
    archived directory the manuscript reports -- after #718 that would silently
    replace its Det-MD-B Jaccard 0.333 with 0.20."""
    import argparse

    captured = {}

    def fake_parse_args(self, *a, **k):
        ns = argparse.Namespace()
        for action in self._actions:
            if action.dest != "help":
                ns.__dict__[action.dest] = action.default
        captured.update(ns.__dict__)
        raise SystemExit(0)

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", fake_parse_args)
    with pytest.raises(SystemExit):
        dmb.main()
    assert captured["output_dir"].name == "ablation_det_md_chemical_identity"
    assert captured["output_dir"] != dmb.REPO_ROOT / "outputs" / "ablation_det_md"


class TestBucketReadingHasItsOwnContingencyAndCoverage:
    """#742: under the bucket reading a reader used to see 3 shared buckets beside
    M2_contingency["(NH4)2SO4"] = false and n_covered_of_6 = 2 in the same file."""

    def test_det_md_b_contingency_agrees_with_its_bucket_jaccard(self):
        m = dmb.compute_metrics(MGA_FACTORS, {"factors": [{"name": n} for n in DET_MD_B]})
        assert m["M2_contingency"]["(NH4)2SO4"] is False
        assert m["M2_functional_bucket_contingency"]["(NH4)2SO4"] is True
        assert m["functional_bucket_of"]["(NH4)2SO4"] == "ammonium_source"
        assert list(m["M2_functional_bucket_contingency"]) == list(m["M2_contingency"])  # row-aligned
        assert sum(m["M2_functional_bucket_contingency"].values()) == len(m["shared_functional_buckets"]) == 3

    def test_two_mga_factors_in_one_bucket_both_survive(self, monkeypatch):
        """#801: keyed by bucket name, one of these two would have vanished."""
        monkeypatch.setattr(dmb, "FUNCTIONAL_BUCKETS", {"phosphate_source": ["phosphate", "PQQ"]})
        monkeypatch.setattr(dmb, "_BUCKET_OF", {"phosphate": "phosphate_source", "PQQ": "phosphate_source"})
        m = dmb.compute_metrics(MGA_FACTORS, {"factors": [{"name": "Total_Phosphate"}]})
        c = m["M2_functional_bucket_contingency"]  # keyed by CANONICAL MGA factor name
        assert c["phosphate"] is True and c["PQQ"] is True and len(c) == 6
        assert m["functional_bucket_of"]["PQQ"] == "phosphate_source"

    def test_det_md_b_coverage_is_two_by_identity_and_three_by_bucket(self):
        c = dmb.winner_factor_coverage({"factors": [{"name": n} for n in DET_MD_B]}, MGA_FACTORS)
        assert c["n_covered_of_6"] == 2 and c["n_covered_of_6_functional_bucket"] == 3
        assert c["coverage"]["(NH4)2SO4"] is False and c["coverage_functional_bucket"]["(NH4)2SO4"] is True

    def test_det_md_a_reads_the_same_both_ways(self):
        arm = {"factors": [{"name": n} for n in DET_MD_A]}
        m = dmb.compute_metrics(MGA_FACTORS, arm)
        c = dmb.winner_factor_coverage(arm, MGA_FACTORS)
        assert sum(m["M2_contingency"].values()) == sum(m["M2_functional_bucket_contingency"].values()) == 4
        assert c["n_covered_of_6"] == c["n_covered_of_6_functional_bucket"] == 4


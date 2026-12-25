"""Provenance gates of the composite follow-up runner."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import run_exploratory_anova as parent  # noqa: E402
import run_exploratory_composite as runner  # noqa: E402

from microgrowagents.analysis import exploratory_composite as ec  # noqa: E402


@pytest.mark.parametrize("precision", ["%.10g", "%.17g"])
def test_written_value_comparison_accepts_historical_and_current_precision(precision: str) -> None:
    """#1226: the shared writer's precision change must not break its consumer."""
    values = np.array([np.pi, 1.2345678901234567e-120])
    recorded = pd.Series([precision % value for value in values])
    assert runner._same_as_written(values, recorded, recorded_format=precision)
    changed = recorded.copy()
    changed.iloc[0] = "3.15"
    assert not runner._same_as_written(values, changed, recorded_format=precision)

def test_the_committed_plan_matches_its_pin_and_names_the_parent() -> None:
    plan = runner.load_composite_plan()
    assert plan["plan_id"] == "exploratory-anova-composite-followup-v1"
    assert plan["parent_plan"]["sha256"] == parent.ea.PLAN_SHA256
    assert plan["parent_plan"]["amendments_sha256"] == parent.AMENDMENTS_SHA256
    assert set(plan["models"]) == {"MQ", *ec.TESTED, "M3"}
    assert set(plan["endpoints"]) == set(runner.ENDPOINTS)


def test_a_changed_plan_is_refused(tmp_path: Path) -> None:
    path = tmp_path / ec.PLAN_RELPATH
    path.parent.mkdir(parents=True)
    path.write_bytes((REPO / ec.PLAN_RELPATH).read_bytes() + b"\n# edited\n")
    with pytest.raises(SystemExit, match="plan sha256"):
        runner.load_composite_plan(tmp_path)


def test_stage_b_refuses_without_a_passing_canary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "_gate", lambda args: ({}, {}, "0" * 40, []))
    args = runner.argparse.Namespace(out=tmp_path, endpoint="E1", data_root=tmp_path)
    with pytest.raises(SystemExit, match="canary"):
        runner.stage_b(args)
    (tmp_path / "canary").mkdir()
    (tmp_path / "canary" / "canary_check.json").write_text('{"passed": false}')
    with pytest.raises(SystemExit, match="canary"):
        runner.stage_b(args)


def _synthetic_results(root: Path) -> tuple[pd.DataFrame, np.ndarray]:
    """Stage-B result directories for every endpoint from one synthetic design."""
    rng = np.random.default_rng(1)
    rows, k = [], 0
    for plate in (1, 2, 3):
        cells = []
        for _ in range(23):
            k += 1
            cells.append((f"MPOB_{k:03d}", rng.uniform(1, 10, 6)))
        cells.append((parent.ea.CONTROL, np.full(6, 5.0)))
        for i, (condition, levels) in enumerate(cells):
            for w in range(4):
                pos = 4 * i + w
                rows.append({"condition": condition, "plate": plate,
                             "well": f"{'ABCDEFGH'[pos // 12]}{pos % 12 + 1:02d}", "y": 0.0,
                             **dict(zip(parent.ea.FACTORS, levels))})
    wells = ec.synthetic_wells(pd.DataFrame(rows), seed=2)
    result = ec.analyse(wells, B=99, cv_repeats=1, outlier=ec.OUTLIER)
    for endpoint in runner.ENDPOINTS:
        out = root / "results" / endpoint
        out.mkdir(parents=True)
        runner.write_result(result, out)
        parent.write_json(out / "run_metadata.json", {})
    return wells, (wells.condition == ec.OUTLIER).to_numpy()


@pytest.fixture()
def gated(monkeypatch: pytest.MonkeyPatch) -> None:
    parent_plan = parent.load_plan()
    monkeypatch.setattr(runner, "_gate", lambda args: ({}, parent_plan, "0" * 40, []))
    # The gate passed, so the tree is clean by construction; never ask the real checkout.
    monkeypatch.setattr(runner, "_tree_clean", lambda: True)


def test_summarize_reports_agreement_and_hashes_its_tables(tmp_path: Path, gated: None) -> None:
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path)
    with pytest.raises(SystemExit, match="Missing results"):
        runner.summarize(args)
    assert not (tmp_path / "summary").exists()
    _synthetic_results(tmp_path)
    runner.summarize(args)
    table = pd.read_csv(tmp_path / "summary" / "labels_by_endpoint.tsv", sep="\t")
    c123 = table[(table.model == "MQ_C123") & (table.endpoint != "E1")]
    assert set(c123.agrees_with_E1) == {"not_applicable"}
    assert set(c123.label_agrees_with_E1) == {"yes"}
    others = table[(table.model != "MQ_C123") & (table.endpoint != "E1")]
    assert set(others.agrees_with_E1) == {"yes"}
    meta = json.loads((tmp_path / "summary" / "run_metadata.json").read_text())
    assert len(meta["stage_b_tables_sha256"]) == 6
    assert meta["stage_b_tables_sha256"]["results/E1/labels.tsv"] == parent.sha256(
        tmp_path / "results" / "E1" / "labels.tsv")


def test_review_refuses_early_and_hashes_its_tables(tmp_path: Path, gated: None) -> None:
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path)
    with pytest.raises(SystemExit, match="before stage B"):
        runner.review(args)
    _synthetic_results(tmp_path)
    runner.review(args)
    out = tmp_path / "review" / "post_hoc_supplements"
    summary = json.loads((out / "summary.json").read_text())
    assert summary["E1"]["sets"] > 1000 and 0 <= summary["E1"]["share_of_random_sets_at_or_above_real"] <= 1
    meta = json.loads((out / "run_metadata.json").read_text())
    assert set(meta["stage_b_tables_sha256"]) == {
        f"results/{e}/{t}" for e in runner.ENDPOINTS
        for t in ("cells_with_composites.tsv", "composite_tests.tsv")}
    with pytest.raises(SystemExit):
        runner.review(args)  # never overwrites


def test_specificity_writes_a_new_directory_with_every_table(
    tmp_path: Path, gated: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path)
    with pytest.raises(SystemExit, match="before stage B"):
        runner.specificity(args)
    wells, failed = _synthetic_results(tmp_path)
    monkeypatch.setattr(runner, "SPECIFICITY_SIMS", 1)
    monkeypatch.setattr(runner, "SPECIFICITY_B", 99)
    monkeypatch.setattr(runner, "SPECIFICITY_CV_REPEATS", 1)
    monkeypatch.setattr(runner, "load_endpoint",
                        lambda endpoint, root, plan, blind: (wells.assign(y=np.nan), failed))
    runner.specificity(args)
    out = tmp_path / "review" / "post_hoc_specificity"
    for name in ("E1_union_diagnostic.tsv", "E4_random_baseline_constraint_factors.tsv",
                 "span_inside_interactions_round1.tsv", "E1_operating_characteristics_runs.tsv",
                 "E1_operating_characteristics_label_rates.tsv", "summary.json"):
        assert (out / name).stat().st_size > 0
    summary = json.loads((out / "summary.json").read_text())
    assert summary["E1"]["all_outlier_wells_fail_fit_gate"] is True
    assert summary["E1"]["C123_union"]["df_num"] == 4
    assert set(summary["E1"]["accounts_rate"]) == set(ec.SHARED_STREAM_TRUTHS)  # its recorded five
    meta = json.loads((out / "run_metadata.json").read_text())
    assert meta["stage"] == "specificity" and meta["settings"]["sims_per_truth"] == 1
    assert len(meta["stage_b_tables_sha256"]) == 6
    assert not (tmp_path / "review" / "post_hoc_supplements").exists()
    with pytest.raises(SystemExit):
        runner.specificity(args)


def _tiny_first_stage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[pd.DataFrame, np.ndarray]:
    """Stage-B results, a review baseline and a first specificity stage at tiny settings,
    with the zero truth renamed back to the recorded "null"."""
    wells, failed = _synthetic_results(tmp_path)
    monkeypatch.setattr(runner, "SPECIFICITY_SIMS", 1)
    monkeypatch.setattr(runner, "SPECIFICITY_B", 99)
    monkeypatch.setattr(runner, "SPECIFICITY_CV_REPEATS", 1)
    monkeypatch.setattr(runner, "SPECIFICITY_2_BASELINE_SETS", 40)
    monkeypatch.setattr(runner, "load_endpoint",
                        lambda endpoint, root, plan, blind: (wells.assign(y=np.nan), failed))
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path)
    runner.specificity(args)
    runs = tmp_path / "review" / "post_hoc_specificity" / "E1_operating_characteristics_runs.tsv"
    text = runs.read_text()
    assert "product_Co_PQQ" not in text, "the first stage keeps its five recorded truths"
    runs.write_text(text.replace("zero_surface", "null"))
    review = tmp_path / "review" / "post_hoc_supplements"
    review.mkdir(parents=True)
    parent.write_json(review / "run_metadata.json", {"table_float_format": parent.TSV_FLOAT_FORMAT})
    for endpoint in runner.ENDPOINTS:
        cells = pd.read_csv(tmp_path / "results" / endpoint / "cells_with_composites.tsv", sep="\t")
        cells = cells[[c for c in cells.columns if not c.startswith("comp:")]]
        parent.write_tsv(ec.random_composite_baseline(cells, cells.y.to_numpy(float), n_sets=40),
                         review / f"{endpoint}_random_composite_baseline.tsv")
    return wells, failed


def test_specificity_2_refuses_before_its_inputs_exist(tmp_path: Path, gated: None) -> None:
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path, sims=1, boot_draws=99, cv_repeats=1)
    with pytest.raises(SystemExit, match="before stage B"):
        runner.specificity_2(args)
    _synthetic_results(tmp_path)
    with pytest.raises(SystemExit, match="first specificity stage"):
        runner.specificity_2(args)
    assert not (tmp_path / "review" / "post_hoc_specificity_2").exists()


def test_specificity_2_reproduces_the_first_stage_and_writes_a_new_directory(
    tmp_path: Path, gated: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _tiny_first_stage(tmp_path, monkeypatch)
    first = sorted(p.name for p in (tmp_path / "review" / "post_hoc_specificity").iterdir())
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path, sims=1, boot_draws=99, cv_repeats=1)
    runner.specificity_2(args)
    out = tmp_path / "review" / "post_hoc_specificity_2"
    names = sorted(p.name for p in out.iterdir())
    for name in ("E1_operating_characteristics_runs_as_recorded.tsv",
                 "E1_operating_characteristics_runs_mpob009_excluded.tsv",
                 "E1_operating_characteristics_label_rates.tsv", "E1_noise_free_single_products.tsv",
                 "E1_noise_free_truths.tsv", "E4_osmolarity_forms.tsv",
                 "E2_random_baseline_constraint_factors_flagged.tsv",
                 "E1_union_diagnostic_elemental_cn.tsv", "summary.json", "run_metadata.json"):
        assert name in names and (out / name).stat().st_size > 0, name
    assert sorted(p.name for p in (tmp_path / "review" / "post_hoc_specificity").iterdir()) == first
    summary = json.loads((out / "summary.json").read_text())
    check = summary["E1"]["reproduction_of_first_stage_runs"]
    assert check["applicable"] is True and check["identical"] is True
    assert check["rows_compared"] == len(ec.SHARED_STREAM_TRUTHS) * len(ec.TESTED)
    rates = pd.read_csv(out / "E1_operating_characteristics_label_rates.tsv", sep="\t")
    assert set(rates.calibration) == {"as_recorded", "mpob009_excluded"}
    assert set(rates.truth) == set(ec.TRUTHS)
    noise = summary["E1"]["noise"]
    assert noise["mpob009_excluded"]["cell_sd"] != noise["as_recorded"]["cell_sd"]
    assert summary["E1"]["osmolarity_forms"]["forms"] == 60
    assert summary["E1"]["constraint_factor_baseline_deduplicated"]["sets"] <= 40
    assert "tie_rule" in summary["E1"]["constraint_factor_baseline_deduplicated"]
    assert summary["E1"]["all_factor_baseline"]["reproduces_recorded"] is True
    meta = json.loads((out / "run_metadata.json").read_text())
    # #1252 N4: the fixture fixes the tree state, so the record never reflects the
    # developer's checkout and the test needs no git.
    assert meta["stage"] == "specificity-2" and meta["tree_clean"] is True
    assert meta["settings"]["sims_per_truth"] == 1 and meta["settings"]["bootstrap_draws"] == 99
    assert len(meta["stage_b_tables_sha256"]) == 6
    assert "review/post_hoc_specificity/E1_operating_characteristics_runs.tsv" in meta["earlier_outputs_sha256"]
    assert meta["deviation"]["in_plan"] is False
    with pytest.raises(SystemExit):
        runner.specificity_2(args)  # never overwrites


def test_compare_runs_allows_only_the_truth_rename(tmp_path: Path) -> None:
    rows = pd.DataFrame(dict(truth=["fitted_M3", "zero_surface"], sim=[0, 0], model=["MQ_C1", "MQ_C1"],
                             label=["partial", "not_supported"], p_holm=[0.01, 0.7],
                             captured_share=[0.3, 0.1], parent_interaction_p=[0.001, 0.4]))
    new = tmp_path / "new.tsv"
    parent.write_tsv(pd.concat([rows, rows.assign(truth="product_Co_PQQ")]), new)
    old = tmp_path / "old.tsv"
    parent.write_tsv(rows.assign(truth=["fitted_M3", "null"]), old)
    out = runner.compare_runs(old, new)
    assert out["identical"] is True and out["rows_compared"] == 2 and out["rows_differing"] == 0
    parent.write_tsv(rows.assign(truth=["fitted_M3", "null"], p_holm=[0.01, 0.70000001]), old)
    out = runner.compare_runs(old, new)
    assert out["identical"] is False and out["rows_differing"] == 1
    parent.write_tsv(rows.assign(truth=["fitted_M3", "zero"]), old)
    assert runner.compare_runs(old, new)["identical"] is False


@pytest.mark.parametrize("recorded_format", ["%.10g", "%.17g"])
def test_compare_runs_distinguishes_numeric_agreement_from_text_identity(
    tmp_path: Path, recorded_format: str,
) -> None:
    """#1226 review: a new writer must still compare honestly with archived precision."""
    rows = pd.DataFrame({"truth": ["fitted_M3"], "sim": [0], "model": ["MQ_C1"],
                         "label": ["partial"], "p_holm": [np.pi / 10],
                         "captured_share": [np.pi / 10], "parent_interaction_p": [np.pi / 100]})
    old, new = tmp_path / "old.tsv", tmp_path / "new.tsv"
    rows.to_csv(old, sep="\t", index=False, float_format=recorded_format)
    parent.write_tsv(rows, new)
    result = runner.compare_runs(old, new, recorded_format=recorded_format)
    assert result["agrees_at_recorded_precision"] is True
    assert result["rows_differing"] == 0
    assert result["identical"] is (recorded_format == "%.17g")
    assert result["rows_text_differing"] == (1 if recorded_format == "%.10g" else 0)
    for column, changed in (("p_holm", 0.31), ("captured_share", 0.31),
                            ("parent_interaction_p", 0.03), ("sim", 1),
                            ("model", "MQ_C2"), ("label", "not_supported")):
        parent.write_tsv(rows.assign(**{column: changed}), new)
        assert runner.compare_runs(old, new, recorded_format=recorded_format)["agrees_at_recorded_precision"] is False
    if recorded_format == "%.17g":
        parent.write_tsv(rows.assign(captured_share=np.nextafter(np.pi / 10, 1.0)), new)
        assert runner.compare_runs(old, new, recorded_format=recorded_format)["agrees_at_recorded_precision"] is False


def test_short_recorded_float_does_not_downgrade_the_declared_precision(tmp_path: Path) -> None:
    """#1261: 0.5 is a valid 17-digit output; it must not silently use a 10-digit test."""
    recorded = pd.Series(["0.5"])
    changed = np.array([0.50000000001])
    assert runner._same_as_written(changed, recorded, recorded_format="%.10g")
    assert not runner._same_as_written(changed, recorded, recorded_format="%.17g")
    old, new = tmp_path / "old.tsv", tmp_path / "new.tsv"
    pd.DataFrame({"truth": ["fitted_M3"], "captured_share": [0.5]}).to_csv(old, sep="\t", index=False)
    parent.write_tsv(pd.DataFrame({"truth": ["fitted_M3"], "captured_share": changed}), new)
    assert not runner.compare_runs(old, new, recorded_format="%.17g")["agrees_at_recorded_precision"]


def test_recorded_precision_uses_legacy_contract_or_explicit_receipt() -> None:
    assert runner._table_float_format({}) == "%.10g"
    assert runner._table_float_format({"table_float_format": "%.17g"}) == "%.17g"
    with pytest.raises(ValueError, match="Unsupported recorded TSV"):
        runner._table_float_format({"table_float_format": "%.2g"})


@pytest.mark.parametrize("change", ["row_order", "extra_column", "missing_column"])
def test_precision_compatibility_preserves_table_structure(tmp_path: Path, change: str) -> None:
    rows = pd.DataFrame({"truth": ["fitted_M3", "fitted_M3"], "sim": [0, 1],
                         "captured_share": [np.pi / 10, np.pi / 5]})
    old, new = tmp_path / "old.tsv", tmp_path / "new.tsv"
    rows.to_csv(old, sep="\t", index=False, float_format="%.10g")
    if change == "row_order":
        changed = rows.iloc[::-1]
    elif change == "extra_column":
        changed = rows.assign(extra=0)
    else:
        changed = rows.drop(columns="sim")
    parent.write_tsv(changed, new)
    result = runner.compare_runs(old, new, recorded_format="%.10g")
    assert result["identical"] is False
    assert result["agrees_at_recorded_precision"] is False

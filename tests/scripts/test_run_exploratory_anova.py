"""Provenance gates of the exploratory ANOVA runner.

The runner must refuse to fit anything unless the frozen plan, any pre-registered
amendments, the working tree and every input are exactly what the plan records, and it
must never overwrite an earlier stage's outputs.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import run_exploratory_anova as runner  # noqa: E402

from microgrowagents.analysis import exploratory_anova as ea  # noqa: E402


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_the_committed_plan_matches_its_pin() -> None:
    plan = runner.load_plan()
    assert plan["plan_id"] == "exploratory-anova-factor-decomposition-v1"
    assert set(plan["endpoints"]) == {"E1", "E2", "E4"}
    assert runner.ENDPOINT_INPUTS.keys() == plan["endpoints"].keys()
    for keys in runner.ENDPOINT_INPUTS.values():
        assert set(keys) <= set(plan["inputs"])


def test_the_committed_amendments_match_their_pin_and_were_decided_before_fitting() -> None:
    amendments = runner.load_amendments()
    assert amendments is not None
    assert amendments["plan_sha256"] == ea.PLAN_SHA256
    assert amendments["decided_before_any_response_fit"] is True
    assert runner.analysis_settings(amendments) == {"boot_scheme": "hc2", "trigger_se": "HC2"}
    assert runner.named_pairs(amendments, "round1") == ["NH4:Succinate", "Methanol:PQQ"]
    assert runner.named_pairs(amendments, "round2") == ["Succinate:Methanol"]
    assert [a["id"] for a in amendments["amendments"]] == ["A1", "A2", "A3"]


def test_a_changed_plan_is_refused(tmp_path: Path) -> None:
    path = tmp_path / ea.PLAN_RELPATH
    path.parent.mkdir(parents=True)
    path.write_bytes((REPO / ea.PLAN_RELPATH).read_bytes() + b"\n# edited\n")
    with pytest.raises(SystemExit, match="plan sha256"):
        runner.load_plan(tmp_path)


def test_amendments_must_be_pinned_and_unchanged(tmp_path: Path) -> None:
    assert runner.load_amendments(tmp_path, None) is None
    path = tmp_path / runner.AMENDMENTS_RELPATH
    path.parent.mkdir(parents=True)
    body = yaml.safe_dump({"settings": {"boot_scheme": "hc2"}}).encode()
    path.write_bytes(body)
    with pytest.raises(SystemExit, match="none is pinned"):
        runner.load_amendments(tmp_path, None)
    with pytest.raises(SystemExit, match="amendments sha256"):
        runner.load_amendments(tmp_path, "0" * 64)
    loaded = runner.load_amendments(tmp_path, _sha(body))
    assert runner.analysis_settings(loaded) == {"boot_scheme": "hc2", "trigger_se": "HC3"}


def test_plan_settings_apply_without_amendments_and_unknown_keys_are_refused() -> None:
    assert runner.analysis_settings(None) == {"boot_scheme": "raw", "trigger_se": "HC3"}
    with pytest.raises(SystemExit, match="unknown amended setting"):
        runner.analysis_settings({"settings": {"alpha": 0.1}})


def test_inputs_must_match_the_plan(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "a.tsv").write_bytes(b"x\n1\n")
    plan = {"inputs": {"a": {"path": "data/a.tsv", "sha256": _sha(b"x\n1\n"), "entity": "ent:a"}}}
    rows = runner.verify_inputs(tmp_path, plan)
    assert rows[0]["observed"] == rows[0]["expected"] and rows[0]["entity"] == "ent:a"
    plan["inputs"]["a"]["sha256"] = "f" * 64
    with pytest.raises(SystemExit, match="a: data/a.tsv"):
        runner.verify_inputs(tmp_path, plan)
    plan["inputs"]["b"] = {"path": "data/missing.tsv", "sha256": "0" * 64}
    with pytest.raises(SystemExit, match="missing"):
        runner.verify_inputs(tmp_path, plan)


def test_a_dirty_tree_is_refused(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "test")
    (tmp_path / "f.txt").write_text("a\n")
    git("add", "f.txt")
    git("commit", "-q", "-m", "init")
    assert len(runner.clean_tree(tmp_path)) == 40
    (tmp_path / "untracked.txt").write_text("b\n")
    with pytest.raises(SystemExit, match="not clean"):
        runner.clean_tree(tmp_path)


def test_outputs_are_never_overwritten(tmp_path: Path) -> None:
    target = runner.new_directory(tmp_path / "results" / "E1")
    (target / "tests.tsv").write_text("x\n")
    with pytest.raises(SystemExit, match="non-empty"):
        runner.new_directory(target)


def test_future_tsv_writes_preserve_binary64_values(tmp_path: Path) -> None:
    """#1226: future saved tables must support exact downstream recomputation."""
    values = np.array([np.pi, np.nextafter(1.0, 2.0), 1.2345678901234567e-120, -1.2345678901234567e120])
    path = tmp_path / "values.tsv"
    runner.write_tsv(pd.DataFrame({"value": values}), path)
    restored = pd.read_csv(path, sep="\t", float_precision="round_trip")
    np.testing.assert_array_equal(restored.value.to_numpy(), values)


@pytest.fixture
def e1_inputs(tmp_path: Path) -> tuple[Path, dict]:
    """Minimal E1 response table plus a separately recorded, rounded factor layout."""
    conditions = pd.DataFrame({"condition": ["MPOB_001", "ctrl_media"], **{
        column: [0.123456789 + i, 0.5 + i] for i, column in enumerate(ea.R2_COLUMNS.values())
    }})
    wells = pd.DataFrame({"Condition_ID": ["MPOB_001", "ctrl_media"], "Plate": [1, 1],
                          "Well": ["A01", "A02"], "fit_quality_ok": [True, False],
                          "AUC_above_baseline": [1.5, 0.75]})
    layout = wells[["Condition_ID", "Plate", "Well"]].merge(
        conditions.rename(columns={"condition": "Condition_ID"}), on="Condition_ID"
    )
    layout[list(ea.R2_COLUMNS.values())] = layout[list(ea.R2_COLUMNS.values())].round(6)
    layout["Well"] = ["A1", "A2"]  # equivalent physical identities
    wells.to_csv(tmp_path / "wells.tsv", sep="\t", index=False)
    conditions.to_csv(tmp_path / "conditions.csv", index=False)
    layout.to_csv(tmp_path / "layout.csv", index=False)
    return tmp_path, {"inputs": {
        "r2_per_well_590": {"path": "wells.tsv"},
        "r2_condition_table": {"path": "conditions.csv"},
        "r2_arsenazo_wide": {"path": "layout.csv"},
    }}


def test_e1_crosschecks_layout_and_keeps_its_response_and_full_precision_levels(e1_inputs) -> None:
    root, plan = e1_inputs
    wells, failed = runner.load_e1(root, plan, "AUC_above_baseline")
    assert wells.y.tolist() == [1.5, 0.75]
    assert failed.tolist() == [False, True]
    assert wells.Phosphate.iloc[0] == 0.123456789
    assert runner.load_e1(root, plan, None)[0].y.isna().all()


@pytest.mark.parametrize("defect", ["factor", "missing_factor", "nan_factor", "condition", "well", "missing", "duplicate"])
def test_e1_refuses_inconsistent_factor_layout(e1_inputs, defect: str) -> None:
    """#1226: the 590-nm table has no factor columns; the pinned layout must be checked."""
    root, plan = e1_inputs
    path = root / "layout.csv"
    layout = pd.read_csv(path)
    if defect == "factor":
        layout.loc[0, "Phosphates"] += 1.0
    elif defect == "missing_factor":
        layout = layout.drop(columns="Phosphates")
    elif defect == "nan_factor":
        layout.loc[0, "Phosphates"] = np.nan
    elif defect == "condition":
        layout["Condition_ID"] = layout.Condition_ID.iloc[::-1].to_numpy()
        # Keep each condition's factor levels valid, isolating the layout mismatch.
        layout[list(ea.R2_COLUMNS.values())] = layout[list(ea.R2_COLUMNS.values())].iloc[::-1].to_numpy()
    elif defect == "well":
        layout.loc[0, "Well"] = "B01"
    elif defect == "missing":
        layout = layout.iloc[1:]
    else:
        layout = pd.concat([layout, layout.iloc[:1]], ignore_index=True)
    layout.to_csv(path, index=False)
    with pytest.raises(ValueError, match="factor|layout"):
        runner.load_e1(root, plan, "AUC_above_baseline")


def test_deviation_log_is_append_only_and_deduplicated(tmp_path: Path) -> None:
    entry = {"kind": "pre_stage_b_amendment", "id": "A1"}
    runner.append_deviation(tmp_path, entry)
    runner.append_deviation(tmp_path, entry)
    runner.append_deviation(tmp_path, {"kind": "note", "id": "N1"})
    lines = (tmp_path / "deviations.jsonl").read_text().splitlines()
    assert [json.loads(line)["id"] for line in lines] == ["A1", "N1"]


def test_plots_survive_intervals_that_exclude_their_estimate(tmp_path: Path) -> None:
    # A wild-bootstrap percentile interval for a small variance fraction can lie wholly
    # above the estimate (upward bias); plotting must not assume it contains the estimate.
    rng = np.random.default_rng(0)
    rows = []
    for plate in (1, 2, 3):
        cells = [(f"MPOB_{plate}{k:02d}", rng.uniform(1, 10, 6)) for k in range(23)]
        cells.append((ea.CONTROL, np.full(6, 5.0)))
        for k, (condition, levels) in enumerate(cells):
            for w in range(4):
                pos = 4 * k + w
                rows.append({"condition": condition, "plate": plate,
                             "well": f"{'ABCDEFGH'[pos // 12]}{pos % 12 + 1:02d}",
                             "y": rng.normal(), **dict(zip(ea.FACTORS, levels))})
    wells = pd.DataFrame(rows)
    result = ea.analyse_endpoint(
        wells, B=99, cv_repeats=1, positions=False, boot_scheme="hc2", trigger_se="HC2"
    )
    fr = result.fractions.set_index("quantity")
    fr.loc["seq:int", ["boot_hc2_low", "boot_hc2_high"]] = fr.loc["seq:int", "value"] + np.array([0.05, 0.2])
    result.fractions = fr.reset_index()
    runner.plot_result(result, tmp_path, positions=False)
    assert (tmp_path / "variance_fractions.png").stat().st_size > 0
    assert (tmp_path / "cross_validation.png").stat().st_size > 0


def test_review_stage_refuses_early_and_reproduces_stage_b(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan, amendments = runner.load_plan(), runner.load_amendments()
    monkeypatch.setattr(runner, "_gate", lambda args: (plan, amendments, "0" * 40, []))
    args = runner.argparse.Namespace(out=tmp_path, data_root=tmp_path)
    with pytest.raises(SystemExit, match="before stage B"):
        runner.review(args)

    rng = np.random.default_rng(1)
    rows = []
    for plate in (1, 2, 3):
        cells = [(f"MPOB_{plate}{k:02d}", rng.uniform(1, 10, 6)) for k in range(23)]
        cells.append((ea.CONTROL, np.full(6, 5.0)))
        for k, (condition, levels) in enumerate(cells):
            for w in range(4):
                pos = 4 * k + w
                rows.append({"condition": condition, "plate": plate,
                             "well": f"{'ABCDEFGH'[pos // 12]}{pos % 12 + 1:02d}", "y": 0.0,
                             **dict(zip(ea.FACTORS, levels))})
    coef = {"lin:Phosphate": 0.4, "int:Phosphate:NH4": 0.3, "sq:Methanol": -0.2}
    wells = ea.synthetic_wells(pd.DataFrame(rows), coef, seed=2)
    failed: np.ndarray = np.zeros(len(wells), bool)
    result = ea.analyse_endpoint(wells, positions=False, boot_scheme="hc2", trigger_se="HC2")
    for endpoint in ("E1", "E2", "E4"):
        out = tmp_path / "results" / endpoint
        out.mkdir(parents=True)
        runner.write_tsv(result.cells, out / "cells.tsv")
        runner.write_tsv(result.coefficients, out / "coefficients_M3_plate.tsv")
        runner.write_tsv(result.fractions, out / "fractions.tsv")
        runner.write_tsv(result.sensitivity_tests, out / "sensitivity_tests.tsv")
        runner.write_json(out / "cv_paired.json", result.cv_paired)
        runner.write_json(out / "run_metadata.json", {})
    monkeypatch.setattr(runner, "load_e1", lambda root, plan, response: (wells, failed))
    runner.review(args)
    review = tmp_path / "review" / "post_hoc_supplements"
    summary = json.loads((review / "summary.json").read_text())
    assert summary["E1"]["cv_reproduces_stage_b"] is True and summary["boot_scheme"] == "hc2"
    for name in ("E1_interactions_holm_by_se.tsv", "E2_fraction_intervals.tsv",
                 "E4_fractions_by_origin.tsv", "E1_cv_paired_fragility.tsv"):
        assert (review / name).stat().st_size > 0
    meta = json.loads((review / "run_metadata.json").read_text())
    assert "results/E1/cv_paired.json" in meta["stage_b_tables_sha256"]
    assert len(meta["stage_b_tables_sha256"]) == 11

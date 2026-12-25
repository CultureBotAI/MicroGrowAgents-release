"""Prepare scoring reports privately without altering retained reports (#1371, #1396).

Fixtures contain only invented evidence rows and empty registers. No model or
scientific producer is invoked; optional-import failures use the real loader.
"""
from __future__ import annotations

import importlib.abc
import json
import sys
from pathlib import Path

import pytest
import yaml

from microgrowagents.analysis.agentic_evidence import freeze_files, verify_bundle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
import score_program  # noqa: E402
import run_program  # noqa: E402


def write(root: Path, name: str, value: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value)
    return path


@pytest.fixture
def scoring_case(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    root = tmp_path / "repo"
    rows = {
        "mediadive/mediadive_methylotroph_ingredients.csv": (
            "media_id,ingredient_name,grams_per_liter,amount,unit\n"
            "a,Methanol,1,1,g/L\nb,Methanol,3,3,g/L\n"),
        "mediadive/mediadive_methylotroph_media.csv": "media_id\na\nb\n",
        "ingredient_properties.csv": "Component\nMethanol\n",
        "genome_products.tsv": "product\ninvented annotation\n",
    }
    sources = {name: write(root, "inputs/" + name, text) for name, text in rows.items()}
    freeze_files(sources, root / "evidence")
    rules = {"molar_masses": {"methanol": 32.04}, "fact_candidates": [],
             "fixed_patterns": [], "genome_patterns": {}, "n_factors": 1}
    write(root, "rules.yaml", yaml.safe_dump(rules))
    reference = {"indices": {"primary": {"Methanol": 1.0}},
                 "active_threshold": 0.05, "indeterminate_floor": 0.01,
                 "historical_factors": ["Methanol"],
                 "historical_declared_ranges_mM": {"Methanol": [1.0, 3.0]},
                 "winners_mM": {"invented": {"Methanol": 2.0}},
                 "base_mM": {"Methanol": 1.0}, "issue_named_winners": ["invented"]}
    write(root, "reference.json", json.dumps(reference))
    write(root, "provenance/prereg/response_surface_reference_v1.json",
          json.dumps({"endpoints": {}}))
    config = {"registered_phases": ["ladder"], "models": {"primary": "synthetic-model"},
              "sampling": {"runs_per_model_per_ladder_arm": 1, "run_order_seed": 0},
              "execution": {"harness": "synthetic test"},
              "paths": {"evidence": "evidence", "d1_rules": "rules.yaml",
                        "reference": "reference.json", "results": "outputs/synthetic"},
              "comparisons": {"collapse_below": 0.5},
              "exclusions": {"scored": [], "documented_ground_patterns": {}}}
    config_path = write(root, "config.yaml", yaml.safe_dump(config))
    output = root / "reports" / "final"
    monkeypatch.setattr(score_program, "ROOT", root)
    monkeypatch.setattr(run_program, "ROOT", root)
    monkeypatch.setattr(sys, "argv", ["score_program", "--config", str(config_path),
                                      "--output", str(output)])
    return {"root": root, "config": config, "config_path": config_path, "output": output}


class MissingMatplotlib(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "matplotlib" or fullname.startswith("matplotlib."):
            raise ModuleNotFoundError("No module named 'matplotlib'", name="matplotlib")
        return None


def test_missing_optional_dependency_never_publishes_partial_report(scoring_case, monkeypatch):
    for name in list(sys.modules):
        if name == "det_md_baseline" or name == "matplotlib" or name.startswith("matplotlib."):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setattr(sys, "meta_path", [MissingMatplotlib(), *sys.meta_path])
    with pytest.raises(ModuleNotFoundError) as caught:
        score_program.main()
    assert caught.value.name == "matplotlib"
    assert not scoring_case["output"].exists()


def test_late_fault_preparation_failure_never_publishes_partial_report(scoring_case):
    config = scoring_case["config"]
    config["registered_phases"] = ["fault"]
    config["paths"]["faults"] = "faults.json"
    write(scoring_case["root"], "faults.json", json.dumps({
        "models": ["primary"], "arms": ["L2"], "runs_per_model_arm_case": 1,
        "deterministic_control": "synthetic control",
        "cases": [{"id": "invented", "mutation": {"file": "absent/fixture.csv", "append": "x"}}],
    }))
    scoring_case["config_path"].write_text(yaml.safe_dump(config))
    with pytest.raises(FileNotFoundError):
        score_program.main()
    assert not scoring_case["output"].exists()


@pytest.mark.parametrize("kind", ["file", "empty", "nonempty", "symlink", "dangling"])
def test_existing_report_entry_is_preserved(scoring_case, kind):
    output = scoring_case["output"]
    output.parent.mkdir()
    if kind == "file":
        output.write_text("retained file")
    elif kind in {"symlink", "dangling"}:
        target = output.with_name("target")
        if kind == "symlink":
            target.mkdir()
            (target / "sentinel").write_text("retained target")
        output.symlink_to(target)
    else:
        output.mkdir()
        if kind == "nonempty":
            (output / "sentinel").write_text("retained report")
    before = output.lstat()
    with pytest.raises(FileExistsError):
        score_program.main()
    after = output.lstat()
    assert (after.st_ino, after.st_mode, after.st_size, after.st_mtime_ns) == (
        before.st_ino, before.st_mode, before.st_size, before.st_mtime_ns)
    if kind == "file":
        assert output.read_text() == "retained file"
    elif kind == "nonempty":
        assert (output / "sentinel").read_text() == "retained report"
    elif kind == "symlink":
        assert (output / "sentinel").read_text() == "retained target"
    elif kind == "dangling":
        assert output.is_symlink() and not output.exists()


def test_report_is_private_until_sealed_and_verified(scoring_case, monkeypatch):
    output = scoring_case["output"]
    original = score_program.seal_report

    def seal(report, *args):
        assert not output.exists()
        original(report, *args)
        assert verify_bundle(report) == []

    monkeypatch.setattr(score_program, "seal_report", seal)
    assert score_program.main() == 0
    assert verify_bundle(output) == []
    assert json.loads((output / "summary.json").read_text())["status"] == "INCOMPLETE"


@pytest.mark.parametrize("kind", ["empty", "nonempty", "symlink"])
def test_late_competitor_is_never_replaced(scoring_case, monkeypatch, kind):
    output = scoring_case["output"]
    original = score_program.seal_report

    def seal(report, *args):
        assert report != output
        original(report, *args)
        if kind == "symlink":
            output.symlink_to(output.with_name("absent-target"))
        else:
            output.mkdir()
            if kind == "nonempty":
                (output / "sentinel").write_text("competitor bytes")

    monkeypatch.setattr(score_program, "seal_report", seal)
    with pytest.raises(FileExistsError):
        score_program.main()
    if kind == "symlink":
        assert output.is_symlink() and not output.exists()
    else:
        assert sorted(p.name for p in output.iterdir()) == ([] if kind == "empty" else ["sentinel"])
        if kind == "nonempty":
            assert (output / "sentinel").read_text() == "competitor bytes"


def test_sealed_report_tampering_is_detected_before_publication(scoring_case, monkeypatch):
    output = scoring_case["output"]
    original = score_program.seal_report

    def seal(report, *args):
        original(report, *args)
        with (report / "deterministic.json").open("a") as stream:
            stream.write(" ")

    monkeypatch.setattr(score_program, "seal_report", seal)
    with pytest.raises(ValueError, match="invalid prepared report:.*checksum mismatch"):
        score_program.main()
    assert not output.exists()
    stages = list(output.parent.glob(".score-report-*"))
    assert len(stages) == 1
    assert verify_bundle(stages[0])


def test_register_drift_preserves_failure_and_private_evidence(scoring_case, monkeypatch):
    output = scoring_case["output"]
    original = score_program.seal_report

    def seal(report, register, *args):
        register.parent.mkdir(parents=True)
        register.write_text("changed during preparation\n")
        original(report, register, *args)

    monkeypatch.setattr(score_program, "seal_report", seal)
    with pytest.raises(ValueError, match="run register changed while scoring"):
        score_program.main()
    assert not output.exists()
    stages = list(output.parent.glob(".score-report-*"))
    assert len(stages) == 1
    assert (stages[0] / "trace_audit.json").is_file()
    assert not (stages[0] / "MANIFEST.json").exists()


def test_unavailable_exclusive_publication_retains_the_sealed_private_report(scoring_case, monkeypatch):
    import errno

    output = scoring_case["output"]

    def unavailable(*args):
        raise OSError(errno.ENOTSUP, "exclusive publication unavailable")

    monkeypatch.setattr(score_program, "rename_exclusively", unavailable)
    with pytest.raises(OSError) as caught:
        score_program.main()
    assert caught.value.errno == errno.ENOTSUP
    assert not output.exists()
    stages = list(output.parent.glob(".score-report-*"))
    assert len(stages) == 1
    assert verify_bundle(stages[0]) == []


@pytest.mark.parametrize("kind", ["candidate", "parent"])
def test_publication_boundary_substitution_cannot_report_success(scoring_case, monkeypatch, kind):
    output = scoring_case["output"]
    original = score_program.rename_exclusively
    retained = {}

    def substitute(parent, source, destination):
        if kind == "candidate":
            candidate = output.parent / source
            saved = output.parent / "retained-original-stage"
            candidate.rename(saved)
            candidate.mkdir()
            (candidate / "sentinel").write_text("replacement candidate")
            retained["path"] = saved
        else:
            saved = output.parent.with_name("retained-original-parent")
            output.parent.rename(saved)
            output.parent.mkdir()
            (output.parent / "sentinel").write_text("replacement parent")
            retained["path"] = saved / destination
        original(parent, source, destination)

    monkeypatch.setattr(score_program, "rename_exclusively", substitute)
    with pytest.raises(ValueError, match="changed|invalid"):
        score_program.main()
    assert verify_bundle(retained["path"]) == []
    if kind == "candidate":
        assert (output / "sentinel").read_text() == "replacement candidate"
        assert not (output / "MANIFEST.json").exists()
    else:
        assert not output.exists()
        assert (output.parent / "sentinel").read_text() == "replacement parent"


@pytest.mark.parametrize("reseal", [False, True])
def test_publication_boundary_payload_changes_cannot_report_success(scoring_case, monkeypatch, reseal):
    output = scoring_case["output"]
    original = score_program.rename_exclusively

    def change_payload(parent, source, destination):
        candidate = output.parent / source
        summary = candidate / "summary.json"
        inventory = candidate / "MANIFEST.json"
        (output.parent / "retained-original-summary.json").write_bytes(summary.read_bytes())
        (output.parent / "retained-original-manifest.json").write_bytes(inventory.read_bytes())
        summary.write_bytes(summary.read_bytes() + b"\n")
        if reseal:
            manifest = json.loads(inventory.read_text())
            row = next(row for row in manifest["files"] if row["path"] == "summary.json")
            row["sha256"] = score_program.digest(summary)
            row["size_bytes"] = summary.stat().st_size
            inventory.write_text(json.dumps(manifest))
            assert verify_bundle(candidate) == []
        original(parent, source, destination)

    monkeypatch.setattr(score_program, "rename_exclusively", change_payload)
    with pytest.raises(ValueError, match="invalid published report|sealed report manifest changed"):
        score_program.main()
    assert output.is_dir()
    assert bool(verify_bundle(output)) is not reseal
    assert (output.parent / "retained-original-summary.json").is_file()
    assert (output.parent / "retained-original-manifest.json").is_file()

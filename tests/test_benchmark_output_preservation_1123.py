"""Real-file preservation controls for uncertainty replay (#1123, #1127, #1128, #1130, #1131)."""

from __future__ import annotations

import csv
import importlib.util
import errno
import json
import stat
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.file_preservation import unchanged_fields

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/benchmark/benchmark_uncertainty.py"
spec = importlib.util.spec_from_file_location("benchmark_output_preservation", SCRIPT)
assert spec is not None and spec.loader is not None
bu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bu)


def _snapshot(root: Path) -> dict[str, bytes | str]:
    return {
        p.relative_to(root).as_posix(): str(p.readlink()) if p.is_symlink() else p.read_bytes()
        for p in root.rglob("*") if p.is_symlink() or p.is_file()
    }


@pytest.mark.parametrize("kind", ["populated", "empty", "file", "directory_link", "file_link", "dangling_link"])
def test_existing_destination_refused_before_loading_inputs(tmp_path: Path, kind: str) -> None:
    """Even an empty destination or dangling link is owned by the caller."""
    out = tmp_path / "output"
    if kind in ("populated", "empty"):
        out.mkdir()
        if kind == "populated":
            (out / "RUN_METADATA.json").write_text('{"retained": true}')
    elif kind == "file":
        out.write_bytes(b"retained")
    else:
        target = tmp_path / "target"
        if kind == "directory_link":
            target.mkdir()
            (target / "RUN_METADATA.json").write_bytes(b"retained")
        elif kind == "file_link":
            target.write_bytes(b"retained")
        out.symlink_to(target, target_is_directory=kind == "directory_link")
    before = _snapshot(tmp_path)
    # Deliberately unavailable inputs prove that refusal precedes fitting/loading.
    with pytest.raises(SystemExit, match="output.*exists|existing output"):
        bu.main(["--merged", str(tmp_path / "missing.csv"), "--output-dir", str(out)])
    assert _snapshot(tmp_path) == before
    assert out.exists() or out.is_symlink()


@pytest.fixture(scope="module")
def benchmark_inputs(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """A real six-condition CSV and independently calculated sibling-model scores."""
    root = tmp_path_factory.mktemp("benchmark-preservation-inputs")
    merged = root / "minimal.csv"
    with merged.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["condition", *bu.rdb.FACTORS, "AUC_590_mean"])
        for i, y in enumerate([1, 3, 2, 8, 5, 11]):
            writer.writerow([f"test{i}", i+1, i+2, (i+1)*0.001, i+3, i+4, (i+1)*0.0001, y])
    X, y, _ = bu.rdb.load(merged, "AUC_590_mean")
    archived = root / "benchmark_results.tsv"
    with archived.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(["model", "R2", "MAE", "Spearman_rho", "Precision@5"])
        for label, model in bu.rdb.models().items():
            writer.writerow([label, *bu.rdb.metrics(y, bu.rdb.loocv(model, X, y))])
    return merged, archived


def test_custom_archive_directory_preserved(tmp_path: Path, benchmark_inputs: tuple[Path, Path]) -> None:
    merged, reference = benchmark_inputs
    archive = tmp_path / "predictions.tsv"
    archive.write_bytes(reference.read_bytes())
    (tmp_path / "RUN_METADATA.json").write_text('{"retained": true}')
    before = _snapshot(tmp_path)
    with pytest.raises(SystemExit, match="output.*exists|existing output|archived benchmark directory"):
        bu.main(["--merged", str(merged), "--archived", str(archive), "--output-dir", str(tmp_path), "--n-boot", "20"])
    assert _snapshot(tmp_path) == before


def test_destination_created_during_fit_is_preserved(
    tmp_path: Path, benchmark_inputs: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    merged, archived = benchmark_inputs
    out = tmp_path / "result"
    original = bu.loocv_with_std

    def concurrent_creation(*args: Any) -> Any:
        predictions = original(*args)
        out.mkdir(exist_ok=True)
        (out / "RUN_METADATA.json").write_bytes(b"concurrent owner")
        return predictions

    monkeypatch.setattr(bu, "loocv_with_std", concurrent_creation)
    with pytest.raises((FileExistsError, SystemExit), match="exists|existing output"):
        bu.main(["--merged", str(merged), "--archived", str(archived), "--output-dir", str(out), "--n-boot", "20"])
    assert _snapshot(out) == {"RUN_METADATA.json": b"concurrent owner"}


def test_new_destination_runs_real_models_and_preserves_inputs(
    tmp_path: Path, benchmark_inputs: tuple[Path, Path],
) -> None:
    merged, archived = benchmark_inputs
    before = (merged.read_bytes(), archived.read_bytes())
    out = tmp_path / "new" / "result"
    bu.main(["--merged", str(merged), "--archived", str(archived), "--output-dir", str(out), "--n-boot", "20"])
    assert set(_snapshot(out)) == {"predictions.tsv", "uncertainty_results.json", "uncertainty_results.md", "RUN_METADATA.json"}
    assert json.loads((out / "uncertainty_results.json").read_text())["reproduction_of_archived_table"]["reproduced"] is True
    assert (merged.read_bytes(), archived.read_bytes()) == before
    ordinary = tmp_path / "ordinary.txt"
    with ordinary.open("x") as stream:
        stream.write("mode control")
    expected_mode = stat.S_IMODE(ordinary.stat().st_mode)
    assert all(stat.S_IMODE(path.stat().st_mode) == expected_mode for path in out.iterdir())


@pytest.mark.parametrize("replacement", ["symlink", "directory"])
def test_replaced_directory_cannot_redirect_reports_into_archive(
    tmp_path: Path, benchmark_inputs: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch, replacement: str,
) -> None:
    """A competitor at the publication boundary cannot receive reports (#1127)."""
    merged, archived = benchmark_inputs
    archive_root = tmp_path / "archive"
    archive_root.mkdir()
    (archive_root / "benchmark_results.tsv").write_bytes(archived.read_bytes())
    (archive_root / "retained.json").write_bytes(b"retained archive")
    before = _snapshot(archive_root)
    out = tmp_path / "result"
    publish = bu._publish_directory_exclusively
    candidates = []

    def replace_before_publication(candidate: Path, destination: Path) -> None:
        candidates.append(candidate)
        if replacement == "symlink":
            out.symlink_to(archive_root, target_is_directory=True)
        else:
            archive_root.rename(out)
        publish(candidate, destination)

    monkeypatch.setattr(bu, "_publish_directory_exclusively", replace_before_publication)
    with pytest.raises(FileExistsError):
        bu.main(["--merged", str(merged), "--archived", str(archive_root / "benchmark_results.tsv"),
                 "--output-dir", str(out), "--n-boot", "20"])
    assert _snapshot(archive_root if replacement == "symlink" else out) == before
    assert out.is_symlink() is (replacement == "symlink")
    assert len(candidates) == 1
    assert set(_snapshot(candidates[0])) == {
        "predictions.tsv", "uncertainty_results.json", "uncertainty_results.md", "RUN_METADATA.json",
    }


@pytest.mark.parametrize("kind", ["populated", "empty", "file", "directory_link", "file_link", "dangling_link"])
def test_native_publication_preserves_every_existing_entry(tmp_path: Path, kind: str) -> None:
    """Exercise the real platform rename, including its empty-directory refusal."""
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "report.json").write_bytes(b"new report")
    out = tmp_path / "output"
    if kind in ("populated", "empty"):
        out.mkdir()
        if kind == "populated":
            (out / "retained").write_bytes(b"retained")
    elif kind == "file":
        out.write_bytes(b"retained")
    else:
        target = tmp_path / "target"
        if kind == "directory_link":
            target.mkdir()
            (target / "retained").write_bytes(b"retained")
        elif kind == "file_link":
            target.write_bytes(b"retained")
        out.symlink_to(target, target_is_directory=kind == "directory_link")
    before = _snapshot(tmp_path)
    identity = unchanged_fields(out.lstat())
    with pytest.raises(FileExistsError):
        bu._publish_directory_exclusively(candidate, out)
    assert _snapshot(tmp_path) == before
    assert unchanged_fields(out.lstat()) == identity
    assert candidate.is_dir()


def test_native_publication_moves_complete_candidate(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "report.json").write_bytes(b"complete report")
    out = tmp_path / "output"
    before = _snapshot(candidate)
    bu._publish_directory_exclusively(candidate, out)
    assert _snapshot(out) == before
    assert not candidate.exists()


def test_unsupported_platform_preserves_candidate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "report.json").write_bytes(b"retained candidate")
    out = tmp_path / "output"
    before = _snapshot(tmp_path)
    monkeypatch.setattr(bu.sys, "platform", "unsupported")
    with pytest.raises(OSError) as exc:
        bu._publish_directory_exclusively(candidate, out)
    assert exc.value.errno == errno.ENOTSUP
    assert _snapshot(tmp_path) == before
    assert not out.exists()


@pytest.mark.parametrize("version", [(3, 10, 14), (3, 11, 9), (3, 12, 3)])
def test_older_windows_refuses_before_creating_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: tuple[int, int, int],
) -> None:
    """Earlier Windows runtimes ignore mkdir's private mode (#1130)."""
    monkeypatch.setattr(bu, "sys", SimpleNamespace(platform="win32", version_info=version))
    out = tmp_path / "reports"
    with pytest.raises(OSError, match="private staging"):
        with bu._staged_output_directory(out):
            pass
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["candidate", "output"])
def test_native_publication_rejects_nul_without_path_truncation(tmp_path: Path, name: str) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    (candidate / "report.json").write_bytes(b"retained candidate")
    out = tmp_path / "output"
    before = _snapshot(tmp_path)
    source_arg = Path(str(candidate) + "\x00suffix") if name == "candidate" else candidate
    out_arg = Path(str(out) + "\x00suffix") if name == "output" else out
    with pytest.raises(ValueError, match="null|NUL"):
        bu._publish_directory_exclusively(source_arg, out_arg)
    assert _snapshot(tmp_path) == before
    assert not out.exists()


@pytest.mark.parametrize("version", [(3, 10, 15), (3, 11, 10), (3, 12, 4), (3, 13, 0), (3, 14, 0)])
def test_updated_windows_versions_allow_private_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, version: tuple[int, int, int],
) -> None:
    """Test version selection without pretending to execute Windows ACL calls."""
    monkeypatch.setattr(bu, "sys", SimpleNamespace(platform="win32", version_info=version))
    out = tmp_path / "reports"
    with pytest.raises(RuntimeError, match="stop before publication"):
        with bu._staged_output_directory(out) as candidate:
            assert candidate.parent == out.parent
            assert candidate.is_dir()
            raise RuntimeError("stop before publication")
    assert candidate.is_dir()
    assert not out.exists()


_REQUIRED_ARCHIVE_ROWS = "".join(f"{model}\t0.25\n" for model in bu.rdb.models())


@pytest.mark.parametrize("contents", [
    None,
    "",
    "model\tR2\n",
    "model\tMAE\n" + _REQUIRED_ARCHIVE_ROWS,
    "R2\n0.25\n",
    "model\tR2\tR2\nRandomForest\t0.25\t0.25\n",
    "model\tR2\nRandomForest\t0.25\textra\n",
    "model\tR2\nRandomForest\n",
    'model\tR2\n"unterminated\t0.25\n',
    "model\tR2\n\t0.25\n" + _REQUIRED_ARCHIVE_ROWS,
    "model\tR2\n" + _REQUIRED_ARCHIVE_ROWS + "RandomForest\t0.25\n",
    *["model\tR2\n" + "".join(row for row in _REQUIRED_ARCHIVE_ROWS.splitlines(keepends=True)
                                if not row.startswith(model + "\t")) for model in bu.rdb.models()],
    *["model\tR2\n" + _REQUIRED_ARCHIVE_ROWS.replace("RandomForest\t0.25", "RandomForest\t" + value)
      for value in ["", "not-a-number", "nan", "+inf", "-inf"]],
])
def test_invalid_archive_refused_before_loading_or_fitting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, contents: str | None,
) -> None:
    """The replay contract must be established before scientific work (#1124)."""
    archived = tmp_path / "reference.tsv"
    if contents is not None:
        archived.write_text(contents)
    out = tmp_path / "reports"
    before = _snapshot(tmp_path)

    def unexpected_load(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("invalid archive reached data loading")

    monkeypatch.setattr(bu.rdb, "load", unexpected_load)
    with pytest.raises(SystemExit, match="archived benchmark"):
        bu.main(["--merged", str(tmp_path / "unavailable.csv"), "--archived", str(archived),
                 "--output-dir", str(out), "--n-boot", "20"])
    assert _snapshot(tmp_path) == before
    assert not out.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == (["reference.tsv"] if contents is not None else [])


@pytest.mark.parametrize("model", list(bu.rdb.models()))
def test_each_model_mismatch_refused_before_bootstrap_or_publication(
    tmp_path: Path, benchmark_inputs: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch, model: str,
) -> None:
    """Run the real held-out models, then reject a single drifted archive row."""
    merged, reference = benchmark_inputs
    with reference.open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        assert reader.fieldnames is not None
        fields = reader.fieldnames
        rows = list(reader)
    for row in rows:
        if row["model"] == model:
            row["R2"] = str(float(row["R2"]) + 0.01)
    archived = tmp_path / "mismatching.tsv"
    with archived.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    out = tmp_path / "reports"
    before = _snapshot(tmp_path)
    inputs_before = (merged.read_bytes(), reference.read_bytes())

    def unexpected_bootstrap(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("archive mismatch reached bootstrap")

    monkeypatch.setattr(bu, "bootstrap_r2", unexpected_bootstrap)
    with pytest.raises(SystemExit, match=model):
        bu.main(["--merged", str(merged), "--archived", str(archived), "--output-dir", str(out), "--n-boot", "20"])
    assert _snapshot(tmp_path) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["mismatching.tsv"]
    assert (merged.read_bytes(), reference.read_bytes()) == inputs_before


def test_optional_naive_nonfinite_rank_metric_does_not_block_valid_replay(
    tmp_path: Path, benchmark_inputs: tuple[Path, Path],
) -> None:
    """The three learned-model R2 values own the reproduction contract (#1124)."""
    merged, reference = benchmark_inputs
    archived = tmp_path / "with-naive.tsv"
    archived.write_bytes(reference.read_bytes() + b"Naive\t0.0\t1.0\tnan\t0.0\n")
    before = (merged.read_bytes(), archived.read_bytes())
    out = tmp_path / "reports"
    bu.main(["--merged", str(merged), "--archived", str(archived), "--output-dir", str(out), "--n-boot", "20"])
    assert json.loads((out / "uncertainty_results.json").read_text())["reproduction_of_archived_table"]["reproduced"] is True
    assert (merged.read_bytes(), archived.read_bytes()) == before


@pytest.mark.parametrize("phase", ["fit", "report"])
@pytest.mark.parametrize("mutation", ["replacement", "removal"])
def test_archive_mutation_prevents_publication(
    tmp_path: Path, benchmark_inputs: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch,
    phase: str, mutation: str,
) -> None:
    """The validated reference must stay bound through report publication (#1134)."""
    merged, reference = benchmark_inputs
    archived = tmp_path / "reference.tsv"
    archived.write_bytes(reference.read_bytes())
    original_hash = bu.sha256(archived)
    inputs_before = (merged.read_bytes(), reference.read_bytes())
    out = tmp_path / "reports"

    def mutate() -> None:
        if mutation == "replacement":
            archived.write_text("model\tR2\n" + _REQUIRED_ARCHIVE_ROWS)
        else:
            archived.unlink()

    if phase == "fit":
        original_fit = bu.loocv_with_std

        def fit_then_mutate(*args: Any) -> Any:
            predictions = original_fit(*args)
            mutate()
            return predictions

        monkeypatch.setattr(bu, "loocv_with_std", fit_then_mutate)
    else:
        original_dump = bu.json.dump

        def dump_then_mutate(value: Any, *args: Any, **kwargs: Any) -> Any:
            result = original_dump(value, *args, **kwargs)
            if isinstance(value, dict) and value.get("script") == "scripts/benchmark/benchmark_uncertainty.py":
                mutate()
            return result

        monkeypatch.setattr(bu.json, "dump", dump_then_mutate)
    with pytest.raises(SystemExit, match="archived benchmark"):
        bu.main(["--merged", str(merged), "--archived", str(archived), "--output-dir", str(out), "--n-boot", "20"])
    assert not out.exists()
    assert (merged.read_bytes(), reference.read_bytes()) == inputs_before
    candidates = list(tmp_path.glob(".uncertainty-*"))
    if phase == "fit":
        assert candidates == []
    else:
        assert len(candidates) == 1
        metadata = json.loads((candidates[0] / "RUN_METADATA.json").read_text())
        assert metadata["archived_tsv_sha256"] == original_hash
        assert set(_snapshot(candidates[0])) == {
            "predictions.tsv", "uncertainty_results.json", "uncertainty_results.md", "RUN_METADATA.json",
        }

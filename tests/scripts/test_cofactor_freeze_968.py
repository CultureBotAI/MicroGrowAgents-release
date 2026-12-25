"""#968/#1035: preserve the frozen input contract and retained validation report."""

import csv
import gzip
import hashlib
from pathlib import Path

import pytest
import yaml

from scripts import validate_enhance_cofactors_metals as cofactors


ROOT = Path(__file__).resolve().parents[2]
PIN = "7c363668aa0e7b271ff7277d2a9c889a042d515c9c1f7c870dcf17f5213e5c4e"


@pytest.mark.parametrize("state", ["pinned", "refreshed", "tampered", "pinned_matches_hierarchy"])
def test_only_exact_frozen_bytes_receive_a_strict_expected_failure(pytester: pytest.Pytester, state: str) -> None:
    """Exercise the actual validation test in a separate, minimal pytest session."""
    reference = pytester.path / "data/references/cofactors_metals_v1.txt"
    reference.parent.mkdir(parents=True)
    # Compression preserves the input's exact CRLF bytes across Git checkouts.
    frozen = gzip.decompress((ROOT / "tests/fixtures/cofactors_metals_v1_frozen.tsv.gz").read_bytes())
    assert hashlib.sha256(frozen).hexdigest() == PIN
    reference.write_bytes(frozen)
    hierarchy = yaml.safe_load((ROOT / "src/microgrowagents/data/cofactor_hierarchy.yaml").read_text())
    if state == "refreshed":
        replacement = pytester.path / "refreshed.tsv"
        cofactors.refresh_chebi_ids(reference, replacement)
        reference.write_bytes(replacement.read_bytes())
    elif state == "tampered":
        reference.write_bytes(frozen + b"\r\n")
    elif state == "pinned_matches_hierarchy":
        with reference.open(newline="") as stream:
            pinned_ids = {row["cofactor_id"]: row["chebi_id"] for row in csv.DictReader(stream, delimiter="\t")}
        for category in hierarchy["cofactor_hierarchy"].values():
            for name, entry in category.get("cofactors", {}).items():
                if name in pinned_ids:
                    entry["id"] = pinned_ids[name]
    hierarchy_path = pytester.path / "src/microgrowagents/data/cofactor_hierarchy.yaml"
    hierarchy_path.parent.mkdir(parents=True)
    hierarchy_path.write_text(yaml.safe_dump(hierarchy))
    target = pytester.makepyfile(
        test_validation=(ROOT / "tests/scripts/test_validate_enhance_cofactors.py").read_text()
    )
    expected_input = reference.read_bytes()
    result = pytester.runpytest_subprocess(
        "--confcutdir", str(pytester.path), "-o", "addopts=", "-q",
        str(target) + "::TestCofactorsMetalsValidation::test_chebi_validation_all_match",
    )
    if state == "pinned":
        result.assert_outcomes(xfailed=1)
    elif state == "refreshed":
        result.assert_outcomes(passed=1)
    else:
        result.assert_outcomes(failed=1)
        if state == "pinned_matches_hierarchy":
            assert "[XPASS(strict)]" in result.stdout.str()
    assert reference.read_bytes() == expected_input


def test_default_mode_refuses_retained_report_before_reading_or_writing_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An existing report stops the default command before any derived data is written."""
    monkeypatch.chdir(tmp_path)
    report = tmp_path / "outputs/cofactors_metals_validation_report.md"
    report.parent.mkdir()
    report.write_bytes(b"retained validation evidence\n")
    with pytest.raises(FileExistsError, match="cofactors_metals_validation_report"):
        cofactors.main([])
    assert report.read_bytes() == b"retained validation evidence\n"
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("kind", ["file", "dangling_symlink"])
def test_report_writer_never_replaces_an_existing_destination(tmp_path: Path, kind: str) -> None:
    """The writer also protects direct callers and a dangling output symlink."""
    report = tmp_path / "cofactors_metals_validation_report.md"
    target = tmp_path / "absent.md"
    if kind == "file":
        report.write_bytes(b"retained validation evidence\n")
    else:
        report.symlink_to(target)
    result = cofactors.ValidationResult(
        cofactor_id="iron_ion", chebi_valid=True, chebi_msg="valid", ec_valid=True,
        ec_msg="valid", invalid_ec=[], status="VALID",
    )
    with pytest.raises(FileExistsError):
        cofactors.write_validation_report([result], tmp_path)
    if kind == "file":
        assert report.read_bytes() == b"retained validation evidence\n"
    else:
        assert report.is_symlink()
        assert not target.exists()


def test_report_writer_can_create_a_new_report(tmp_path: Path) -> None:
    """The overwrite protection still permits reporting in a fresh directory."""
    result = cofactors.ValidationResult(
        cofactor_id="iron_ion", chebi_valid=True, chebi_msg="valid", ec_valid=True,
        ec_msg="valid", invalid_ec=[], status="VALID",
    )
    cofactors.write_validation_report([result], tmp_path)
    report = (tmp_path / "cofactors_metals_validation_report.md").read_text()
    assert "**Total Entries:** 1" in report
    assert "### iron_ion" in report
    assert "**Status:** VALID" in report

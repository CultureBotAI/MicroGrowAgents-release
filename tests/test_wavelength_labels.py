"""Tests for the wavelength-label guard (#203).

The defect being gated: `outputs/round2_3way_pareto/joined_t2_means.tsv` carries a column
named `OD600_endpoint` whose values are EXACTLY the Biolog 740 nm means (70/70, atol
1e-9) and not the arsenazo 600 nm channel (0/70). A column name asserting 600 nm over
740 nm data is a contradicted wavelength, and nothing detected it.

Two layers are tested, because one alone would not hold:

* the PRODUCER guard, which runs where data is written and so needs no committed
  artifacts — this is the part that can actually run in CI;
* the value-identity DIAGNOSTIC, which is the only thing that can catch a column whose
  name was never checked against a declaration, and which must report what it could not
  check rather than returning a clean result over an empty tree.
"""

from __future__ import annotations

import pandas as pd
import pytest

from microgrowagents.analysis.wavelength_labels import (
    WavelengthLabelError,
    assert_labels_match_wavelength,
    classify_by_value_identity,
    scan_frame_for_contradictions,
)


class TestProducerGuard:
    """Refuse to WRITE an OD600 name over data declared at another wavelength."""

    def test_od600_name_under_740_declaration_is_refused(self) -> None:
        with pytest.raises(WavelengthLabelError) as exc:
            assert_labels_match_wavelength(
                ["Condition_ID", "OD600_t1", "OD600_t2"], 740.0, context="adapter"
            )
        msg = str(exc.value)
        assert "OD600_t1" in msg and "740" in msg

    def test_od600_name_under_600_declaration_is_allowed(self) -> None:
        """600 nm is the one case where the OD600 name is CORRECT.

        The arsenazo plate's own cell-density channel really is 600 nm, so a guard that
        rejected every OD600 name would forbid the correct case and be turned off.
        """
        assert_labels_match_wavelength(["OD600_t1"], 600.0, context="arsenazo")

    def test_abs740_name_under_740_declaration_is_allowed(self) -> None:
        assert_labels_match_wavelength(["Abs740_t1", "Abs740_t2"], 740.0, context="biolog")

    def test_undeclared_wavelength_does_not_licence_the_name(self) -> None:
        """A missing declaration must not be read as permission.

        `None` means nobody declared it, which is the state the original defect lived in
        for months. Passing silently here would rebuild the hole this guard fills.
        """
        assert_labels_match_wavelength(["OD600_t1"], None, context="undeclared")

    def test_non_measurement_columns_are_ignored(self) -> None:
        assert_labels_match_wavelength(
            ["Condition_ID", "Methanol_mM", "Replicate"], 740.0, context="design"
        )


class TestValueIdentityDiagnostic:
    """Classify a column by WHICH reference its numbers equal, not by its name."""

    @staticmethod
    def _refs() -> dict[str, pd.Series]:
        idx = [f"C{i}" for i in range(40)]
        return {
            "740nm": pd.Series([0.1 + i * 0.001 for i in range(40)], index=idx),
            "600nm": pd.Series([0.9 - i * 0.002 for i in range(40)], index=idx),
        }

    def test_exact_match_is_identified(self) -> None:
        refs = self._refs()
        assert classify_by_value_identity(refs["740nm"].copy(), refs) == "740nm"

    def test_unrelated_values_match_nothing(self) -> None:
        refs = self._refs()
        noise = pd.Series([7.0] * 40, index=refs["740nm"].index)
        assert classify_by_value_identity(noise, refs) is None

    def test_near_but_not_exact_does_not_match(self) -> None:
        """A rescaled copy is a DIFFERENT quantity and must not be reported as identity."""
        refs = self._refs()
        rescaled = refs["740nm"] * 1.0001
        assert classify_by_value_identity(rescaled, refs) is None

    def test_too_few_overlapping_rows_is_not_a_match(self) -> None:
        """Three points can coincide by chance; identity needs enough rows to mean it."""
        refs = self._refs()
        assert classify_by_value_identity(refs["740nm"].head(3), refs, min_rows=30) is None

    def test_od600_named_column_holding_740_is_contradicted(self) -> None:
        refs = self._refs()
        frame = pd.DataFrame({"OD600_endpoint": refs["740nm"].values}, index=refs["740nm"].index)
        found = scan_frame_for_contradictions(frame, refs)
        assert [(f.column, f.matched) for f in found] == [("OD600_endpoint", "740nm")]

    def test_od600_named_column_holding_600_is_not_reported(self) -> None:
        refs = self._refs()
        frame = pd.DataFrame({"OD600_t2": refs["600nm"].values}, index=refs["600nm"].index)
        assert scan_frame_for_contradictions(frame, refs) == []

    def test_correctly_named_740_column_is_not_reported(self) -> None:
        refs = self._refs()
        frame = pd.DataFrame({"Abs740_t2": refs["740nm"].values}, index=refs["740nm"].index)
        assert scan_frame_for_contradictions(frame, refs) == []


class TestPostprocessIntegration:
    """The guard must fire from inside the pipeline, not only when called directly."""

    @staticmethod
    def _load_postprocess():
        import importlib.util
        from pathlib import Path

        repo = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location(
            "pp", repo / "scripts" / "postprocess_measurement_data.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_sidecar_wavelength_is_read(self, tmp_path) -> None:
        """Regression: an earlier draft looked this up by `Modality.column_prefix`.

        That attribute is unset on every modality, so the lookup returned None every
        time and the guard checked nothing while appearing wired in.
        """
        pp = self._load_postprocess()
        (tmp_path / "measurement_modality.yaml").write_text("wavelength_nm: 740.0\n")
        assert pp.declared_wavelength(tmp_path) == 740.0

    def test_missing_sidecar_is_no_declaration(self, tmp_path) -> None:
        pp = self._load_postprocess()
        assert pp.declared_wavelength(tmp_path) is None

    def test_unrenamed_od600_under_740_declaration_raises(self, tmp_path) -> None:
        """The exact round-2 failure: measurement_type=OD600, so no rename ever ran.

        The columns then claim 600 nm over 740 nm data and nothing noticed for months.
        """
        pp = self._load_postprocess()
        out = tmp_path / "out"
        out.mkdir()
        (out / "measurement_modality.yaml").write_text("wavelength_nm: 740.0\n")
        pd.DataFrame({"Condition_ID": ["A"], "OD600_t2": [0.2]}).to_csv(
            out / "stats.tsv", sep="\t", index=False
        )
        src = tmp_path / "src"
        src.mkdir()
        (src / ".measurement_type").write_text("OD600")

        with pytest.raises(WavelengthLabelError):
            pp.postprocess_analysis_outputs(src, [out])

    def test_correct_rename_passes(self, tmp_path) -> None:
        """A directory whose rename DID run must not be flagged."""
        pp = self._load_postprocess()
        out = tmp_path / "out"
        out.mkdir()
        (out / "measurement_modality.yaml").write_text("wavelength_nm: 740.0\n")
        pd.DataFrame({"Condition_ID": ["A"], "OD600_t2": [0.2]}).to_csv(
            out / "stats.tsv", sep="\t", index=False
        )
        src = tmp_path / "src"
        src.mkdir()
        (src / ".measurement_type").write_text("Abs740")

        pp.postprocess_analysis_outputs(src, [out])
        assert "Abs740_t2" in pd.read_csv(out / "stats.tsv", sep="\t").columns


class TestCoverageReporting:
    """The check must state what it could NOT evaluate, not just what passed."""

    def test_columns_asserting_wavelength_lists_only_claimants(self) -> None:
        from microgrowagents.analysis.wavelength_labels import columns_asserting_wavelength

        assert columns_asserting_wavelength(
            ["Condition_ID", "OD600_pred", "Abs590_endpoint", "Methanol_mM"]
        ) == ["OD600_pred", "Abs590_endpoint"]

    def test_empty_when_nothing_claims_a_wavelength(self) -> None:
        from microgrowagents.analysis.wavelength_labels import columns_asserting_wavelength

        assert columns_asserting_wavelength(["Condition_ID", "Nd_uM_t2"]) == []


class TestNestedAndCsvRename:
    """#207: postprocess globbed top-level *.tsv only, so nested CSVs kept the placeholder."""

    @staticmethod
    def _pp():
        return TestPostprocessIntegration._load_postprocess()

    def test_csv_separator_is_respected(self, tmp_path) -> None:
        """A comma-separated file must survive the rename intact.

        `rename_measurement_columns` hardcoded `sep="\\t"`. Reading a CSV that way yields
        ONE column containing the whole line, and writing it back tab-separated would
        corrupt the file — so widening the glob to `*.csv` without this would have
        destroyed four artifacts rather than renaming them.
        """
        pp = self._pp()
        f = tmp_path / "surface_predictions_od600_absolute.csv"
        pd.DataFrame({"Methanol_mM": [1.0, 2.0], "OD600_pred": [0.1, 0.2]}).to_csv(f, index=False)

        pp.rename_measurement_columns(f, "Abs740")

        out = pd.read_csv(f)
        assert list(out.columns) == ["Methanol_mM", "Abs740_pred"]
        assert out["Abs740_pred"].tolist() == [0.1, 0.2]
        assert out["Methanol_mM"].tolist() == [1.0, 2.0]

    def test_tsv_still_works(self, tmp_path) -> None:
        pp = self._pp()
        f = tmp_path / "stats.tsv"
        pd.DataFrame({"Condition_ID": ["A"], "OD600_t2": [0.2]}).to_csv(f, sep="\t", index=False)
        pp.rename_measurement_columns(f, "Abs740")
        assert list(pd.read_csv(f, sep="\t").columns) == ["Condition_ID", "Abs740_t2"]

    def test_nested_files_are_reached(self, tmp_path) -> None:
        """The whole point of #207: subdirectories were never visited."""
        pp = self._pp()
        out = tmp_path / "out"
        (out / "response_surfaces").mkdir(parents=True)
        (out / ".measurement_type").write_text("Abs740")
        (out / "measurement_modality.yaml").write_text("wavelength_nm: 740.0\n")
        pd.DataFrame({"Condition_ID": ["A"], "OD600_t2": [0.2]}).to_csv(
            out / "top.tsv", sep="\t", index=False
        )
        pd.DataFrame({"x": [1.0], "OD600_pred": [0.5]}).to_csv(
            out / "response_surfaces" / "surface.csv", index=False
        )

        pp.postprocess_analysis_outputs(out, [out])

        assert "Abs740_t2" in pd.read_csv(out / "top.tsv", sep="\t").columns
        nested = pd.read_csv(out / "response_surfaces" / "surface.csv")
        assert "Abs740_pred" in nested.columns, "nested CSV was not renamed — #207 regression"
        assert nested["Abs740_pred"].tolist() == [0.5], "values must be untouched"

    def test_csv_data_rows_are_byte_identical(self, tmp_path) -> None:
        """A rename must not rewrite the numbers, only the header.

        Round-tripping through pandas can restyle floats (trailing zeros, exponent
        form), which would turn a cosmetic rename into a silent data rewrite. Byte
        identity of every data row is asserted rather than assumed.
        """
        pp = self._pp()
        f = tmp_path / "surface.csv"
        f.write_text("x,OD600_pred\n1.0,1e-09\n2.500,0.2000\n")
        before = f.read_text().splitlines()[1:]

        pp.rename_measurement_columns(f, "Abs740")

        after = f.read_text().splitlines()
        assert after[0] == "x,Abs740_pred"
        assert after[1:] == before, "data rows changed during a rename"

    def test_crlf_data_rows_are_preserved(self, tmp_path) -> None:
        """CRLF must survive. `read_text()` translates newlines universally, so an
        earlier draft rewrote every data row's line ending while printing "rows
        byte-identical" — falsifying the guarantee in the same breath as asserting it.
        """
        pp = self._pp()
        f = tmp_path / "crlf.csv"
        f.write_bytes(b"x,OD600_pred\r\n1,2\r\n3,4\r\n")

        pp.rename_measurement_columns(f, "Abs740")

        assert f.read_bytes() == b"x,Abs740_pred\r\n1,2\r\n3,4\r\n"

    def test_file_without_trailing_newline_is_preserved(self, tmp_path) -> None:
        pp = self._pp()
        f = tmp_path / "no_nl.csv"
        f.write_bytes(b"x,OD600_pred\n1,2")
        pp.rename_measurement_columns(f, "Abs740")
        assert f.read_bytes() == b"x,Abs740_pred\n1,2"

    def test_single_line_file_with_no_newline_at_all(self, tmp_path) -> None:
        pp = self._pp()
        f = tmp_path / "one.csv"
        f.write_bytes(b"x,OD600_pred")
        pp.rename_measurement_columns(f, "Abs740")
        assert f.read_bytes() == b"x,Abs740_pred"


class TestDeclaredWavelengthLookup:
    """#209 option 2: files without a Condition_ID cannot be value-joined, but
    when an ancestor directory carries a measurement_modality.yaml sidecar,
    the column NAME can still be checked against the DECLARED wavelength —
    the producer guard applied to nested files, no join needed."""

    def _tree(self, tmp_path, nm=740.0):
        (tmp_path / "measurement_modality.yaml").write_text(
            f"modality_id: mod:test\nwavelength_nm: {nm}\n")
        nested = tmp_path / "response_surfaces"
        nested.mkdir()
        return nested

    def test_nearest_ancestor_sidecar_wins(self, tmp_path):
        from microgrowagents.analysis.wavelength_labels import declared_wavelength_for

        nested = self._tree(tmp_path, nm=740.0)
        (nested / "measurement_modality.yaml").write_text(
            "modality_id: mod:closer\nwavelength_nm: 590.0\n")
        f = nested / "grid.csv"
        f.write_text("a\n1\n")
        assert declared_wavelength_for(f, stop=tmp_path) == 590.0

    def test_walks_up_to_the_declaring_directory(self, tmp_path):
        from microgrowagents.analysis.wavelength_labels import declared_wavelength_for

        nested = self._tree(tmp_path, nm=740.0)
        f = nested / "grid.csv"
        f.write_text("a\n1\n")
        assert declared_wavelength_for(f, stop=tmp_path) == 740.0

    def test_no_sidecar_returns_none(self, tmp_path):
        from microgrowagents.analysis.wavelength_labels import declared_wavelength_for

        d = tmp_path / "plain"
        d.mkdir()
        f = d / "grid.csv"
        f.write_text("a\n1\n")
        assert declared_wavelength_for(f, stop=tmp_path) is None

    def test_declaration_contradiction_raises_via_existing_guard(self, tmp_path):
        from microgrowagents.analysis.wavelength_labels import (
            WavelengthLabelError,
            assert_labels_match_wavelength,
            declared_wavelength_for,
        )

        nested = self._tree(tmp_path, nm=740.0)
        f = nested / "grid.csv"
        f.write_text("OD600_pred\n1\n")
        nm = declared_wavelength_for(f, stop=tmp_path)
        with pytest.raises(WavelengthLabelError):
            assert_labels_match_wavelength(["OD600_pred"], nm, context=str(f))

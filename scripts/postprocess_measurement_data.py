#!/usr/bin/env python3
"""
Postprocess measurement data to restore original column names.

After running analysis with standardized "OD600_t*" column names, this script
renames the output columns back to the original measurement type (Nd_uM, Abs660, etc.).

Usage:
    python scripts/postprocess_measurement_data.py <data_dir> <output_dirs...>

Example:
    python scripts/postprocess_measurement_data.py \\
        data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran \\
        outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute \\
        outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_relative
"""

import argparse
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from microgrowagents.analysis.wavelength_labels import (  # noqa: E402
    WavelengthLabelError,
    assert_labels_match_wavelength,
)
def declared_wavelength(output_dir: Path):
    """The wavelength an output directory declares in its `measurement_modality.yaml`.

    Read from the SIDECAR rather than derived from the column prefix, and that is the
    whole point: whether `Abs740` and 740 nm agree is the thing being checked, so
    inferring the wavelength from the prefix would make the check circular and it would
    pass by construction.

    An earlier draft looked the wavelength up by `Modality.column_prefix`. Every modality
    in the registry has that attribute unset, so the lookup returned None every time and
    the guard silently checked nothing — a gate that cannot fail, which is precisely the
    defect class this guard was written for.

    Returns None when the directory carries no sidecar; the guard treats that as "no
    declaration", not as permission.
    """
    from microgrowagents.utils.frozen_distribution import read_modality_sidecar

    sidecar_text = read_modality_sidecar(output_dir)
    if sidecar_text is None:
        return None
    for line in sidecar_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("wavelength_nm:"):
            value = stripped.split(":", 1)[1].strip()
            if value in ("null", "none", ""):
                return None
            try:
                return float(value)
            except ValueError:
                return None
    return None


def get_measurement_type(data_dir: Path) -> str:
    """
    Get the original measurement type from metadata file.

    Args:
        data_dir: Data directory containing .measurement_type file

    Returns:
        Measurement prefix (e.g., "Nd_uM", "Abs660")
    """
    metadata_file = data_dir / ".measurement_type"
    if not metadata_file.exists():
        raise FileNotFoundError(
            f"Measurement type metadata file not found: {metadata_file}\\n"
            "This file is created by preprocess_measurement_data.py"
        )

    with open(metadata_file) as f:
        measurement_type = f.read().strip()

    return measurement_type


def _rename_csv_header_only(file_path: Path, measurement_prefix: str) -> None:
    """Rewrite ONLY the header line of a comma-separated file.

    Two reasons this is not the pandas path used for TSVs.

    SEPARATOR. `rename_measurement_columns` reads with a hardcoded ``sep="\\t"``. On a CSV
    that yields a single column holding the whole line; the substring replace then happens
    to land on the header text and ``to_csv(sep="\\t")`` happens not to quote commas, so
    the file round-trips correctly BY ACCIDENT. It breaks the moment a field contains a
    tab or a quote, and a rename that works by coincidence is not a rename you can point
    a reviewer at.

    PURITY. Round-tripping numbers through pandas can change their text — trailing zeros,
    exponent form — so a "pure rename" could silently rewrite values it never meant to
    touch. Editing the header line and copying every data row verbatim makes byte
    identity of the data a property of the code rather than something to be re-checked
    after each run.
    """
    # BINARY, deliberately. `read_text()` applies universal-newline translation, so a
    # CRLF file came back with every data row silently converted to LF -- the rename
    # rewrote bytes it had just promised not to touch, and the promise was printed to the
    # console and written into the loss ledger. Reading and writing bytes, and splitting
    # on the FIRST terminator only, makes the untouched region genuinely untouched
    # whatever line endings the producer used.
    raw = file_path.read_bytes()
    if not raw:
        print(f"  ⚠️  Skipping {file_path.name} (empty file)")
        return

    idx = raw.find(b"\n")
    header, rest = (raw, b"") if idx == -1 else (raw[: idx + 1], raw[idx + 1 :])
    if b"OD600" not in header:
        return

    n = header.count(b"OD600")
    file_path.write_bytes(header.replace(b"OD600", measurement_prefix.encode()) + rest)
    print(f"  ✓ Renamed {n} column(s) in {file_path.name} (header only; rows byte-identical)")


def rename_measurement_columns(file_path: Path, measurement_prefix: str):
    """
    Rename OD600_* columns back to original measurement type.

    Args:
        file_path: Path to TSV file
        measurement_prefix: Original measurement prefix (e.g., "Nd_uM")
    """
    if file_path.suffix == ".csv":
        _rename_csv_header_only(file_path, measurement_prefix)
        return

    try:
        df = pd.read_csv(file_path, sep="\t")
    except pd.errors.EmptyDataError:
        print(f"  ⚠️  Skipping {file_path.name} (empty file)")
        return
    except Exception as e:
        print(f"  ⚠️  Error reading {file_path.name}: {e}")
        return

    # Build rename mapping
    rename_map = {}
    for col in df.columns:
        if "OD600" in col:
            # Replace ALL occurrences of OD600 with original measurement type
            # This handles: OD600_t1, max_OD600, OD600_t1_absolute_mean, etc.
            new_col = col.replace("OD600", measurement_prefix)
            rename_map[col] = new_col

    # Row LABELS too, not only column headers. `control_statistics.tsv` keys its rows by
    # measurement (`OD600_t1`, `OD600_t2`, …) in an unnamed first column, so renaming
    # columns alone left 740 nm values labelled OD600 in that file — the exact defect this
    # rename exists to remove, surviving in the one output shaped differently from the
    # others. Found by review of PR #95.
    #
    # Confined to the FIRST column and to values that are strings beginning with the
    # placeholder, so this cannot rewrite measurement data that happens to contain the
    # token.
    relabelled = 0
    if len(df.columns):
        first = df.columns[0]
        if df[first].dtype == object:
            mask = df[first].astype(str).str.startswith("OD600")
            relabelled = int(mask.sum())
            if relabelled:
                df.loc[mask, first] = (
                    df.loc[mask, first].astype(str).str.replace(
                        "OD600", measurement_prefix, regex=False
                    )
                )

    if not rename_map and not relabelled:
        return  # Nothing carrying the placeholder

    # Rename
    df.rename(columns=rename_map, inplace=True)

    # Preserve an unnamed first column as unnamed. `control_statistics.tsv` ships with an
    # empty first header, and pandas reads that as "Unnamed: 0"; writing it back verbatim
    # would silently rename the column. Harmless-looking, but this file was never rewritten
    # before row-relabelling was added, so it would be a schema change introduced as a side
    # effect of a rename that was supposed to be cosmetic.
    df.rename(
        columns={c: "" for c in df.columns if str(c).startswith("Unnamed:")}, inplace=True
    )

    # Save
    df.to_csv(file_path, sep="\t", index=False)

    note = f"{len(rename_map)} columns"
    if relabelled:
        note += f" and {relabelled} row labels"
    print(f"  ✓ Renamed {note} in {file_path.name}")


def postprocess_analysis_outputs(data_dir: Path, output_dirs: list[Path]):
    """
    Postprocess analysis outputs to restore original measurement column names.

    Args:
        data_dir: Source data directory (contains .measurement_type metadata)
        output_dirs: List of output directories to postprocess
    """
    print("="*80)
    print("Postprocessing Measurement Data")
    print("="*80)
    print()

    # Get original measurement type
    measurement_prefix = get_measurement_type(data_dir)
    print(f"✓ Detected original measurement type: {measurement_prefix}")
    print()

    # Process each output directory
    for output_dir in output_dirs:
        if not output_dir.exists():
            print(f"⚠️  Skipping {output_dir.name} (not found)")
            continue

        print(f"Processing: {output_dir.name}")

        # NESTED and BOTH extensions (#207). This was `glob("*.tsv")` — top level only,
        # tabs only — so `optimization/` and `response_surfaces/` were never visited and
        # four files kept the OD600 placeholder inside a directory whose own sidecar
        # declares 740 nm. The directory contradicted itself and nothing looked.
        #
        # Safe for round 1, which must KEEP the generic name because no instrument
        # export records its 600 nm (attested by the operator since 2026-12-14, #2234;
        # inferred before): round 1 has no `.measurement_type` marker at all, so
        # get_measurement_type raises there and this function never runs on it.
        tsv_files = sorted(
            [p for p in output_dir.rglob("*.tsv") if p.is_file()]
            + [p for p in output_dir.rglob("*.csv") if p.is_file()]
        )

        for tsv_file in tsv_files:
            rename_measurement_columns(tsv_file, measurement_prefix)

        # Verify what the rename actually produced (#203). Renaming and then checking the
        # renamed files against themselves is what made the round-2 "pure rename" claim
        # pass while three downstream artifacts still held 740 nm under an OD600 name: a
        # rename is self-consistent by construction. Checking against the DECLARED
        # wavelength instead asks a question the edit cannot answer for itself.
        #
        # Scope is honest: this covers the files this function renamed, which is
        # top-level *.tsv only. Nested optimization/ and response_surfaces/ CSVs are NOT
        # renamed here and so are NOT verified here — see `just check-wavelength-labels`,
        # which scans the whole tree by value identity.
        nm = declared_wavelength(output_dir)
        for tsv_file in tsv_files:
            try:
                header = pd.read_csv(tsv_file, sep="\t", nrows=0).columns
            except Exception:
                continue
            try:
                assert_labels_match_wavelength(header, nm, context=str(tsv_file.name))
            except WavelengthLabelError as exc:
                print(f"  ❌ {exc}")
                raise

        if nm is not None:
            print(f"  ✓ Column names agree with the declared {nm:g} nm")

        print()

    print("="*80)
    print("✅ Postprocessing Complete!")
    print("="*80)
    print()
    print(f"Renamed OD600_* columns → {measurement_prefix}_* columns")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Postprocess measurement data to restore original column names",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Postprocess REE analysis outputs
  python scripts/postprocess_measurement_data.py \\
      data/experimental/plate_designs_v10_maxprooptblock_long__results_asezuran \\
      outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute \\
      outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_relative

  # Postprocess with glob pattern
  python scripts/postprocess_measurement_data.py \\
      data/experimental/ree_assay_data \\
      outputs/*ree_assay*
        """
    )

    parser.add_argument(
        "data_dir",
        type=str,
        help="Source data directory (contains .measurement_type metadata)"
    )

    parser.add_argument(
        "output_dirs",
        nargs="+",
        type=str,
        help="Output directories to postprocess"
    )

    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    if not data_dir.exists():
        print(f"❌ Error: Data directory not found: {data_dir}")
        sys.exit(1)

    output_dirs = [Path(d) for d in args.output_dirs]

    postprocess_analysis_outputs(data_dir, output_dirs)

    return 0


if __name__ == "__main__":
    sys.exit(main())

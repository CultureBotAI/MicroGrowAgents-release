"""Freeze the explicitly scoped same-evidence corpus without altering local inputs."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from microgrowagents.analysis.agentic_evidence import digest, freeze_files, verify_bundle
from export_mediadive_evidence import build

DEFAULT_OUTPUT = ROOT / "provenance/prereg/evidence_v1"
GENOME = "data/processed/bakta_annotations/SAMN02604258/SAMN02604258.gff3"
FACTS = "notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md"
PROPERTIES = "data/raw/mp_medium_ingredient_properties.csv"
ROLES = "data/processed/mp_medium_ingredient_properties_with_roles.csv"
LITERATURE = "data/sheets_cmm/BER_CMM_Data_for_AI_publications_extended.tsv"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--embedding-export",
        type=Path,
        help="frozen embedding_neighbors.tsv and source.json directory",
    )
    args = parser.parse_args()
    if args.check:
        problems = verify_bundle(args.output)
        for problem in problems:
            print(problem)
        print(f"Evidence inventory: {'FAILED' if problems else 'OK'}")
        return int(bool(problems))
    if args.output.exists():
        raise FileExistsError(f"refusing to replace frozen evidence: {args.output}")
    with tempfile.TemporaryDirectory(prefix="mga-evidence-") as work:
        stage = Path(work)
        record = build(stage / "mediadive")
        files = {
            f"mediadive/{path.name}": path
            for path in (stage / "mediadive").glob("*methylotroph*.csv")
        }
        sources = []
        for source in [GENOME, FACTS, PROPERTIES, ROLES, LITERATURE]:
            sources.append({"path": source, "sha256": digest(ROOT / source)})
        products: Counter[str] = Counter()
        for line in (ROOT / GENOME).read_text().splitlines():
            if line.startswith("##FASTA"):
                break
            columns = line.split("\t")
            if len(columns) == 9 and columns[2] == "CDS":
                attributes = dict(
                    field.split("=", 1) for field in columns[8].split(";") if "=" in field
                )
                products[unquote(attributes.get("product", ""))] += 1
        product_file = stage / "genome_products.tsv"
        with product_file.open("w", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(["product", "CDS_count"])
            writer.writerows(sorted(products.items()))
        files["genome_products.tsv"] = product_file
        # This exact sentence contains a v10 response observation. Keep its
        # source hash and line number in the evaluator's manifest, outside E.
        lines = (ROOT / FACTS).read_text().splitlines(keepends=True)
        removed = [
            i + 1
            for i, line in enumerate(lines)
            if "absence of a dose-response" in line
            or "endogenous PQQ synthesis may saturate" in line
        ]
        if len(removed) != 2:
            raise ValueError("FACTS outcome exclusion no longer matches exactly two source lines")
        facts_file = stage / "facts.md"
        facts_file.write_text("".join(line for i, line in enumerate(lines, 1) if i not in removed))
        files["facts.md"] = facts_file
        files["ingredient_properties.csv"] = ROOT / PROPERTIES
        files["mp_base_with_roles.csv"] = ROOT / ROLES
        files["literature.tsv"] = ROOT / LITERATURE
        embedding_record = None
        if args.embedding_export:
            table = args.embedding_export / "embedding_neighbors.tsv"
            embedding_record = json.loads((args.embedding_export / "source.json").read_text())
            if digest(table) != embedding_record["table_sha256"]:
                raise ValueError("embedding export checksum mismatch")
            files["embedding_neighbors.tsv"] = table
        for sheet in sorted((ROOT / "data/sheets_cmm").glob("*.tsv")):
            if sheet.name.endswith("publications_extended.tsv"):
                continue
            files[f"sheets/{sheet.name}"] = sheet
            sources.append({"path": str(sheet.relative_to(ROOT)), "sha256": digest(sheet)})
        freeze_files(
            files,
            args.output,
            metadata={
                "evidence_id": "E-v1",
                "genome_accession": "SAMN02604258",
                "genome_CDS_count": sum(products.values()),
                "genome_distinct_products": len(products),
                "projection": "All CDS product strings and their multiplicities; sequences and coordinates omitted.",
            },
        )
        # Provenance and exclusions are evaluator-side; models receive only the
        # bundle members and their integrity manifest, never this answer-bearing record.
        source_record = args.output.parent / "evidence_sources_v1.json"
        if source_record.exists():
            raise FileExistsError(f"refusing to replace source record: {source_record}")
        source_record.write_text(
            json.dumps(
                {
                    "sources": sources,
                    "mediadive_export": record,
                    "embedding_export": embedding_record,
                    "facts_excluded_line_numbers": removed,
                    "scope": "Methylotroph subset, curated note, all AM1 CDS products, 17 CMM sheets, ingredient-property and role tables. No full-text literature or whole-graph access.",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
    print(f"Frozen {len(files)} evidence files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Run D1 against an intact frozen evidence bundle and its fixed rules."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from microgrowagents.analysis.agentic_evidence import verify_bundle
from microgrowagents.analysis.det_md_plus import choose_factors


def main() -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=ROOT / "provenance/prereg/evidence_v1")
    parser.add_argument("--rules", type=Path, default=ROOT / "provenance/prereg/d1_rules_v1.yaml")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    problems = verify_bundle(args.bundle)
    if problems:
        raise ValueError("invalid evidence bundle: " + "; ".join(problems))
    rules = yaml.safe_load(args.rules.read_text())
    with (args.bundle / "mediadive/mediadive_methylotroph_ingredients.csv").open() as stream:
        ingredients = list(csv.DictReader(stream))
    with (args.bundle / "mediadive/mediadive_methylotroph_media.csv").open() as stream:
        n_media = len(list(csv.DictReader(stream)))
    with (args.bundle / "ingredient_properties.csv").open() as stream:
        properties = list(csv.DictReader(stream))
    with (args.bundle / "genome_products.tsv").open() as stream:
        products = [row["product"] for row in csv.DictReader(stream, delimiter="\t")]
    proposal, ranking = choose_factors(ingredients, properties, products, rules, n_media=n_media)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, value in [("proposal.json", proposal), ("ranking.json", ranking)]:
        (args.output / name).write_text(
            json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
        )
    print(f"D1 wrote {len(proposal['factors'])} factors to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

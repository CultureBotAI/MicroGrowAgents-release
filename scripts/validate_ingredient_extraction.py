#!/usr/bin/env python3
"""
Validate ingredient extraction from literature.

Creates a gold standard dataset and measures extraction accuracy.
"""

from pathlib import Path
from typing import Dict
import yaml


class IngredientExtractionValidator:
    """Validator for literature-based ingredient extraction."""

    def __init__(self, gold_standard_path: Path = None):
        """
        Initialize validator.

        Args:
            gold_standard_path: Path to gold standard YAML file
        """
        if gold_standard_path is None:
            gold_standard_path = Path(__file__).parent.parent / "data/validation/ingredient_extraction_gold_standard.yaml"

        self.gold_standard_path = gold_standard_path
        self.gold_standard = self._load_gold_standard()

    def _load_gold_standard(self) -> Dict:
        """Load gold standard dataset."""
        if not self.gold_standard_path.exists():
            return {"papers": []}

        with open(self.gold_standard_path) as f:
            return yaml.safe_load(f)

    def create_gold_standard_template(self):
        """Create template for manual annotation."""
        template = {
            "metadata": {
                "description": "Gold standard dataset for ingredient extraction validation",
                "organism": "Methylorubrum extorquens AM1",
                "annotator": "Manual curation",
                "date_created": "2026-02-09",
                "version": "1.0"
            },
            "papers": [
                {
                    "doi": "10.1128/AEM.01656-09",
                    "title": "Lanthanide-dependent methanol dehydrogenase...",
                    "organism_mentions": [
                        "Methylorubrum extorquens",
                        "M. extorquens AM1"
                    ],
                    "ingredients": [
                        {
                            "name": "methanol",
                            "chebi_id": "CHEBI:17790",
                            "concentration": "15 mM",
                            "context": "primary carbon source",
                            "mentioned_in": "methods section paragraph 2"
                        },
                        {
                            "name": "PQQ",
                            "chebi_id": "CHEBI:18315",
                            "concentration": "1 µM",
                            "context": "cofactor requirement",
                            "mentioned_in": "results section"
                        }
                    ],
                    "media_name": "MP medium",
                    "notes": "Standard cultivation protocol"
                },
                {
                    "doi": "10.1111/1462-2920.12850",
                    "title": "Osmotic stress adaptation in methylotrophs...",
                    "organism_mentions": [
                        "Methylorubrum extorquens"
                    ],
                    "ingredients": [
                        {
                            "name": "glycine betaine",
                            "chebi_id": "CHEBI:17750",
                            "concentration": "1-10 mM",
                            "context": "osmoprotectant",
                            "mentioned_in": "figure 3 legend"
                        },
                        {
                            "name": "ectoine",
                            "chebi_id": "CHEBI:42027",
                            "concentration": "5 mM",
                            "context": "compatible solute",
                            "mentioned_in": "supplementary materials"
                        }
                    ],
                    "media_name": "modified MP medium",
                    "notes": "Stress condition experiments"
                }
            ]
        }

        # Save template
        self.gold_standard_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.gold_standard_path, 'w') as f:
            yaml.dump(template, f, default_flow_style=False, sort_keys=False)

        print(f"✓ Created gold standard template: {self.gold_standard_path}")
        print("\nNext steps:")
        print("1. Manually curate DOIs and ingredients")
        print("2. Run extraction on these papers")
        print("3. Compare extracted vs gold standard")
        return template

    def validate_extraction(self, extracted_results: Dict) -> Dict:
        """
        Validate extracted ingredients against gold standard.

        Args:
            extracted_results: Dictionary with DOI -> list of ingredients

        Returns:
            Validation metrics (precision, recall, F1)
        """
        if not self.gold_standard or "papers" not in self.gold_standard:
            raise ValueError("Gold standard not loaded. Run create_gold_standard_template() first.")

        # Build gold standard sets per paper
        gold_by_doi = {}
        for paper in self.gold_standard["papers"]:
            doi = paper["doi"]
            gold_ingredients = {ing["chebi_id"] for ing in paper.get("ingredients", [])}
            gold_by_doi[doi] = gold_ingredients

        # Calculate metrics
        true_positives = 0
        false_positives = 0
        false_negatives = 0

        results_by_paper = []

        for doi, gold_ingredients in gold_by_doi.items():
            extracted_ingredients = set(extracted_results.get(doi, []))

            tp = len(gold_ingredients & extracted_ingredients)
            fp = len(extracted_ingredients - gold_ingredients)
            fn = len(gold_ingredients - extracted_ingredients)

            true_positives += tp
            false_positives += fp
            false_negatives += fn

            paper_precision = tp / (tp + fp) if (tp + fp) > 0 else 0
            paper_recall = tp / (tp + fn) if (tp + fn) > 0 else 0
            paper_f1 = 2 * paper_precision * paper_recall / (paper_precision + paper_recall) if (paper_precision + paper_recall) > 0 else 0

            results_by_paper.append({
                "doi": doi,
                "true_positives": tp,
                "false_positives": fp,
                "false_negatives": fn,
                "precision": paper_precision,
                "recall": paper_recall,
                "f1": paper_f1,
                "gold_ingredients": list(gold_ingredients),
                "extracted_ingredients": list(extracted_ingredients),
                "missed": list(gold_ingredients - extracted_ingredients),
                "extra": list(extracted_ingredients - gold_ingredients)
            })

        # Overall metrics
        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

        return {
            "overall": {
                "precision": precision,
                "recall": recall,
                "f1_score": f1,
                "true_positives": true_positives,
                "false_positives": false_positives,
                "false_negatives": false_negatives,
                "papers_evaluated": len(gold_by_doi)
            },
            "by_paper": results_by_paper
        }

    def generate_report(self, validation_results: Dict, output_path: Path = None):
        """Generate validation report."""
        if output_path is None:
            output_path = Path(__file__).parent.parent / "data/validation/ingredient_extraction_validation_report.yaml"

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            yaml.dump(validation_results, f, default_flow_style=False, sort_keys=False)

        # Print summary
        overall = validation_results["overall"]
        print("\n" + "="*80)
        print("INGREDIENT EXTRACTION VALIDATION RESULTS")
        print("="*80)
        print(f"\nPapers Evaluated: {overall['papers_evaluated']}")
        print("\nOverall Metrics:")
        print(f"  Precision: {overall['precision']:.1%} ({overall['true_positives']}/{overall['true_positives'] + overall['false_positives']} correct)")
        print(f"  Recall:    {overall['recall']:.1%} ({overall['true_positives']}/{overall['true_positives'] + overall['false_negatives']} found)")
        print(f"  F1-Score:  {overall['f1_score']:.1%}")

        print("\nPer-Paper Results:")
        for paper in validation_results["by_paper"]:
            print(f"\n  DOI: {paper['doi']}")
            print(f"    Precision: {paper['precision']:.1%}, Recall: {paper['recall']:.1%}, F1: {paper['f1']:.1%}")
            if paper['missed']:
                print(f"    Missed: {', '.join(paper['missed'])}")
            if paper['extra']:
                print(f"    Extra:  {', '.join(paper['extra'])}")

        print(f"\n✓ Full report saved to: {output_path}")
        print("="*80 + "\n")

        return output_path


def main():
    """Main execution."""
    validator = IngredientExtractionValidator()

    # Create gold standard template for manual curation
    print("Creating gold standard template for manual annotation...")
    validator.create_gold_standard_template()

    print("\n" + "="*80)
    print("VALIDATION FRAMEWORK READY")
    print("="*80)
    print("\nTo complete validation:")
    print("1. Manually curate gold standard in:")
    print(f"   {validator.gold_standard_path}")
    print("\n2. Extract ingredients from those papers using LiteratureAgent")
    print("\n3. Run validation:")
    print("   validator.validate_extraction(extracted_results)")
    print("\n4. Generate report:")
    print("   validator.generate_report(validation_results)")


if __name__ == "__main__":
    main()

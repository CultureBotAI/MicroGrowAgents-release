#!/usr/bin/env python3
"""
CLI wrapper for validate-linkml skill.

Usage:
    python scripts/validate_linkml_cli.py --target FILE_OR_DIR [OPTIONS]
    uv run python scripts/validate_linkml_cli.py --target FILE_OR_DIR [OPTIONS]

Examples:
    python scripts/validate_linkml_cli.py --target recommendations_v13.yaml
    python scripts/validate_linkml_cli.py --target data/designs/MP_plus/MP_plus_v13/
    python scripts/validate_linkml_cli.py --target 'data/designs/*/recommendations_*.yaml'
"""

import argparse
import json
import sys

from microgrowagents.skills.meta.validate_linkml import ValidateLinkMLSkill


def main():
    """Run validate-linkml skill from command line."""
    parser = argparse.ArgumentParser(
        description="Validate YAML/JSON files against LinkML schemas",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --target recommendations_v13.yaml
  %(prog)s --target data/designs/MP_plus/MP_plus_v13/
  %(prog)s --target 'data/designs/*/recommendations_*.yaml'
  %(prog)s --target decision_log.json --target_class ProvenanceMetadata
        """,
    )

    parser.add_argument(
        "--target",
        required=True,
        help="File path, directory, or glob pattern to validate",
    )

    parser.add_argument(
        "--schema_path",
        default="src/microgrowagents/schema/mp_plus_schema.yaml",
        help="Path to LinkML schema YAML file (default: %(default)s)",
    )

    parser.add_argument(
        "--target_class",
        default="MPPlusRecommendationSet",
        choices=["MPPlusRecommendationSet", "ProvenanceMetadata", "Decision"],
        help="LinkML class to validate against (default: %(default)s)",
    )

    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on warnings (not just errors)",
    )

    parser.add_argument(
        "--no-context",
        action="store_true",
        help="Disable additional context in error reports",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON",
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed error information",
    )

    args = parser.parse_args()

    # Create skill and execute
    skill = ValidateLinkMLSkill()
    result = skill.execute(
        target=args.target,
        schema_path=args.schema_path,
        target_class=args.target_class,
        strict=args.strict,
        include_context=not args.no_context,
    )

    # Output results
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        # Human-readable output
        print_results(result, verbose=args.verbose)

    # Exit with appropriate code
    sys.exit(0 if result["success"] else 1)


def print_results(result: dict, verbose: bool = False):
    """Print human-readable validation results."""
    if result["success"]:
        print("✅ Validation successful!")
        print(f"   Files validated: {result['data']['files_validated']}")
        print(f"   Total errors: {result['data']['total_errors']}")
        return

    # Validation failed
    print("❌ Validation failed!")
    print(f"   Files validated: {result['data']['files_validated']}")
    print(f"   Total errors: {result['data']['total_errors']}")
    print()

    # Show errors for each file
    for file_result in result["data"]["validation_results"]:
        if not file_result["valid"]:
            print(f"File: {file_result['file']}")
            print(f"  Errors: {file_result['error_count']}")

            if verbose:
                print()
                for i, error in enumerate(file_result["errors"], 1):
                    print(f"  Error {i}:")
                    if "field" in error and error["field"]:
                        print(f"    Field: {error['field']}")
                    print(f"    Constraint: {error['constraint']}")
                    print(f"    Message: {error['message']}")
                    print(f"    Fix: {error['fix_suggestion']}")
                    print()
            else:
                # Show first 3 errors
                for error in file_result["errors"][:3]:
                    field = error.get("field", "N/A")
                    constraint = error["constraint"]
                    print(f"    - {field}: {constraint}")

                if len(file_result["errors"]) > 3:
                    print(f"    ... and {len(file_result['errors']) - 3} more errors")
                print("    (Use --verbose to see all errors)")

            print()


if __name__ == "__main__":
    main()

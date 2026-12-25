"""Inspect retained ledger/notice schemas for the #1462 matrix; 2026-10-19.

Inputs: tracked audit JSON records. Output: JSON schema/coverage navigation on stdout.
This does not infer incorporation, licence applicability, or release approval.
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
from typing import Any


def describe(value: Any) -> Any:
    """Return keys and small scalar examples without copying large evidence records."""
    if isinstance(value, dict):
        return {
            key: (
                {"count": len(item), "example": describe(item[0]) if item else None}
                if isinstance(item, list)
                else {"keys": list(item)}
                if isinstance(item, dict)
                else item
            )
            for key, item in value.items()
        }
    return value


def component_containers(value: Any, pointer: str = "") -> list[dict[str, Any]]:
    """Locate explicit component containers for a reviewed schema adapter."""
    result = []
    if isinstance(value, dict):
        for key, child in value.items():
            location = f"{pointer}/{key}"
            if "component" in key.lower():
                result.append({"pointer": location, "value": describe(child)})
            result.extend(component_containers(child, location))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            result.extend(component_containers(child, f"{pointer}/{index}"))
    return result


def main() -> None:
    """Describe the selected retained audit records."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-root", type=Path, required=True)
    parser.add_argument("--paths", nargs="*")
    parser.add_argument("--components-only", action="store_true")
    parser.add_argument("--pointer", default="")
    args = parser.parse_args()
    paths = (
        [args.audit_root / path for path in args.paths]
        if args.paths
        else sorted((args.audit_root / "incorporation").glob("*.json"))
    )
    result = {}
    for path in paths:
        value = json.loads(
            gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
        )
        for part in args.pointer.split("/")[1:]:
            value = value[int(part)] if isinstance(value, list) else value[part]
        result[str(path.relative_to(args.audit_root))] = (
            component_containers(value)
            if args.components_only
            else describe(value)
        )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

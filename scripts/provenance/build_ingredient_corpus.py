"""Build a prospective corpus from reviewed records without fetching or scoring."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from microgrowagents.corpus import build_bundle


def main() -> None:
    """Build a supplied version directory, or verify its deterministic artifacts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build_bundle(args.directory, check=args.check), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Smoke-test a clean installed dependency capability without pytest."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile


# Sandboxed and CI users may not have a writable default matplotlib cache.
_matplotlib_cache = Path(tempfile.gettempdir()) / "microgrowagents-mpl-cache"
_matplotlib_cache.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_matplotlib_cache))


IMPORTS = {
    "base": ["microgrowagents", "microgrowagents.cli"],
    "analysis": [
        "matplotlib",
        "numba",
        "pymoo",
        "SALib",
        "scipy",
        "seaborn",
        "sklearn",
        "skopt",
        "statsmodels",
        "microgrowagents.agents.ensemble_optimization_agent",
        "microgrowagents.visualization.sensitivity_plots",
    ],
    "kg": ["grape", "microgrowagents.kg.graph_builder"],
    "metabolic": ["cobra", "gemsembler", "libsbml", "microgrowagents.agents.gemsembler_agent"],
    "documents": ["bs4", "lxml", "markitdown", "pypdf", "pptx"],
    "gdoc": ["google.auth", "googleapiclient.discovery", "google_auth_oauthlib"],
    "download": ["kghub_downloader", "microgrowagents.download"],
    # Importing rpy2.robjects requires the external R runtime; checked by spec below.
    "grodon": [],
}

BASE_EXCLUSIONS = [
    "cobra",
    "googleapiclient",
    "grape",
    "kghub_downloader",
    "matplotlib",
    "pypdf",
    "rpy2",
    "sklearn",
]


def smoke(capability: str) -> None:
    """Import one capability, or all Python-importable capabilities for full."""
    capabilities = list(IMPORTS) if capability == "full" else [capability]
    for selected in capabilities:
        for module in IMPORTS[selected]:
            importlib.import_module(module)

    if capability in {"grodon", "full"}:
        # Importing rpy2.robjects requires a local R installation. The Python
        # extra is still verifiable on R-free runners via its installed spec;
        # the wrapper reports the separate R/gRodon2 requirement at call time.
        assert importlib.util.find_spec("rpy2") is not None

    if capability in {"base", "full"}:
        subprocess.run(
            [sys.executable, "-m", "microgrowagents.cli", "--help"],
            check=True,
            stdout=subprocess.DEVNULL,
        )

    if capability == "base":
        unexpected = [
            module for module in BASE_EXCLUSIONS if importlib.util.find_spec(module)
        ]
        assert unexpected == [], f"optional modules leaked into base install: {unexpected}"


def main() -> None:
    """Parse the requested capability and run its imports."""
    parser = argparse.ArgumentParser()
    parser.add_argument("capability", choices=[*IMPORTS, "full"])
    args = parser.parse_args()
    smoke(args.capability)


if __name__ == "__main__":
    main()

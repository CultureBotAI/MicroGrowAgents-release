"""Visualization module for MicroGrowAgents.

This module contains visualization functions for:
- Sensitivity analysis plots
- Media comparison charts
- Concentration distribution plots
"""

from importlib import import_module
from typing import Any

__all__ = [
    "generate_sensitivity_plots",
]


def __getattr__(name: str) -> Any:
    """Load the plotting stack only when visualization is requested."""
    if name != "generate_sensitivity_plots":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = import_module(
        "microgrowagents.visualization.sensitivity_plots"
    ).generate_sensitivity_plots
    globals()[name] = value
    return value

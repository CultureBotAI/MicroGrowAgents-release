"""Helpers for capability dependencies that are intentionally not in the base wheel."""

from __future__ import annotations

from importlib import import_module
from types import ModuleType


class OptionalDependencyError(ImportError):
    """Raised when a requested MicroGrowAgents capability extra is absent."""


def import_optional(module: str, extra: str) -> ModuleType:
    """Import a module or explain which published extra provides it.

    Args:
        module: Importable module name supplied by the optional dependency.
        extra: MicroGrowAgents extra that installs the complete capability.

    Returns:
        The imported module.

    Raises:
        OptionalDependencyError: If the module or one of its dependencies is absent.
    """
    try:
        return import_module(module)
    except ModuleNotFoundError as error:
        raise OptionalDependencyError(
            f"The '{extra}' capability requires optional dependency '{module}'. "
            f"Install it with: uv pip install \"microgrowagents[{extra}] @ git+https://github.com/CultureBotAI/MicroGrowAgents-release.git\" "
            f"(repository checkout: uv sync --extra {extra})."
        ) from error

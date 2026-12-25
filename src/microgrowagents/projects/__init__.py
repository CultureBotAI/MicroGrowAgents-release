"""Isolated, organism-independent medium design workflows."""

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from microgrowagents.projects.context import ProjectContext, create_project
    from microgrowagents.projects.design import design_project

__all__ = ["ProjectContext", "create_project", "design_project"]


def __getattr__(name: str) -> Any:
    """Load scientific APIs on use, keeping the packaged CLI help dependency-light."""
    if name not in __all__:
        raise AttributeError(name)
    module = "design" if name == "design_project" else "context"
    return getattr(import_module(f"{__name__}.{module}"), name)

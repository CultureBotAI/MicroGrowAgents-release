"""Optional test dependencies must be present in all-extras CI (#1154)."""

import importlib
import importlib.util
import os
from types import ModuleType

import pytest


def import_test_extra(name: str) -> ModuleType:
    """Import a top-level namespace; absent extras fail only in all-extras jobs."""
    if importlib.util.find_spec(name) is None:
        message = f"Optional test dependency {name!r} is unavailable"
        if os.environ.get("MGA_REQUIRE_ALL_EXTRAS") == "1":
            pytest.fail(message + " although this run requires all extras")
        pytest.skip(message)
    # Broken installed packages or missing transitive imports must remain failures.
    return importlib.import_module(name)

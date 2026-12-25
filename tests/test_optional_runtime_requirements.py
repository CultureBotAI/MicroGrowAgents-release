"""All-extras CI must distinguish absent and broken optional adapters (#1154)."""

from __future__ import annotations

from pathlib import Path
import sys
import uuid

import pytest

from tests.optional_runtime_requirements import import_test_extra


def test_missing_extra_can_skip_an_ordinary_local_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """A deliberately absent import namespace may skip only outside the required job."""
    monkeypatch.delenv("MGA_REQUIRE_ALL_EXTRAS", raising=False)
    name = "mga_extra_" + uuid.uuid4().hex
    with pytest.raises(pytest.skip.Exception, match="unavailable"):
        import_test_extra(name)


def test_missing_extra_fails_the_job_that_requires_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """A required missing dependency must produce a failure rather than a skipped test."""
    monkeypatch.setenv("MGA_REQUIRE_ALL_EXTRAS", "1")
    name = "mga_extra_" + uuid.uuid4().hex
    with pytest.raises(pytest.fail.Exception, match="requires all extras"):
        import_test_extra(name)


def test_required_real_module_imports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An actual available adapter module executes normally."""
    name = "mga_extra_" + uuid.uuid4().hex
    (tmp_path / (name + ".py")).write_text("VALUE = 'synthetic module'\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("MGA_REQUIRE_ALL_EXTRAS", "1")
    try:
        assert import_test_extra(name).VALUE == "synthetic module"
    finally:
        sys.modules.pop(name, None)


@pytest.mark.parametrize("required", ["0", "1"])
def test_installed_module_with_missing_transitive_import_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, required: str,
) -> None:
    """Never turn a real broken import into an apparent optional-availability skip."""
    name = "mga_extra_" + uuid.uuid4().hex
    missing = name + "_dependency"
    (tmp_path / (name + ".py")).write_text(f"import {missing}\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("MGA_REQUIRE_ALL_EXTRAS", required)
    with pytest.raises(ModuleNotFoundError, match=missing):
        import_test_extra(name)

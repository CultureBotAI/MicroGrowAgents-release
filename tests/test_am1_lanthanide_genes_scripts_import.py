"""Import regression test for the AM1 lanthanide-genes report scripts (#674).

scripts/generate_am1_lanthanide_genes.py and scripts/generate_am1_lanthanide_genes_core.py
both imported `microgrowagents.skills.simple.analyze_lanthanide_genes` -- not "a module path
that has never existed" (the `skills.simple` package is real and widely used, and its own
`__init__.py` even re-exports `AnalyzeLanthanideGenesSkill` from the correct location), but
a *submodule file* at that exact path that never existed. Commit 33850e0 (2026-02-06) added
the skill under `skills/simple/`; commit f9bfbcf (2026-02-11, "Upgrade MicroGrowAgents skills
framework...") is the one that actually moved it to
`microgrowagents.skills.core.genome.analyze_lanthanide_genes` -- and updated
`tests/test_skills/test_analyze_lanthanide_genes.py`'s import accordingly, but missed these
two scripts. Both have failed with ModuleNotFoundError on every invocation since. Found via
Codex review of PR #673 while verifying an unrelated incident-recovery claim (#672);
commit/date corrected via Codex review of this PR (#677).

These tests import each script as a module (never triggering its `if __name__ ==
"__main__": main()` guard, so no analysis actually runs and production is never touched) --
the exact failure mode is an exception raised at import time, before main() is ever called.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _import_script(module_name: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path.insert(0, 'scripts'); import {module_name}"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )


def test_generate_am1_lanthanide_genes_imports_cleanly():
    result = _import_script("generate_am1_lanthanide_genes")
    assert result.returncode == 0, result.stderr
    assert "ModuleNotFoundError" not in result.stderr


def test_generate_am1_lanthanide_genes_core_imports_cleanly():
    result = _import_script("generate_am1_lanthanide_genes_core")
    assert result.returncode == 0, result.stderr
    assert "ModuleNotFoundError" not in result.stderr

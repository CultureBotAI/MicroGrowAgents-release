"""Tests for audit_script_inventory's code-reference heuristic (#418).

The inventory listed v2_simplified as "imported or invoked by ..._v3.py" when
v3 mentions it only in DOCSTRING PROSE — the evidence heuristic was a raw
substring check, so any prose mention in a .py file promoted a script to
DEV_UTILITY with a fabricated "imported or invoked" rationale. A code
reference means an import statement or the name inside a non-docstring string
literal (subprocess invocations); docstrings and comments are prose.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from audit_script_inventory import is_code_reference  # noqa: E402


def test_docstring_mention_is_not_a_code_reference():
    """The recorded #418 defect verbatim: prose in a module docstring."""
    text = '"""Regenerates the layout of foo_v2_simplified.py with new agents."""\n\nX = 1\n'
    assert not is_code_reference(text, "foo_v2_simplified.py")


def test_function_docstring_mention_is_not_a_code_reference():
    text = (
        "def main():\n"
        '    """Supersedes foo_v2_simplified.py; layout is hardcoded."""\n'
        "    return 0\n"
    )
    assert not is_code_reference(text, "foo_v2_simplified.py")


def test_comment_mention_is_not_a_code_reference():
    text = "# see foo_v2_simplified.py for the old layout\nX = 1\n"
    assert not is_code_reference(text, "foo_v2_simplified.py")


def test_subprocess_invocation_is_a_code_reference():
    text = 'import subprocess\nsubprocess.run(["python", "scripts/foo_v2_simplified.py"])\n'
    assert is_code_reference(text, "foo_v2_simplified.py")


def test_import_statement_is_a_code_reference():
    assert is_code_reference("import foo_v2_simplified\n", "foo_v2_simplified.py")
    assert is_code_reference(
        "from foo_v2_simplified import main\n", "foo_v2_simplified.py"
    )


def test_fstring_invocation_is_a_code_reference():
    text = 'cmd = f"uv run python scripts/foo_v2_simplified.py --x {n}"\n'
    assert is_code_reference(text, "foo_v2_simplified.py")


def test_unparseable_source_falls_back_to_substring():
    """A .py corpus file that does not parse must stay conservative (count
    the mention) rather than silently dropping real references."""
    text = "this is not (valid python foo_v2_simplified.py"
    assert is_code_reference(text, "foo_v2_simplified.py")

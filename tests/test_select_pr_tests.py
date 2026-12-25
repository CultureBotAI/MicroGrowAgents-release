"""A pull request runs the tests it is most likely to break, not only the tier.

#1877 narrowed the critical tier. The selection here keeps what the old size gave by
accident: #1563's case, where an edit to a script alone runs the test that pins it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts import select_pr_tests as select
from tests.release_tree import unless_shipped

ROOT = Path(__file__).resolve().parents[1]


def write(root: Path, relative: str, text: str = "def test_x():\n    pass\n") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A small checkout whose test modules name a script, a record and a helper."""
    write(tmp_path, "tests/test_names_tool.py", "from scripts import make_tool\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_names_toolbox.py", "import make_toolbox\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_names_record.py", "RECORD = 'record_v2.json'\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_names_package.py", "from src import mypkg\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_uses_helper.py", "from tests.shared_fixture import f\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_host.py", "def trace():\n    return 1\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_imports_host.py", "from tests.test_host import trace\ndef test_x():\n    pass\n")
    write(tmp_path, "tests/test_unrelated.py")
    write(tmp_path, "tests/sub/test_in_sub.py")
    write(tmp_path, "tests/shared_fixture.py", "def f():\n    return 1\n")
    return tmp_path


def test_a_changed_test_module_is_selected(tree: Path) -> None:
    assert select.select(["tests/test_unrelated.py"], tree) == ["tests/test_unrelated.py"]


def test_a_deleted_test_module_is_not_selected(tree: Path) -> None:
    assert select.select(["tests/test_gone.py"], tree) == []


def test_a_changed_script_selects_modules_naming_its_stem_as_a_whole_word(tree: Path) -> None:
    assert select.select(["scripts/make_tool.py"], tree) == ["tests/test_names_tool.py"]


def test_a_package_init_selects_modules_naming_its_folder(tree: Path) -> None:
    assert select.select(["src/mypkg/__init__.py"], tree) == ["tests/test_names_package.py"]


@pytest.mark.parametrize("source,chosen", [
    ("src/pkg/widget.py", ["tests/test_pkg_widget_1234.py"]),
    ("src/pkg/widget/__init__.py", ["tests/test_pkg_widget_1234.py"]),
    ("src/pkg/widge.py", []),
])
def test_a_source_file_selects_test_modules_named_after_it(
    tree: Path, source: str, chosen: list[str],
) -> None:
    """A test that imports through the package never writes the file's name (#1891)."""
    write(tree, "tests/test_pkg_widget_1234.py", "from src.pkg import Thing\ndef test_x():\n    pass\n")
    assert select.select([source], tree) == chosen


def test_a_changed_record_selects_modules_naming_its_file_name(tree: Path) -> None:
    assert select.select(["provenance/deep/record_v2.json"], tree) == ["tests/test_names_record.py"]


def test_a_changed_helper_under_tests_selects_the_modules_using_it(tree: Path) -> None:
    assert select.select(["tests/shared_fixture.py"], tree) == ["tests/test_uses_helper.py"]


@pytest.fixture
def package(tree: Path) -> Path:
    """A test reaches src/pkg/deep.py only as test_api -> pkg -> impl -> deep (#1882)."""
    write(tree, "src/pkg/__init__.py", "from .impl import Thing\nfrom .other import Other\n")
    write(tree, "src/pkg/impl.py", "def load():\n    from pkg.deep import helper\n    return helper\nThing = 1\n")
    write(tree, "src/pkg/deep.py", "helper = 1\n")
    write(tree, "src/pkg/other.py", "Other = 1\n")
    write(tree, "tests/test_api.py", "from pkg import Thing\ndef test_x():\n    pass\n")
    write(tree, "scripts/front_end.py", "from back_end import run\n")
    write(tree, "scripts/back_end.py", "run = 1\n")
    write(tree, "tests/test_cli.py", "from scripts import front_end\ndef test_x():\n    pass\n")
    return tree


@pytest.mark.parametrize("changed", ["src/pkg/deep.py", "src/pkg/impl.py"])
def test_a_source_file_selects_the_tests_that_reach_it_through_imports(
    package: Path, changed: str,
) -> None:
    assert select.select([changed], package) == ["tests/test_api.py"]


def test_imports_lead_to_the_module_defining_a_name_not_to_the_whole_package(package: Path) -> None:
    """Otherwise every test that imports anything from a package reaches all of it."""
    assert select.select(["src/pkg/other.py"], package) == []


@pytest.mark.parametrize("changed,chosen", [
    ("src/lazy/alpha.py", ["tests/test_lazy.py"]),
    ("src/lazy/beta.py", []),
    ("src/vague/gamma.py", ["tests/test_vague.py"]),
])
def test_packages_that_load_lazily_are_followed(package: Path, changed: str, chosen: list[str]) -> None:
    """A name table says which module a name comes from; without one, any of them may be it."""
    write(package, "src/lazy/__init__.py",
          "TABLE = {'One': 'alpha', 'Two': 'beta'}\ndef __getattr__(name):\n    return TABLE[name]\n")
    write(package, "src/vague/__init__.py", "def __getattr__(name):\n    return name\n")
    for path in ("src/lazy/alpha.py", "src/lazy/beta.py", "src/vague/gamma.py"):
        write(package, path, "")
    write(package, "tests/test_lazy.py", "from lazy import One\ndef test_x():\n    pass\n")
    write(package, "tests/test_vague.py", "from vague import Any\ndef test_x():\n    pass\n")
    assert select.select([changed], package) == chosen


def test_a_deleted_source_file_selects_the_tests_that_reached_it(package: Path) -> None:
    (package / "src/pkg/deep.py").unlink()
    assert select.select(["src/pkg/deep.py"], package) == ["tests/test_api.py"]


def test_scripts_that_import_a_sibling_by_its_bare_name_are_followed(package: Path) -> None:
    assert select.select(["scripts/back_end.py"], package) == ["tests/test_cli.py"]


def test_a_script_in_a_subfolder_imported_by_its_bare_name_is_followed(package: Path) -> None:
    """Tests put scripts/<folder> on sys.path and import from it directly."""
    write(package, "scripts/inner/scorer.py", "from pkg.deep import helper\n")
    write(package, "tests/test_score.py", "from scorer import helper\ndef test_x():\n    pass\n")
    assert select.select(["src/pkg/deep.py"], package) == ["tests/test_api.py", "tests/test_score.py"]
    write(package, "scripts/outer/scorer.py", "")  # now the name is ambiguous
    assert select.select(["src/pkg/deep.py"], package) == ["tests/test_api.py"]


def test_a_changed_package_init_selects_the_tests_importing_through_it(package: Path) -> None:
    """Its re-exports are what those tests import, though the names are defined elsewhere."""
    write(package, "src/pkg/front.py", "from . import Thing\n")
    write(package, "tests/test_front.py", "from pkg.front import Thing\ndef test_x():\n    pass\n")
    write(package, "src/group/__init__.py", "from pkg import Thing\n")
    write(package, "tests/test_group.py", "from group import Thing\ndef test_x():\n    pass\n")
    assert select.Imports(package, []).importers(["src/pkg/__init__.py"]) & select.test_modules(package).keys() == {
        "tests/test_api.py", "tests/test_front.py", "tests/test_group.py"}


def test_a_file_that_does_not_parse_is_reported_and_does_not_stop_the_selection(
    package: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    write(package, "src/pkg/broken.py", "def (\n")
    assert select.select(["src/pkg/deep.py"], package) == ["tests/test_api.py"]
    assert "src/pkg/broken.py" in capsys.readouterr().err


def test_a_changed_test_module_selects_the_modules_importing_from_it(tree: Path) -> None:
    """Some test modules import helpers from others; a change to the host breaks them."""
    assert select.select(["tests/test_host.py"], tree) == [
        "tests/test_host.py", "tests/test_imports_host.py",
    ]


def test_a_deleted_test_module_selects_the_modules_importing_from_it(tree: Path) -> None:
    (tree / "tests/test_host.py").unlink()
    assert select.select(["tests/test_host.py"], tree) == ["tests/test_imports_host.py"]


@pytest.mark.parametrize("path", [
    "uv.lock", "conftest.py", "tests/conftest.py", "tests/checkout_write_guard.py",
    # Every name pytest 9 reads configuration from, at the root or directly in tests/ (#1889).
    "pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini",
    "setup.cfg", "tests/pytest.ini", "tests/.pytest.toml", "tests/pyproject.toml", "tests/setup.cfg",
])
def test_files_every_test_depends_on_request_the_full_suite(tree: Path, path: str) -> None:
    assert select.select([path, "tests/test_unrelated.py"], tree) is None


@pytest.mark.parametrize("path", ["docs/pytest.ini", "tests/fixtures/pyproject.toml"])
def test_a_configuration_name_elsewhere_is_an_ordinary_file(tree: Path, path: str) -> None:
    """pytest searches from tests/ upward, so a file deeper down or outside cannot govern a run."""
    assert select.select([path], tree) == []


def test_a_module_named_like_pytests_other_pattern_is_a_test_module(tree: Path) -> None:
    write(tree, "tests/tool_test.py", "import make_tool\ndef test_x():\n    pass\n")
    assert select.select(["scripts/make_tool.py"], tree) == [
        "tests/test_names_tool.py", "tests/tool_test.py",
    ]


def test_a_nested_conftest_selects_every_module_under_its_folder(tree: Path) -> None:
    assert select.select(["tests/sub/conftest.py"], tree) == ["tests/sub/test_in_sub.py"]


def test_only_collectable_test_modules_are_selected(tree: Path) -> None:
    write(tree, "tests/test_old.bak.py", "import make_tool\n")
    write(tree, "tests/helper_names_tool.py", "import make_tool\n")
    assert select.select(["scripts/make_tool.py"], tree) == ["tests/test_names_tool.py"]


def test_selection_is_sorted_and_free_of_duplicates(tree: Path) -> None:
    chosen = select.select(["tests/test_names_tool.py", "scripts/make_tool.py",
                            "provenance/record_v2.json"], tree)
    assert chosen == ["tests/test_names_record.py", "tests/test_names_tool.py"]


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=fixture",
                           "-c", "user.email=fixture@example.invalid", *args],
                          check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    """A real repository with a base branch and a pull-request branch that edits,
    deletes and renames files."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    write(root, "scripts/make_tool.py", "VALUE = 1\n")
    write(root, "provenance/record_v2.json", "{}\n")
    write(root, "docs/old_name.md", "kept text\n" * 5)
    write(root, "tests/test_names_tool.py", "from scripts import make_tool\ndef test_x():\n    pass\n")
    write(root, "tests/test_names_doc.py", "DOC = 'new_name.md'\ndef test_x():\n    pass\n")
    write(root, "tests/test_names_record.py", "RECORD = 'record_v2.json'\ndef test_x():\n    pass\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "switch", "-q", "-c", "pr")
    write(root, "scripts/make_tool.py", "VALUE = 2\n")
    (root / "provenance/record_v2.json").unlink()
    (root / "docs/old_name.md").rename(root / "docs/new_name.md")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "pull request")
    return root


def test_changed_paths_keep_deletions_and_both_sides_of_a_rename(repository: Path) -> None:
    assert select.changed_paths("main", "HEAD", repository) == [
        "docs/new_name.md", "docs/old_name.md", "provenance/record_v2.json", "scripts/make_tool.py",
    ]


def test_the_command_prints_one_module_per_line(repository: Path) -> None:
    """The record was deleted and the doc renamed; the modules naming either still run."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/select_pr_tests.py"), "--base", "main",
         "--root", str(repository)],
        check=True, capture_output=True, text=True,
    )
    assert result.stdout.splitlines() == [
        "tests/test_names_doc.py", "tests/test_names_record.py", "tests/test_names_tool.py",
    ]


def test_the_command_prints_full_when_every_test_may_be_affected(repository: Path) -> None:
    write(repository, "pyproject.toml", "[project]\nname = 'fixture'\n")
    git(repository, "add", "-A")
    git(repository, "commit", "-q", "-m", "configuration")
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/select_pr_tests.py"), "--base", "main",
         "--root", str(repository)],
        check=True, capture_output=True, text=True,
    )
    assert result.stdout == "FULL\n"
    assert "pyproject.toml" in result.stderr


@pytest.mark.parametrize("generator,module", [
    ("scripts/figures/round2_screen_own_plate_590.py", "tests/test_round2_screen_own_plate_590.py"),
    ("scripts/figures/pqq_evidence_provenance.py", "tests/test_pqq_evidence_provenance.py"),
])
def test_an_edit_to_a_pinned_generator_alone_runs_its_pin_test(generator: str, module: str) -> None:
    """#1563: these records pin their generator's bytes; a script-only edit must run the pin."""
    chosen = select.select([generator], ROOT)
    assert chosen is not None
    assert module in chosen


@pytest.mark.parametrize("pinned,module", [
    ("provenance/reproduction/pqq_evidence_record/SAMN02604258_bakta_pqq_rows.tsv",
     "tests/test_pqq_evidence_provenance.py"),
    ("notes/FACTS__Methylorubrum_AM1_vs_MP_medium.md", "tests/test_pqq_fact_sheet_origin.py"),
])
def test_an_edit_to_a_file_a_record_pins_runs_the_test_that_pins_it(pinned: str, module: str) -> None:
    """#2048: neither file is an input of the PQQ evidence chart since #2044; a test still pins each."""
    chosen = select.select([pinned], ROOT)
    assert chosen is not None
    assert module in chosen


@pytest.fixture
def pr_checkout(tmp_path: Path) -> tuple[Path, Path]:
    """A pull-request checkout for the workflow's test step: a real repository with an
    origin/main, the real selector, and stand-ins for uv (which runs the selector with this
    interpreter) and just (which records the recipe it was asked for)."""
    root = tmp_path / "checkout"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    write(root, "scripts/select_pr_tests.py", (ROOT / "scripts/select_pr_tests.py").read_text())
    write(root, "scripts/make_tool.py", "VALUE = 1\n")
    write(root, "tests/test_names_tool.py", "from scripts import make_tool\ndef test_x():\n    pass\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(root, "switch", "-q", "-c", "pr")
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "uv").write_text(
        f"#!{sys.executable}\nimport os, sys\nargs = sys.argv[1:]\n"
        "assert args[:3] == ['run', '--no-sync', 'python'], args\n"
        "os.execv(sys.executable, [sys.executable, *args[3:]])\n")
    (tools / "just").write_text(
        f"#!{sys.executable}\nimport json, os, sys\nfrom pathlib import Path\n"
        "Path(os.environ['JUST_RECORD']).write_text(json.dumps(sys.argv[1:]))\n")
    for tool in ("uv", "just"):
        (tools / tool).chmod(0o755)
    return root, tools


def run_pr_step(root: Path, tools: Path, record: Path, base: str = "main") -> subprocess.CompletedProcess[str]:
    """Run the real pull-request branch of the workflow's test step under plain bash, without
    the `-e` GitHub adds, so the step has to fail by itself."""
    steps = yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())["jobs"]["test"]["steps"]
    step = next(item for item in steps if item.get("id") == "tests")
    script = step["run"].replace("${{ github.event_name }}", "pull_request")
    script = script.replace("${{ github.base_ref }}", base)
    env = dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ['PATH']}",
               RUNNER_TEMP=str(record.parent), JUST_RECORD=str(record))
    return subprocess.run(["bash", "-c", script], cwd=root, env=env,
                          capture_output=True, text=True, timeout=60)


@unless_shipped(".github/workflows/main.yaml")
def test_the_pr_step_passes_its_selection_to_the_tier_recipe(
    pr_checkout: tuple[Path, Path], tmp_path: Path,
) -> None:
    root, tools = pr_checkout
    write(root, "scripts/make_tool.py", "VALUE = 2\n")
    git(root, "commit", "-q", "-a", "-m", "edit the tool")
    record = tmp_path / "just.json"

    result = run_pr_step(root, tools, record)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(record.read_text()) == ["test-critical-plus", "tests/test_names_tool.py"]


@unless_shipped(".github/workflows/main.yaml")
def test_the_pr_step_passes_an_empty_selection_as_one_empty_argument(
    pr_checkout: tuple[Path, Path], tmp_path: Path,
) -> None:
    root, tools = pr_checkout
    write(root, "docs/unnamed.md", "text\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "a file no test names")
    record = tmp_path / "just.json"

    result = run_pr_step(root, tools, record)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(record.read_text()) == ["test-critical-plus", ""]


@unless_shipped(".github/workflows/main.yaml")
def test_the_pr_step_runs_the_full_suite_for_a_configuration_change(
    pr_checkout: tuple[Path, Path], tmp_path: Path,
) -> None:
    root, tools = pr_checkout
    write(root, "pytest.ini", "[pytest]\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "configure pytest")
    record = tmp_path / "just.json"

    result = run_pr_step(root, tools, record)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(record.read_text()) == ["pytest"]
    # The nightly branch also runs `just pytest`; this notice is the pull-request branch's.
    assert "This PR changes a file every test depends on" in result.stdout


@unless_shipped(".github/workflows/main.yaml")
def test_the_pr_step_fails_when_the_selector_fails(
    pr_checkout: tuple[Path, Path], tmp_path: Path,
) -> None:
    root, tools = pr_checkout
    record = tmp_path / "just.json"

    result = run_pr_step(root, tools, record, base="no-such-branch")
    assert result.returncode != 0
    assert not record.exists(), "no recipe may run on a guessed selection"
    assert "select_pr_tests.py failed" in result.stdout
    assert "fatal:" in result.stderr, "git's own message must reach the log"


@unless_shipped(".github/workflows/main.yaml")
def test_the_nightly_does_not_depend_on_the_tier_list() -> None:
    """A stale list must not stop the only run of the whole suite (#1892)."""
    steps = yaml.safe_load((ROOT / ".github/workflows/main.yaml").read_text())["jobs"]["test"]["steps"]
    gates = [step for step in steps if "check-critical-tier" in step.get("run", "")]
    assert [step.get("if") for step in gates] == ["github.event_name == 'pull_request'"]

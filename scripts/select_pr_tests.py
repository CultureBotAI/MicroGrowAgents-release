"""Choose the test modules a pull request runs on top of the critical tier (#1877, #1563).

Pull requests run the critical tier (tests/critical_modules.txt) plus the modules this
script prints. The tier is short on purpose (#1877); this adds the modules the pull request
is most likely to break:

- every test module it changes that still exists;
- every test module that names a file it changes: a Python file by its stem as a whole
  word (a package's __init__.py by its folder's name), any other file by its file name.
  A Python file's stem also counts inside a test module's own file name, because a test
  that imports through the package may never write the file's name (#1891);
- every test module that reaches a changed Python file through imports, however many files
  lie between (#1882). An import from a package leads to the module that defines the name,
  not to everything the package loads; otherwise almost every test would reach almost
  every file.
  Deleted files and both sides of a rename count, because the modules naming a removed
  file are the ones its removal breaks. Test modules count too, since some import helpers
  from others, and so do files under tests/ that are not test modules, such as fixtures.

Some files reach every test without being named: uv.lock (the dependencies), a conftest.py
at the root or in tests/, the write guard tests/conftest.py loads, and every file pytest 9 reads its configuration from
(pytest.toml, .pytest.toml, pytest.ini, .pytest.ini, pyproject.toml, tox.ini, setup.cfg)
when it lies at the root or directly in tests/. A PR run passes explicit tests/ paths, so
pytest searches from tests/ upward and a file there would govern the PR run but not the
nightly. A pull request that changes one of them gets the single line FULL, and CI runs
the whole suite. A deeper conftest.py selects every module under its folder.

The matching over-selects on purpose: a module that only mentions a common name runs too.
A safety net should fail by running too much. Neither this nor the tier runs, before
merge, a test that reaches a changed file only through a subprocess, a command name, a
conftest.py fixture or a module loaded by path or by a string, or that scans whole folders,
unless the tier names it (#1881).
A symlinked test folder is not followed, though pytest would follow it. The nightly full
suite still runs everything; this narrows what can merge green before it runs.

Inputs:  the git diff from the merge base of --base and --head (the form GitHub's
         pull-request check uses) and the test modules of the checkout at --root.
Outputs: stdout, one repository-relative test module per line, sorted, or the single line
         FULL; a one-line account on stderr.
Usage:   python scripts/select_pr_tests.py --base origin/main [--head HEAD] [--root PATH]
"""

from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
import warnings
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[1]

#: Files that change what every test does without any test naming them.
EVERY_TEST = frozenset({
    "uv.lock", "conftest.py", "tests/conftest.py", "tests/checkout_write_guard.py",
})

#: The files pytest 9 reads its configuration from, in its search order (#1889).
PYTEST_CONFIG = frozenset({
    "pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini",
    "setup.cfg",
})


def reaches_every_test(changed_path: str) -> bool:
    """Whether a change to this path can change every test without any test naming it:
    an EVERY_TEST file, or a pytest configuration file at the root or directly in tests/."""
    if changed_path in EVERY_TEST:
        return True
    path = PurePosixPath(changed_path)
    return path.name in PYTEST_CONFIG and path.parent.as_posix() in (".", "tests")


def is_test_module(path: PurePosixPath) -> bool:
    """A module pytest collects here: tests/**/test_*.py or *_test.py, backups excluded."""
    return (
        path.parts[:1] == ("tests",)
        and path.suffix == ".py"
        and (path.name.startswith("test_") or path.stem.endswith("_test"))
        and ".bak" not in path.name
    )


def test_modules(root: Path) -> dict[str, str]:
    """Every test module of the checkout at `root`, with its text."""
    found = {}
    for path in sorted((root / "tests").rglob("*.py")):
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if path.is_file() and is_test_module(relative):
            found[str(relative)] = path.read_text(errors="replace")
    return found


def changed_paths(base: str, head: str = "HEAD", root: Path = REPO) -> list[str]:
    """Every path changed between the merge base of `base` and `head`, and `head`.

    Deleted paths and both sides of a rename or copy are kept.
    """
    out = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-status", "-M", "-z", f"{base}...{head}"],
        check=True, stdout=subprocess.PIPE, text=True,  # git's own error goes to the log
    ).stdout
    fields = out.split("\0")
    paths: set[str] = set()
    index = 0
    while index < len(fields) and fields[index]:
        status = fields[index]
        width = 2 if status[:1] in ("R", "C") else 1
        paths.update(fields[index + 1:index + 1 + width])
        index += 1 + width
    return sorted(paths)


class Imports:
    """Which Python files of a checkout import which, by the module that defines each name.

    `changed` files are part of the map even when the checkout no longer has them, so the
    files that imported a deleted module are still found.
    """

    ROOTS = ("src", "scripts", "tests")

    def __init__(self, root: Path, changed: list[str]) -> None:
        present = {path.relative_to(root).as_posix()
                   for top in self.ROOTS for path in (root / top).rglob("*.py") if path.is_file()}
        python = {path for path in changed if path.endswith(".py") and path.split("/")[0] in self.ROOTS}
        self.files = present | python
        self.modules = {self._dotted(path): path for path in sorted(self.files)}
        self.scripts: dict[str, list[str]] = {}
        for path in sorted(self.files):
            if path.startswith("scripts/"):
                self.scripts.setdefault(PurePosixPath(path).stem, []).append(path)
        self.trees: dict[str, ast.Module] = {}
        for path in sorted(present):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", SyntaxWarning)
                    self.trees[path] = ast.parse((root / path).read_bytes())
            except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
                print(f"select_pr_tests: {path} does not parse, so its imports are unknown: {error}",
                      file=sys.stderr)
        self.names = {path: self._package_names(path) for path in self.trees if path.endswith("/__init__.py")}

    @staticmethod
    def _dotted(path: str) -> str:
        parts = list(PurePosixPath(path).with_suffix("").parts)
        parts = parts[1:] if parts[0] == "src" else parts
        return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)

    def _source(self, path: str, node: ast.ImportFrom) -> str:
        """The dotted module an `import from` statement in `path` names."""
        if not node.level:
            return node.module or ""
        package = self._dotted(path).split(".")
        package = package if path.endswith("/__init__.py") else package[:-1]
        package = package[:len(package) - node.level + 1]
        return ".".join(package + ([node.module] if node.module else []))

    def _package_names(self, path: str) -> dict[str, tuple[str, str]]:
        """Name -> (module, name there) for what a package re-exports or loads lazily by table."""
        package, found = self._dotted(path), {}
        for node in ast.walk(self.trees[path]):
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if (isinstance(key, ast.Constant) and isinstance(key.value, str)
                            and isinstance(value, ast.Constant) and isinstance(value.value, str)
                            and f"{package}.{value.value}" in self.modules):
                        found[key.value] = (f"{package}.{value.value}", key.value)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    found[alias.asname or alias.name] = (self._source(path, node), alias.name)
        return found

    def _module(self, importer: str, name: str) -> str | None:
        """The file of a dotted module, or of a script imported by its bare name.

        Scripts and tests put their own folder or one under scripts/ on sys.path, so a bare
        name means the file beside the importer, or the only script of that name.
        """
        beside = f"{PurePosixPath(importer).parent}/{name.replace('.', '/')}.py"
        if name in self.modules or beside in self.files:
            return self.modules.get(name, beside)
        named = [] if name in sys.stdlib_module_names else self.scripts.get(name, [])
        return named[0] if len(named) == 1 else None

    def _defining(self, importer: str, module: str, name: str, depth: int = 0) -> set[str]:
        """The files an import of `name` from `module` leads to."""
        if f"{module}.{name}" in self.modules:
            return {self.modules[f"{module}.{name}"]}
        path = self._module(importer, module)
        if path is None:
            return set()
        if path not in self.names or depth > 5:
            return {path}
        if name in self.names[path]:
            return self._defining(path, *self.names[path][name], depth + 1) or {path}
        lazy = any(isinstance(node, ast.FunctionDef) and node.name == "__getattr__"
                   for node in self.trees[path].body)
        folder = str(PurePosixPath(path).parent)
        return {path} | ({other for other in self.files if str(PurePosixPath(other).parent) == folder}
                         if lazy else set())

    def importers(self, changed: list[str]) -> set[str]:
        """Every file that reaches one of `changed` through imports."""
        imported_by: dict[str, set[str]] = {}
        through: dict[str, set[str]] = {}  # package file -> the files importing names from it
        for path, tree in self.trees.items():
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    targets = {self._module(path, alias.name) for alias in node.names} - {None}
                elif isinstance(node, ast.ImportFrom):
                    source = self._source(path, node)
                    package = self._module(path, source)
                    if package and package.endswith("/__init__.py"):
                        through.setdefault(package, set()).add(path)
                    targets = {target for alias in node.names
                               for target in self._defining(path, source, alias.name)}
                else:
                    continue
                for target in targets:
                    imported_by.setdefault(str(target), set()).add(path)
        # A changed package file can break what it re-exports, so everything importing from
        # it is affected, and from any package that re-exports those names in turn.
        reached: set[str] = set()
        packages = [path for path in changed if path.endswith("/__init__.py")]
        while packages:
            new = through.get(packages.pop(), set()) - reached
            reached |= new
            packages.extend(path for path in new if path.endswith("/__init__.py"))
        queue = [*changed, *reached]
        while queue:
            new = imported_by.get(queue.pop(), set()) - reached
            reached |= new
            queue.extend(new)
        return reached


def select(changed: list[str], root: Path = REPO) -> list[str] | None:
    """The test modules to add to the tier for a diff touching `changed`.

    None means the diff touches a file every test depends on: run the full suite.
    """
    if any(reaches_every_test(changed_path) for changed_path in changed):
        return None
    modules = test_modules(root)
    chosen: set[str] = set()
    names: list[re.Pattern[str]] = []
    for changed_path in changed:
        path = PurePosixPath(changed_path)
        if is_test_module(path) and changed_path in modules:
            chosen.add(changed_path)
        if path.name == "conftest.py":
            folder = f"{path.parent}/"
            chosen.update(module for module in modules if module.startswith(folder))
            continue
        if path.suffix == ".py":
            word = path.parent.name if path.stem == "__init__" else path.stem
            names.append(re.compile(rf"\b{re.escape(word)}\b"))
            own = re.compile(rf"(?:^|_){re.escape(word)}(?:_|$)")
            chosen.update(module for module in modules if own.search(PurePosixPath(module).stem))
        else:
            names.append(re.compile(re.escape(path.name)))
    if names:
        chosen.update(
            module for module, text in modules.items()
            if any(name.search(text) for name in names)
        )
    python = [path for path in changed if path.endswith(".py")]
    if python:
        chosen |= Imports(root, python).importers(python) & modules.keys()
    return sorted(chosen)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--base", required=True, help="the branch the pull request merges into")
    ap.add_argument("--head", default="HEAD", help="the pull request's commit (default: HEAD)")
    ap.add_argument("--root", type=Path, default=REPO, help="the checkout (default: this one)")
    args = ap.parse_args(argv)

    changed = changed_paths(args.base, args.head, args.root)
    chosen = select(changed, args.root)
    if chosen is None:
        touched = ", ".join(sorted(c for c in changed if reaches_every_test(c)))
        print(f"select_pr_tests: {touched} changed, so every test may be affected", file=sys.stderr)
        print("FULL")
        return 0
    print(f"select_pr_tests: {len(changed)} changed path(s), {len(chosen)} test module(s) "
          "selected", file=sys.stderr)
    for module in chosen:
        print(module)
    return 0


if __name__ == "__main__":
    sys.exit(main())

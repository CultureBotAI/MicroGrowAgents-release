#!/usr/bin/env python3
"""Apply the #1266 supported-cd review correction (2026-10-13).

Input: initial shared replay_code.py implementation.
Output: current-cwd portable discovery with separately guarded legacy discovery.
Preserves historical sidecars and all scientific records.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    path = ROOT / "src/microgrowagents/provenance/replay_code.py"
    text = path.read_text()
    old = 'def _script_paths(command: str, root: Path) -> list[Path]:'
    assert text.count(old) == 1
    text = text.replace(old, 'def _legacy_script_paths(command: str, root: Path) -> list[Path]:')
    marker = '\ndef _script_records(command: str, root: Path) -> list[tuple[str, bytes]] | None:'
    assert text.count(marker) == 1
    text = text.replace(marker, '''
def _script_paths(command: str, root: Path) -> list[Path] | None:
    """Resolve supported cd commands in order, without a repository-root fallback."""
    tokens = [token.strip("\\\"'") for token in command.split()]
    working = root
    paths: list[Path] = []
    skip = False
    for index, token in enumerate(tokens):
        if skip:
            skip = False
            continue
        if token == "cd":
            if index + 1 == len(tokens) or tokens[index + 1].startswith("-"):
                return None
            working = working / tokens[index + 1]
            if not working.is_dir():
                return None
            skip = True
        elif token == "just" and index + 1 < len(tokens):
            # Recipe discovery is intentionally one level and root-scoped.
            if working != root:
                return None
            recipe_paths = scripts_in_just_recipe(tokens[index + 1], root)
            if not recipe_paths:
                return None
            paths.extend(recipe_paths)
            skip = True
        elif token.endswith((".py", ".sh")) and not token.startswith("-"):
            paths.append(working / token)
    return sorted(set(paths))


def _script_records(
    command: str, root: Path, *, legacy: bool = False,
) -> list[tuple[str, bytes]] | None:''')
    old = '    for path in _script_paths(command, root):'
    assert text.count(old) == 1
    text = text.replace(old, '''    paths = _legacy_script_paths(command, root) if legacy else _script_paths(command, root)
    if paths is None:
        return None
    for path in paths:''')
    old = '        records = _script_records(command, root)\n        if records is None:'
    assert text.count(old) == 1
    text = text.replace(old, '''        # Legacy digests covered a broader candidate set. Reproduce their exact
        # spelling only after the command's current working-dir targets resolve.
        if _script_records(command, root) is None:
            return CodeBinding("UNVERIFIABLE", "command scripts cannot be fully resolved within this checkout")
        records = _script_records(command, root, legacy=True)
        if records is None:''')
    path.write_text(text)


if __name__ == "__main__":
    main()

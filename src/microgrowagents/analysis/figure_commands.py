"""Check that the commands REPRODUCIBILITY.md records for each figure can actually run.

WHY THIS EXISTS. `REPRODUCIBILITY.md` is the manuscript's reproducibility contract: for every
display item it names a generating script, an input, and a command a reader can paste. Four of
those commands were wrong, and one was wrong in the worst possible way — `Figure 3` records
`generate_lhs_scatterplot_matrix.py --design-version v10`, but that script defines **no
argument parser at all**. The flag is not rejected; it is silently ignored, and the script goes
on to read a hardcoded `plate_designs_v6/complete_formulations_v6.json`. A reader following the
manuscript gets a **v6 figure with no error**, while the caption says v10.

That is the failure mode worth gating: not a command that breaks, but one that succeeds and
produces the wrong artifact.

WHAT IS CHECKED, and deliberately what is not. This resolves the recorded command against the
script's REAL interface:

- the script exists;
- if the command passes flags to a script with no parser, every flag is being ignored
  (`FLAGS_IGNORED` — the Figure 2 and Figure 3 case);
- if the script has a parser, each passed flag is one it actually defines (`UNKNOWN_FLAG` —
  the Figure 4 `--target` and Figure S1 `--pair` case).

It does NOT execute anything. Running figure generation would rewrite published artifacts,
which is exactly what must not happen to check a docstring. Static resolution catches the whole
recorded class without touching an output.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

#: A `scripts/foo.py` mention inside a command cell.
SCRIPT_RE = re.compile(r"(scripts/[A-Za-z0-9_/]+\.py)")
#: A long flag as written in a recorded command.
FLAG_RE = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")

#: Flags belonging to the runner rather than the script, so never the script's to define.
RUNNER_FLAGS = frozenset({"--no-cache", "--quiet"})


@dataclass(frozen=True)
class CommandProblem:
    """One defect in a recorded figure command."""

    figure: str
    script: str
    kind: str  # MISSING_SCRIPT | FLAGS_IGNORED | UNKNOWN_FLAG | UNSUPPORTED_COMMAND
    detail: str

    def render(self) -> str:
        return f"{self.figure}: [{self.kind}] {self.script} — {self.detail}"


@dataclass(frozen=True)
class ScriptInterface:
    """What a script actually accepts, read from its source rather than by running it."""

    exists: bool
    has_parser: bool
    flags: frozenset


def script_interface(path: Path) -> ScriptInterface:
    """Resolve a script's real CLI surface by parsing it.

    `has_parser` is true if the script builds an ArgumentParser OR reads `sys.argv` — the
    second matters because a script can handle arguments by hand, and calling that "no parser"
    would produce a false positive.

    >>> import tempfile, pathlib
    >>> d = pathlib.Path(tempfile.mkdtemp())
    >>> _ = (d / "s.py").write_text("import argparse\\np=argparse.ArgumentParser()\\n"
    ...                             "p.add_argument('--alpha')\\n")
    >>> i = script_interface(d / "s.py")
    >>> i.has_parser, sorted(i.flags)
    (True, ['--alpha'])
    """
    if not path.exists():
        return ScriptInterface(False, False, frozenset())

    src = path.read_text(encoding="utf-8", errors="replace")
    has_parser = ("ArgumentParser" in src) or ("sys.argv" in src)

    flags = set()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        # Fall back to a regex sweep rather than claiming the script has no flags.
        flags = {m for m in FLAG_RE.findall(src)}
        return ScriptInterface(True, has_parser, frozenset(flags))

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr == "add_argument":
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    if arg.value.startswith("--"):
                        flags.add(arg.value)
    return ScriptInterface(True, has_parser, frozenset(flags))


def parse_reproducibility_rows(text: str) -> List[dict]:
    """Read artifact-command tables and legacy Figure/Table rows from Markdown.

    An explicit ``Artifact`` header with a ``Command`` column opts a table into stable
    source identities. Its command cell must contain one backticked script invocation;
    unsupported commands are retained as errors rather than silently omitted. Legacy
    tables retain their Figure/Table-prefix recognition and last-invocation-cell lookup.
    The result's historical ``figure`` key remains unchanged for callers.
    """
    rows = []
    artifact_command_column = None
    for line in text.splitlines():
        if not line.startswith("|"):
            artifact_command_column = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        fig = cells[0].strip("* ")
        if fig == "Artifact" and "Command" in cells:
            artifact_command_column = cells.index("Command")
            continue
        if all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        if artifact_command_column is not None:
            cell = cells[artifact_command_column] if artifact_command_column < len(cells) else ""
            span = re.fullmatch(r"`([^`\n]+)`", cell)
            command = span.group(1).strip() if span else cell
            supported = span is not None and re.match(
                r"^(?:(?:uv run )?python[0-9.]*\s+|uv run )?scripts/[A-Za-z0-9_/]+\.py(?:\s|$)",
                command,
            ) is not None and not re.search(r"[;&|]", command)
            rows.append({"figure": fig, "command": command, "unsupported": not supported})
            continue
        if not re.match(r"^(Figure|Table)\s", fig):
            continue
        for cell in reversed(cells):
            invocations = extract_invocations(cell)
            if invocations:
                rows.append({"figure": fig, "command": " && ".join(invocations)})
                break
    return rows


#: A command as the table writes it. Accepts every form that actually runs a script:
#: `python x.py`, `uv run python x.py`, `uv run x.py`, and a bare `scripts/x.py`.
#: Missing a form is not neutral — an unrecognised row is SKIPPED, and a gate that
#: skips cannot fail, which is the property this module exists to remove (#186).
INVOCATION_RE = re.compile(
    r"`((?:uv run )?(?:python[0-9.]*\s+)?(?:-m\s+)?[^`\n]*?scripts/[^`\n]*)`"
)


def extract_invocations(cell: str) -> List[str]:
    """Backticked shell invocations only — not prose that happens to name a flag.

    This distinction is load-bearing. When a broken command is corrected, the correction
    normally QUOTES the flag it is retiring ("`--target` does not exist"). A parser that
    scanned raw cell text would re-flag the correction as a fresh defect and the gate would be
    unfixable — you would have to choose between an accurate record and a green check.

    >>> extract_invocations("`python scripts/a.py --seed 0`")
    ['python scripts/a.py --seed 0']
    >>> extract_invocations("⚠️ `--target` does not exist in `scripts/a.py`")
    []
    """
    out = []
    for m in INVOCATION_RE.findall(cell):
        m = m.strip()
        # A span that merely NAMES a script ("its flags are ...") is not an invocation.
        # Require it to start with an interpreter, a runner, or the script path itself.
        if re.match(r"^(uv run |python[0-9.]*\s)", m):
            out.append(m)          # explicit interpreter or runner — unambiguous
        elif re.match(r"^scripts/\S+\.py\s+\S", m):
            # A BARE script path counts only when it carries arguments. Prose naming a
            # script ("`--target` does not exist in `scripts/a.py`") is textually identical
            # to a no-argument command, so the two cannot be told apart — and nothing is
            # lost by skipping it, since the only defect this module detects is a flag
            # that does not reach its script, and a command with no flags has none.
            out.append(m)
    return out


def check_row(figure: str, command: str, repo: Path) -> List[CommandProblem]:
    """Resolve one recorded command against the real interface of the script it names."""
    problems: List[CommandProblem] = []
    scripts = SCRIPT_RE.findall(command)
    if not scripts:
        return problems

    flags = {f for f in FLAG_RE.findall(command)} - RUNNER_FLAGS

    for s in scripts:
        iface = script_interface(repo / s)
        if not iface.exists:
            problems.append(CommandProblem(figure, s, "MISSING_SCRIPT", "script does not exist"))
            continue
        if not flags:
            continue
        if not iface.has_parser:
            problems.append(
                CommandProblem(
                    figure,
                    s,
                    "FLAGS_IGNORED",
                    f"script defines no argument parser, so {sorted(flags)} are silently "
                    "ignored — the command SUCCEEDS and may emit a different figure",
                )
            )
            continue
        unknown = sorted(f for f in flags if f not in iface.flags)
        # Only attribute a flag to this script when exactly one script is named; with a
        # chained command a flag may belong to the other one.
        if unknown and len(scripts) == 1:
            problems.append(
                CommandProblem(
                    figure,
                    s,
                    "UNKNOWN_FLAG",
                    f"{unknown} not defined by the script (it defines {sorted(iface.flags)})",
                )
            )
    return problems


def check_reproducibility(path: Path, repo: Optional[Path] = None) -> List[CommandProblem]:
    """Every recorded figure command, resolved against its script."""
    repo = repo or path.parent
    out: List[CommandProblem] = []
    for row in parse_reproducibility_rows(path.read_text()):
        if row.get("unsupported"):
            out.append(CommandProblem(
                row["figure"], "", "UNSUPPORTED_COMMAND",
                "explicit Artifact table requires one backticked script invocation; "
                "library examples and shell chains need separate verification",
            ))
            continue
        out.extend(check_row(row["figure"], row["command"], repo))
    return out

class DegenerateSensitivityError(RuntimeError):
    """Raised when a Sobol table is all zeros — a failed fit shaped like a result."""


def assert_sensitivity_is_not_degenerate(df) -> None:
    """Refuse to accept a Sobol table whose indices are all exactly zero.

    Round 1's arsenazo run wrote one on 2026-02-23: six ingredients x (S1, ST), every value
    0.0, labelled measurement ``OD600`` in a dataset whose only response columns are
    ``Nd_uM_*``. Nothing consumed it and no manifest registered it, so it sat on disk for
    months looking like a legitimate null result (#176).

    Exact zeros across every ingredient cannot arise from real data — a variance
    decomposition returns them only when the surrogate has no variance to decompose. Treat
    it as a failed fit and stop, rather than persisting something a later reader will quote.

    >>> import pandas as pd
    >>> ok = pd.DataFrame({"measurement": ["y"], "ingredient": ["a"], "S1": [0.3], "ST": [0.5]})
    >>> assert_sensitivity_is_not_degenerate(ok)
    >>> bad = pd.DataFrame({"measurement": ["y"], "ingredient": ["a"], "S1": [0.0], "ST": [0.0]})
    >>> assert_sensitivity_is_not_degenerate(bad)
    Traceback (most recent call last):
    ...
    microgrowagents.analysis.figure_commands.DegenerateSensitivityError: ...
    """
    if df is None or len(df) == 0:
        return
    cols = [c for c in ("S1", "ST") if c in df.columns]
    if not cols:
        return
    # "No finite non-zero value" rather than "every value is zero". An all-NaN table is at
    # least as degenerate as an all-zero one — it is what a singular variance decomposition
    # actually returns on several code paths — and NaN == 0 is False, so the stricter-looking
    # equality test silently accepted it (#187).
    import numpy as _np

    values = df[cols].to_numpy(dtype=float, na_value=_np.nan)
    finite = values[_np.isfinite(values)]
    if finite.size and (_np.abs(finite) != 0).any():
        return
    measurements = sorted(set(df.get("measurement", [])))
    raise DegenerateSensitivityError(
        f"Sobol indices are all exactly zero for {measurements or 'the response(s)'} "
        f"({len(df)} rows). That is a failed surrogate fit, not a null result — check that "
        "the measurement name matches a real column in this dataset before writing it."
    )

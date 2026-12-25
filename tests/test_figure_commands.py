"""The gate for the manuscript's figure commands — and proof it can fail.

`REPRODUCIBILITY.md` promises a reader a command per display item. Four were wrong, and the
Figure 3 case is the one that motivated this: the script defines **no argument parser**, so
`--design-version v10` is silently ignored and a hardcoded v6 input is read instead. The
command succeeds. The reader gets the wrong figure and no error.

So the property under test is not "the command parses" but **"a recorded flag actually reaches
the script"**. A gate that only checked for a crash would have passed every one of the four.
"""

from __future__ import annotations

from pathlib import Path

import pytest


from microgrowagents.analysis.figure_commands import (
    check_reproducibility,
    check_row,
    parse_reproducibility_rows,
    script_interface,
)

REPO = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------
# Reading a script's real interface
# --------------------------------------------------------------------------


def _write(tmp_path, name, src):
    p = tmp_path / name
    p.write_text(src)
    return p


def test_parser_and_flags_are_read_from_source(tmp_path):
    p = _write(
        tmp_path,
        "s.py",
        "import argparse\np=argparse.ArgumentParser()\n"
        "p.add_argument('--alpha')\np.add_argument('--beta')\n",
    )
    i = script_interface(p)
    assert i.exists and i.has_parser
    assert i.flags == frozenset({"--alpha", "--beta"})


def test_a_script_with_no_parser_is_recognised(tmp_path):
    """The Figure 2 / Figure 3 shape: constants at module level, no CLI at all."""
    p = _write(tmp_path, "s.py", "INPUT = 'data/x.json'\nprint(INPUT)\n")
    i = script_interface(p)
    assert i.exists and not i.has_parser and i.flags == frozenset()


def test_hand_rolled_sys_argv_counts_as_a_parser(tmp_path):
    """Otherwise a script handling args manually is flagged as ignoring them — a false positive."""
    p = _write(tmp_path, "s.py", "import sys\nif '--x' in sys.argv: pass\n")
    assert script_interface(p).has_parser


def test_missing_script_is_reported_not_crashed(tmp_path):
    probs = check_row("Figure 9", "python scripts/nope.py --x", tmp_path)
    assert [p.kind for p in probs] == ["MISSING_SCRIPT"]


# --------------------------------------------------------------------------
# The two defect shapes
# --------------------------------------------------------------------------


def test_flags_passed_to_a_parserless_script_are_reported(tmp_path):
    """The worst case: the command SUCCEEDS and silently ignores the flag."""
    (tmp_path / "scripts").mkdir()
    _write(tmp_path / "scripts", "fig.py", "INPUT='v6.json'\n")
    probs = check_row("Figure 3", "python scripts/fig.py --design-version v10", tmp_path)
    assert [p.kind for p in probs] == ["FLAGS_IGNORED"]
    assert "--design-version" in probs[0].detail


def test_unknown_flag_on_a_real_parser_is_reported(tmp_path):
    (tmp_path / "scripts").mkdir()
    _write(
        tmp_path / "scripts",
        "fig.py",
        "import argparse\np=argparse.ArgumentParser()\np.add_argument('--row')\n",
    )
    probs = check_row("Figure 4", "python scripts/fig.py --target pqq", tmp_path)
    assert [p.kind for p in probs] == ["UNKNOWN_FLAG"]
    assert "--target" in probs[0].detail


def test_a_correct_command_produces_no_problem(tmp_path):
    """Without this, a gate that always reports something would pass every test above."""
    (tmp_path / "scripts").mkdir()
    _write(
        tmp_path / "scripts",
        "fig.py",
        "import argparse\np=argparse.ArgumentParser()\np.add_argument('--seed')\n",
    )
    assert check_row("Figure 8", "python scripts/fig.py --seed 0", tmp_path) == []


def test_a_parserless_script_with_no_flags_is_fine(tmp_path):
    """Figure 1's shape — no parser, no flags recorded. Correct, and must not be flagged."""
    (tmp_path / "scripts").mkdir()
    _write(tmp_path / "scripts", "fig.py", "print('x')\n")
    assert check_row("Figure 1", "python scripts/fig.py", tmp_path) == []


def test_chained_commands_do_not_misattribute_flags(tmp_path):
    """Figure 6 chains two scripts; a flag may belong to either, so neither is accused."""
    (tmp_path / "scripts").mkdir()
    for n in ("a.py", "b.py"):
        _write(
            tmp_path / "scripts",
            n,
            "import argparse\np=argparse.ArgumentParser()\np.add_argument('--only-a')\n",
        )
    probs = check_row("Figure 6", "python scripts/a.py --only-a && python scripts/b.py", tmp_path)
    assert [p.kind for p in probs] == []


# --------------------------------------------------------------------------
# Parsing the real document
# --------------------------------------------------------------------------


def test_corrective_prose_is_not_mistaken_for_a_command():
    """Without this the gate is unfixable, and that is not hyperbole.

    Correcting a broken command means QUOTING the flag being retired — "`--target` does not
    exist". A parser reading raw cell text re-flags that as a fresh defect, so the only way to
    green the gate would be to delete the explanation. The check must therefore recognise a
    command by its SHAPE (a backticked invocation) rather than by the presence of a flag.
    """
    from microgrowagents.analysis.figure_commands import extract_invocations

    assert extract_invocations("`python scripts/a.py --seed 0`") == ["python scripts/a.py --seed 0"]
    assert extract_invocations("⚠️ `--target` does not exist in `scripts/a.py`") == []
    assert extract_invocations("its flags are `--keep-t1`, `--output-base`") == []
    assert extract_invocations("`uv run python scripts/b.py --x 1`") == [
        "uv run python scripts/b.py --x 1"
    ]


def test_a_retired_flag_quoted_in_prose_does_not_reopen_the_finding(tmp_path):
    """End-to-end form of the above, against a parserless script."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "fig.py").write_text("INPUT='v6.json'\n")
    doc = (
        "| ID | Command |\n|---|---|\n"
        "| Figure 3 | ⚠️ `--design-version` did not exist; the real command is "
        "`python scripts/fig.py` |\n"
    )
    rows = parse_reproducibility_rows(doc)
    assert rows and rows[0]["command"] == "python scripts/fig.py"
    assert check_row(rows[0]["figure"], rows[0]["command"], tmp_path) == []


@pytest.mark.parametrize(
    ("header", "identity"),
    [("Artifact", "growth-auc-primary"), ("ID", "Figure 7")],
)
@pytest.mark.parametrize(
    ("script", "arguments", "expected"),
    [("plot.py", "--output-dir fresh", []),
     ("plot.py", "--unrecognized", ["UNKNOWN_FLAG"]),
     ("absent.py", "", ["MISSING_SCRIPT"])],
)
def test_artifact_and_legacy_tables_reach_command_validation(
    tmp_path, header, identity, script, arguments, expected
):
    """Changing the display ID must not turn a broken reproduction command green."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "plot.py").write_text(
        "import argparse\np = argparse.ArgumentParser()\np.add_argument('--output-dir')\n"
    )
    doc = tmp_path / "REPRODUCIBILITY.md"
    doc.write_text(
        f"| {header} | Inputs | Command |\n|---|---|---|\n"
        f"| {identity} | retained.csv | `uv run python scripts/{script} {arguments}` |\n"
    )
    rows = parse_reproducibility_rows(doc.read_text())
    assert len(rows) == 1
    assert rows[0]["figure"] == identity
    assert [problem.kind for problem in check_reproducibility(doc, tmp_path)] == expected


def test_artifact_table_scope_ends_before_unrelated_table():
    """A source-path example in an unrelated table is not a reproduction entry."""
    text = (
        "| Artifact | Command |\n|---|---|\n"
        "| growth-auc-primary | `python scripts/plot.py --output-dir fresh` |\n\n"
        "## Notes\n\n| Topic | Example |\n|---|---|\n"
        "| unsupported example | `python scripts/absent.py --invalid` |\n"
    )
    rows = parse_reproducibility_rows(text)
    assert [row["figure"] for row in rows] == ["growth-auc-primary"]


@pytest.mark.parametrize(
    "command",
    [
        '`uv run python -c "print(1)"`', '`bash retained_recipe.sh`', '',
        '`python -c "scripts/plot.py"`', '`python scripts/plot.py && bash retained_recipe.sh`',
    ],
)
def test_explicit_artifact_table_refuses_unsupported_command(tmp_path, command):
    """An explicit reproduction entry cannot disappear from the gate."""
    doc = tmp_path / "REPRODUCIBILITY.md"
    doc.write_text(
        "| Artifact | Inputs | Command |\n|---|---|---|\n"
        f"| library-example | retained.csv | {command} |\n"
    )
    problems = check_reproducibility(doc, tmp_path)
    assert [(p.figure, p.kind) for p in problems] == [
        ("library-example", "UNSUPPORTED_COMMAND")
    ]


def test_artifact_table_input_cell_cannot_mask_unsupported_command(tmp_path):
    """Only the declared command column supplies an explicit artifact invocation."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "existing.py").write_text("pass\n")
    doc = tmp_path / "REPRODUCIBILITY.md"
    doc.write_text(
        "| Artifact | Inputs | Command |\n|---|---|---|\n"
        '| library-example | `python scripts/existing.py` | `python -c "print(1)"` |\n'
    )
    problems = check_reproducibility(doc, tmp_path)
    assert [p.kind for p in problems] == ["UNSUPPORTED_COMMAND"]


def test_rows_are_pulled_from_the_real_table():
    rows = parse_reproducibility_rows((REPO / "REPRODUCIBILITY.md").read_text())
    figs = {r["figure"] for r in rows}
    expected = {
        "architecture-concept", "architecture-detailed", "delivered-v10-coverage",
        "growth-auc-primary", "screen-kinetics-590", "response-surfaces-590",
        "held-out-benchmark-590", "held-out-benchmark-590-uncertainty", "det-md-chemical-identity", "validation-robust-peak",
        "matched-culture-pareto-recalculation", "planned-v10-coverage",
        "held-out-benchmark-740", "pqq-provenance-heatmap", "dbtl-summary",
        "retained-prediction-error-supplement", "art-590-prediction-errors", "gp-calibration",
        "round2-screen-own-plate-590", "pqq-evidence-provenance",
    }
    assert figs == expected, f"artifact table coverage changed: {sorted(figs ^ expected)}"
    assert len(rows) == len(expected), "artifact identities must be unique"
    by_artifact = {row["figure"]: row["command"] for row in rows}
    assert "regenerate_v10_scatterplot_matrix.py" in by_artifact["delivered-v10-coverage"]
    assert "analyze_growth_auc_primary.py" in by_artifact["growth-auc-primary"]
    assert "analyze_round2_48well_validation.py" in by_artifact["validation-robust-peak"]
    assert "plot_gp_calibration.py" in by_artifact["gp-calibration"]


def test_the_repository_has_no_unrunnable_figure_commands():
    """The production assertion. Every recorded command must reach its script."""
    problems = check_reproducibility(REPO / "REPRODUCIBILITY.md", REPO)
    assert not problems, "recorded figure commands that cannot work:\n" + "\n".join(
        "  " + p.render() for p in problems
    )

# --------------------------------------------------------------------------
# Degenerate sensitivity tables (#176)
# --------------------------------------------------------------------------


def test_an_all_zero_sobol_table_is_rejected():
    """The round-1 arsenazo artifact's exact shape: 6 ingredients, every index 0.0."""
    import pandas as pd

    from microgrowagents.analysis.figure_commands import (
        DegenerateSensitivityError,
        assert_sensitivity_is_not_degenerate,
    )

    df = pd.DataFrame({
        "measurement": ["OD600"] * 6,
        "ingredient": [f"ing{i}" for i in range(6)],
        "S1": [0.0] * 6,
        "ST": [0.0] * 6,
    })
    with pytest.raises(DegenerateSensitivityError, match="all exactly zero"):
        assert_sensitivity_is_not_degenerate(df)


def test_a_real_sobol_table_passes():
    """Mirror — otherwise the guard could reject everything and still pass the test above."""
    import pandas as pd

    from microgrowagents.analysis.figure_commands import assert_sensitivity_is_not_degenerate

    df = pd.DataFrame({
        "measurement": ["y"] * 3, "ingredient": list("abc"),
        "S1": [0.0, 0.0, 0.48], "ST": [0.0, 0.0, 0.65],
    })
    assert_sensitivity_is_not_degenerate(df)  # one non-zero is enough to be a real result


def test_the_known_degenerate_artifact_is_registered_but_marked_as_never_executed():
    """Re-scoped 2026-08-20 (#585) — the artifact's consumption is no longer the thing to
    guard against.

    #176 originally documented this all-zero file as an unregistered, unconsumed orphan.
    #577's audit found act:r1_v14_recommendation genuinely, verifiably replays a real
    2026-02-23 run that read it — that is accurate provenance, not a defect, and the
    original "still unregistered" assertion is deliberately now false. What matters is
    that the manifest's own narrative stays honest about what happened next: the automated
    output this file drove was correctly never executed
    (repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md #2.8; ent:r1_v14_proposed_ranges and
    ent:r1_v15_ranges carry the design that was actually used instead). If a future edit
    lets that "never executed" narrative silently drop, this is the test that should catch it.
    """
    art = (REPO / "outputs/plate_designs_v10_maxprooptblock_long__results_asezuran"
                  "_experimental_analysis_absolute/optimization/sensitivity_sobol_absolute.csv")
    if not art.exists():
        pytest.skip("local-only outputs/ absent")

    p = REPO / "data/provenance/round1_manifest.yaml"
    if not p.exists():
        pytest.skip("local-only data/provenance/ absent")
    text = p.read_text()
    assert "asezuran_experimental_analysis_absolute/optimization" in text, (
        "act:r1_v14_recommendation's replay command should still name this directory — "
        "it is accurate, verified provenance for what the 2026-02-23 run actually read"
    )
    assert "never executed" in text, (
        "the manifest must keep stating plainly that this automated output was never "
        "executed (#585) — otherwise a reader sees only a verified, DETERMINISTIC replay "
        "and has no signal that its Sobol input was degenerate and its output discarded"
    )

def test_every_form_that_actually_runs_a_script_is_recognised():
    """#186 — a gate that SKIPS a row cannot fail on it, which is the defect this exists for.

    `uv run scripts/x.py` runs a script without an explicit interpreter and is a legitimate
    form. It used to yield nothing, so such a row was neither passed nor failed — it was
    invisible, inheriting exactly the Figure 3 failure mode.
    """
    from microgrowagents.analysis.figure_commands import extract_invocations as e

    assert e("`uv run scripts/a.py --x`") == ["uv run scripts/a.py --x"]
    assert e("`scripts/a.py --x`") == ["scripts/a.py --x"]
    assert e("`python scripts/a.py`") == ["python scripts/a.py"]
    assert e("`uv run python scripts/b.py --seed 0`") == ["uv run python scripts/b.py --seed 0"]


def test_a_bare_script_named_in_prose_is_still_not_a_command():
    """The tension #186's fix creates, and why the resolution is safe.

    A bare `scripts/a.py` in prose is textually IDENTICAL to a no-argument command, so the
    two cannot be distinguished. Requiring arguments for the bare form loses nothing: the
    only defect detected here is a flag failing to reach its script, and a command with no
    flags has none.
    """
    from microgrowagents.analysis.figure_commands import extract_invocations as e

    assert e("⚠️ `--target` does not exist in `scripts/a.py`") == []
    assert e("its flags are `--keep-t1`, `--output-base`") == []


def test_an_all_nan_sobol_table_is_rejected():
    """#187 — NaN is at least as degenerate as zero, and `NaN == 0` is False.

    The first guard tested "every value equals zero", which an all-NaN table passes. That is
    the shape a singular variance decomposition actually returns on several code paths, and
    unlike zeros it propagates or crashes downstream rather than merely misleading.
    """
    import numpy as np
    import pandas as pd

    from microgrowagents.analysis.figure_commands import (
        DegenerateSensitivityError,
        assert_sensitivity_is_not_degenerate,
    )

    for label, s1, st in (
        ("all NaN", [np.nan, np.nan], [np.nan, np.nan]),
        ("NaN and zero mixed", [np.nan, 0.0], [0.0, np.nan]),
    ):
        df = pd.DataFrame({"measurement": ["y"] * 2, "ingredient": list("ab"),
                           "S1": s1, "ST": st})
        with pytest.raises(DegenerateSensitivityError):
            assert_sensitivity_is_not_degenerate(df)


def test_one_real_index_is_enough_to_be_a_result():
    """Mirror — the guard must not reject a table that merely contains zeros."""
    import numpy as np
    import pandas as pd

    from microgrowagents.analysis.figure_commands import assert_sensitivity_is_not_degenerate

    df = pd.DataFrame({"measurement": ["y"] * 2, "ingredient": list("ab"),
                       "S1": [0.0, 0.48], "ST": [np.nan, 0.65]})
    assert_sensitivity_is_not_degenerate(df)

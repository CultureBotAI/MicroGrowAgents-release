"""#279/#370: the v16 osmolarity constraint model, pinned structurally.

Two defects, found in sequence. #279: the VARIABLE Nd3+ factor (idx 5, 0-30 uM)
was omitted from the constraint sum. #370 (the #368 review, computing every row
of the frozen design): the fixed-component budget was STALE — #277 swapped
fixed-NdCl3 for fixed-CoCl2 in the itemization and left 31.7/768.3 untouched,
a 0.212 mOsm over-allocation that caused ~95% of the frozen design's measured
800.168 max; Nd contributed 0.009.

The dicts are extracted via AST, not regex-over-source: the first version of
these tests sliced a source block that swallowed a trailing comment mentioning
the same tokens, so deleting the Nd term from the dicts while leaving a TODO
comment kept them green (#371, demonstrated by mutation).
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATOR = REPO_ROOT / "scripts" / "generate_v16_maxpro_design_long.py"


def _osm_constraint_kwargs() -> dict:
    """The literal kwargs of the OsmolarityConstraint(...) call, via AST."""
    tree = ast.parse(GENERATOR.read_text())
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and getattr(node.func, "id", getattr(node.func, "attr", None))
                == "OsmolarityConstraint"):
            return {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords}
    raise AssertionError("no OsmolarityConstraint(...) call found in the generator")


def test_the_constraint_maps_the_variable_nd_factor() -> None:
    kwargs = _osm_constraint_kwargs()
    assert kwargs["factor_map"].get("Nd3+") == 5, (
        "#279: factor_map must include the variable Nd3+ term at idx 5"
    )


def test_the_constraint_weights_nd_as_four_osmotic_species() -> None:
    """NdCl3 dissociates to Nd3+ + 3 Cl-: multiplier 4, in the mM factor units."""
    kwargs = _osm_constraint_kwargs()
    assert kwargs["multipliers"].get("Nd3+") == 4, (
        "#279: multipliers must weight Nd3+ as 4 osmotically active species"
    )


def test_the_variable_budget_accounts_for_the_true_fixed_components() -> None:
    """#370: 800 minus the CURRENT fixed itemization (31.912), not the stale 31.7.

    With 768.3 a future regeneration could reach 800.21 mOsm even WITH the Nd
    term — the '<=800 strictly' promise held only with the corrected budget.
    """
    kwargs = _osm_constraint_kwargs()
    fixed = 30.0 + 1.5 + 0.137 + 0.225 + 0.05  # PIPES, MgCl2, citrate, CoCl2, trace
    assert abs(kwargs["max_osmolarity"] - (800 - fixed)) < 0.005, (
        f"max_osmolarity {kwargs['max_osmolarity']} must equal 800 - {fixed:.3f}"
    )


def test_a_candidate_over_the_budget_is_rejected_behaviorally() -> None:
    """The constraint as CONFIGURED must reject an over-budget candidate where
    the overage comes entirely from the Nd term — the #279 blind spot."""
    import numpy as np

    from microgrowagents.utils.design_constraints import OsmolarityConstraint

    kwargs = _osm_constraint_kwargs()
    constraint = OsmolarityConstraint(**kwargs)
    budget = kwargs["max_osmolarity"]
    # Macro factors sum to just under the budget; max Nd (0.030 mM x 4) pushes over.
    base = (budget - 0.05) / 3.0
    over = np.array([[base, 0.0, 0.0, 0.0, 0.0, 0.030]])
    under = np.array([[base, 0.0, 0.0, 0.0, 0.0, 0.0]])
    assert not constraint.evaluate(over)[0], "max-Nd overage must be rejected"
    assert constraint.evaluate(under)[0], "the same candidate without Nd fits"

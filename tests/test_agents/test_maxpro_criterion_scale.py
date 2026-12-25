"""MaxProOptBlockAgent's criterion scale (#1924).

The agent used to optimise MaxPro on each factor's native units, where the criterion's fixed
epsilon (1e-6) swamps any factor whose range is small: the spacing of a 0-0.005 mM factor barely
entered it. ``criterion_scale="unit"`` scales each factor to [0, 1] by its bounds first, as
``microgrowagents design`` does, and returns the chosen pool rows in native units. The default,
``"raw"``, keeps the old behaviour byte for byte, so the archived generators still reproduce.
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
import pytest

from microgrowagents.agents.maxpro_optblock_agent import MaxProOptBlockAgent
from microgrowagents.utils.maxpro_optblock import MaxProCriterion

#: Three factors whose ranges differ by six orders of magnitude, as mM methanol, NH4 and PQQ do.
FACTORS = [
    {"name": "wide", "min": 15.0, "max": 500.0},
    {"name": "middle", "min": 0.5, "max": 100.0},
    {"name": "narrow", "min": 0.0, "max": 0.005},
]
#: The unchanged agent's output (origin/main 32ff0854), from scripts/adhoc/pin_maxpro_raw_default_20261204.py.
RAW_PINS = {
    "generate": ("a6b82cc4f279e68b1b6e132e034fc81e5143cb0e174ebff1d8b4f0a2aef2eab6", 0.31318260185427904),
    "blocked": ("422c24694f14901cc7aeffa07d5229883d40792850a94f4bfa5aa1c5181ec60e", 0.8212714584113929),
}
QUERIES = {"generate": "generate design", "blocked": "optimize blocked"}


def run(kind: str, *, factors: list[dict[str, Any]] = FACTORS, **kwargs: Any) -> dict[str, Any]:
    extra: dict[str, Any] = {"block_sizes": [6, 6]} if kind == "blocked" else {}
    result = MaxProOptBlockAgent().run(QUERIES[kind], n_samples=12, factors=factors, seed=7,
                                       max_iterations=20, **extra, **kwargs)
    assert result["success"], result.get("error")
    return result


def design(result: dict[str, Any]) -> np.ndarray:
    return np.ascontiguousarray(result["data"]["design"].to_numpy(dtype=np.float64))


def unit(values: np.ndarray, factors: list[dict[str, Any]] = FACTORS) -> np.ndarray:
    lower = np.array([f["min"] for f in factors], float)
    span = np.array([f["max"] - f["min"] for f in factors], float)
    return (values - lower) / span


@pytest.mark.parametrize("kind", ["generate", "blocked"])
@pytest.mark.parametrize("explicit", [False, True])
def test_the_raw_default_keeps_its_bytes(kind: str, explicit: bool) -> None:
    scale: dict[str, Any] = {"criterion_scale": "raw"} if explicit else {}
    result = run(kind, **scale)
    digest, criterion = RAW_PINS[kind]
    assert hashlib.sha256(design(result).tobytes()).hexdigest() == digest
    assert result["data"]["maxpro_criterion"] == criterion
    assert result["data"]["criterion_scale"] == "raw"


@pytest.mark.parametrize("kind", ["generate", "blocked"])
def test_unit_scale_returns_pool_rows_in_native_units_and_the_criterion_on_the_unit_scale(kind: str) -> None:
    result = run(kind, criterion_scale="unit")
    chosen = design(result)
    lower = np.array([f["min"] for f in FACTORS])
    upper = np.array([f["max"] for f in FACTORS])
    assert ((chosen >= lower) & (chosen <= upper)).all()
    assert len({row.tobytes() for row in chosen}) == len(chosen)
    assert result["data"]["criterion_scale"] == "unit"
    assert result["data"]["maxpro_criterion"] == pytest.approx(MaxProCriterion().calculate(unit(chosen)), rel=1e-12)
    if kind == "blocked":
        pool = result["data"]["candidates"].to_numpy(dtype=np.float64)
        assert all((pool == row).all(axis=1).any() for row in chosen)  # exact pool rows, no round trip


def test_unit_scale_spreads_the_narrow_factor_that_raw_units_ignore() -> None:
    """On the unit scale, the unit-scale design beats the raw-unit one, and its narrow factor is spread wider."""
    raw, scaled = design(run("generate")), design(run("generate", criterion_scale="unit"))
    criterion = MaxProCriterion()
    assert criterion.calculate(unit(scaled)) < criterion.calculate(unit(raw))
    smallest_gap = [float(np.diff(np.sort(unit(d)[:, 2])).min()) for d in (raw, scaled)]
    assert smallest_gap[1] > smallest_gap[0]


def test_unit_scale_does_not_depend_on_the_units() -> None:
    """The narrow factor in µM instead of mM gives the same media, 1000 times larger in that column."""
    micromolar = [*FACTORS[:2], {"name": "narrow", "min": 0.0, "max": 5.0}]
    in_mm, in_um = design(run("generate", criterion_scale="unit")), design(
        run("generate", factors=micromolar, criterion_scale="unit"))
    np.testing.assert_allclose(in_um[:, 2], in_mm[:, 2] * 1000, rtol=1e-9)
    np.testing.assert_allclose(in_um[:, :2], in_mm[:, :2], rtol=1e-12)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"criterion_scale": "log"}, "criterion_scale"),
        ({"criterion_scale": "unit", "factors": [*FACTORS[:2], {"name": "flat", "min": 1.0, "max": 1.0}]},
         "above its min"),
    ],
)
def test_a_bad_scale_or_a_flat_factor_is_refused(kwargs: dict[str, Any], message: str) -> None:
    arguments: dict[str, Any] = {"n_samples": 12, "factors": FACTORS, "seed": 7, "max_iterations": 5, **kwargs}
    result = MaxProOptBlockAgent().run("generate design", **arguments)
    assert result["success"] is False
    assert message in result["error"]


def test_evaluation_on_the_unit_scale_uses_the_factor_bounds() -> None:
    agent = MaxProOptBlockAgent()
    chosen = run("generate", criterion_scale="unit")["data"]["design"]
    raw = agent.run("evaluate design", design=chosen)
    scaled = agent.run("evaluate design", design=chosen[["narrow", "wide", "middle"]], factors=FACTORS,
                       criterion_scale="unit")
    assert raw["data"]["criterion_scale"] == "raw"
    assert raw["data"]["maxpro_criterion"] == MaxProCriterion().calculate(chosen.to_numpy(dtype=np.float64))
    assert scaled["data"]["criterion_scale"] == "unit"
    assert scaled["data"]["maxpro_criterion"] == pytest.approx(
        MaxProCriterion().calculate(unit(chosen.to_numpy(dtype=np.float64))), rel=1e-12)
    unscaled = agent.run("evaluate design", design=chosen, criterion_scale="unit")
    assert unscaled["success"] is False and "factors" in unscaled["error"]


def test_the_skill_makes_new_designs_on_the_unit_scale_and_records_it(tmp_path: Any) -> None:
    """The /design-maxpro-optblock skill, which new projects use, defaults to "unit" and can still ask for "raw"."""
    import json

    from microgrowagents.skills.simple import DesignMaxProOptBlockSkill

    def agent(scale: str) -> np.ndarray:  # the agent on the skill's own arguments
        return design(MaxProOptBlockAgent().run("generate design", n_samples=12, factors=FACTORS, seed=7,
                                                include_formulations=True, criterion_scale=scale))

    skill = DesignMaxProOptBlockSkill()
    default = skill.execute(n_samples=12, factors_json=json.dumps(FACTORS), seed=7, output_dir=str(tmp_path))
    assert default["success"], default.get("error")
    assert default["data"]["criterion_scale"] == "unit"
    assert (design(default) == agent("unit")).all()
    assert json.loads((tmp_path / "quality_metrics.json").read_text())["criterion_scale"] == "unit"
    legacy = skill.execute(n_samples=12, factors_json=json.dumps(FACTORS), seed=7, criterion_scale="raw")
    assert legacy["data"]["criterion_scale"] == "raw"
    assert (design(legacy) == agent("raw")).all()


def test_the_generator_template_sends_a_routed_query_and_only_arguments_the_agent_takes() -> None:
    """#1928: the template's query failed to route and its multiplier was misnamed; new designs use "unit"."""
    import inspect

    from scripts.TEMPLATE_generate_vXX_maxpro_design_long import agent_request

    query, request = agent_request(FACTORS, None)
    accepted = set(inspect.signature(MaxProOptBlockAgent._generate_design).parameters) - {"self", "kwargs"}
    assert set(request) <= accepted, set(request) - accepted
    assert request["criterion_scale"] == "unit"
    small = {**request, "n_samples": 4, "n_replicates": 1, "max_iterations": 2, "include_lab_outputs": False}
    result = MaxProOptBlockAgent().run(query, **small)
    assert result["success"], result.get("error")
    assert result["data"]["criterion_scale"] == "unit"

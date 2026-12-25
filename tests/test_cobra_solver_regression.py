"""Analytical FBA, SBML, and third-party inventory contracts across the cobra/optlang update (#981)."""

import csv
import math
from pathlib import Path
import tomllib
from types import SimpleNamespace

import pytest
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name


def test_metabolic_install_excludes_unsafe_disk_cache():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text())
    for extra in ("metabolic", "full"):
        requirement = next(
            Requirement(value)
            for value in project["project"]["optional-dependencies"][extra]
            if Requirement(value).name == "cobra"
        )
        assert "0.30.0" not in requirement.specifier
        assert "0.32.1" in requirement.specifier
    lock = tomllib.loads((root / "uv.lock").read_text())
    assert "diskcache" not in {package["name"] for package in lock["package"]}


def test_third_party_dependency_inventory_matches_pyproject():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text())
    tsv_path = root / "mga_third_party_dependencies.tsv"

    with tsv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        assert reader.fieldnames == [
            "name",
            "version",
            "usage",
            "modified",
            "developer_licensor",
            "license_type",
            "repository_url",
        ]
        rows = list(reader)

    inventory_by_name = {}
    for row in rows:
        assert all(row.get(col) and row[col].strip() for col in reader.fieldnames), (
            f"Incomplete row in mga_third_party_dependencies.tsv: {row}"
        )
        assert "verify upstream" not in row["license_type"].lower(), (
            f"Unverified license placeholder for {row['name']}: {row['license_type']}"
        )
        assert row["repository_url"].startswith("https://"), (
            f"Invalid repository URL for {row['name']}: {row['repository_url']}"
        )
        key = canonicalize_name(row["name"])
        assert key not in inventory_by_name, f"Duplicate dependency row for {row['name']}"
        inventory_by_name[key] = row

    pyproject_reqs = list(project["project"]["dependencies"])
    for extra_reqs in project["project"]["optional-dependencies"].values():
        pyproject_reqs.extend(extra_reqs)

    pyproject_by_name = {}
    for raw_req in pyproject_reqs:
        req = Requirement(raw_req)
        key = canonicalize_name(req.name)
        pyproject_by_name[key] = req
        assert key in inventory_by_name, (
            f"Runtime/optional dependency {req.name!r} from pyproject.toml is missing from "
            "mga_third_party_dependencies.tsv"
        )
        tsv_spec = SpecifierSet(inventory_by_name[key]["version"])
        assert tsv_spec == req.specifier, (
            f"Version specifier mismatch for {req.name}: "
            f"pyproject.toml has {req.specifier!s}, TSV has {tsv_spec!s}"
        )

    assert canonicalize_name("click") in pyproject_by_name, (
        "click is imported directly by microgrowagents.cli and must be in [project.dependencies]"
    )

    dev_reqs_by_name = {
        canonicalize_name(Requirement(item).name): Requirement(item)
        for item in project["dependency-groups"]["dev"]
        if isinstance(item, str)
    }
    # rapidfuzz ships as thefuzz's compiled dependency, so its notice row stays (#1501).
    documented_transitive_in_tsv = {canonicalize_name("typer"), canonicalize_name("rapidfuzz")}
    for key, row in inventory_by_name.items():
        if key in pyproject_by_name:
            continue
        if key in dev_reqs_by_name:
            assert SpecifierSet(row["version"]) == dev_reqs_by_name[key].specifier
            continue
        assert key in documented_transitive_in_tsv, (
            f"Inventory row {row['name']!r} is missing from pyproject.toml"
        )

    assert inventory_by_name[canonicalize_name("gemsembler")]["license_type"] == "MIT"
    assert (
        inventory_by_name[canonicalize_name("gemsembler")]["repository_url"]
        == "https://git.embl.de/grp-zimmermann-kogadeeva/GEMsembler"
    )
    assert inventory_by_name[canonicalize_name("thefuzz")]["license_type"] == "MIT"
    assert inventory_by_name[canonicalize_name("rapidfuzz")]["license_type"] == "MIT"
    for gpl_pkg in ("fuzzywuzzy", "python-levenshtein", "levenshtein"):
        assert canonicalize_name(gpl_pkg) not in inventory_by_name
    for row in rows:
        lic = row["license_type"]
        assert "AGPL" not in lic
        if "GPL" in lic and "LGPL" not in lic:
            assert "GCC Runtime Library Exception" in lic and row["modified"] == "unmodified", (
                f"Disallowed viral GPL dependency in inventory: {row['name']} ({lic})"
            )

    lock = tomllib.loads((root / "uv.lock").read_text())
    locked_names = {canonicalize_name(package["name"]) for package in lock["package"]}
    for key, row in inventory_by_name.items():
        assert key in locked_names, f"Inventory dependency {row['name']!r} missing from uv.lock"
    assert {"thefuzz", "rapidfuzz"} <= locked_names
    for gpl_pkg in ("fuzzywuzzy", "python-levenshtein", "levenshtein"):
        assert canonicalize_name(gpl_pkg) not in locked_names


@pytest.fixture
def metabolic_model():
    cobra = pytest.importorskip("cobra")
    model = cobra.Model("solver_regression")
    model.solver = "glpk"
    external = cobra.Metabolite("substrate_e", compartment="e")
    internal = cobra.Metabolite("substrate_c", compartment="c")
    exchange = cobra.Reaction("EX_substrate_e", lower_bound=-10, upper_bound=0)
    exchange.add_metabolites({external: -1})
    uptake = cobra.Reaction("uptake", lower_bound=0, upper_bound=1000)
    uptake.add_metabolites({external: -1, internal: 1})
    uptake.gene_reaction_rule = "uptake_gene"
    growth = cobra.Reaction("growth", lower_bound=0, upper_bound=1000)
    growth.add_metabolites({internal: -1})
    model.add_reactions([exchange, uptake, growth])
    model.objective = "growth"
    return model


def test_growth_flux_bounds_and_gene_knockout(metabolic_model):
    model = metabolic_model
    solution = model.optimize()
    assert solution.status == "optimal"
    assert solution.objective_value == pytest.approx(10)
    assert solution.fluxes.to_dict() == pytest.approx(
        {"EX_substrate_e": -10, "uptake": 10, "growth": 10}
    )
    with model:
        model.reactions.EX_substrate_e.lower_bound = -4
        assert model.slim_optimize() == pytest.approx(4)
    with model:
        model.genes.uptake_gene.knock_out()
        assert model.slim_optimize() == pytest.approx(0)
    assert model.slim_optimize() == pytest.approx(10)


def test_infeasible_growth_bound_stays_infeasible(metabolic_model):
    from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

    metabolic_model.reactions.growth.lower_bound = 11
    with pytest.warns(UserWarning, match="infeasible"):
        solution = metabolic_model.optimize()
    assert solution.status == "infeasible"
    assert math.isnan(metabolic_model.slim_optimize())

    agent = GEMsemblerAgent.__new__(GEMsemblerAgent)
    agent.log = lambda *args, **kwargs: None
    with pytest.warns(UserWarning, match="infeasible"):
        fba_res = agent._validate_model_fba(metabolic_model)
    assert fba_res == {"feasible": False, "growth_rate": 0.0}

    nan_optimal_model = SimpleNamespace(
        medium={},
        optimize=lambda: SimpleNamespace(status="optimal", objective_value=float("nan")),
    )
    assert agent._validate_model_fba(nan_optimal_model) == {
        "feasible": False,
        "growth_rate": 0.0,
    }
    baseline_nan_essential = agent._identify_essential_nutrients(
        nan_optimal_model, {"EX_substrate_e": 10.0}
    )
    assert baseline_nan_essential == []
    assert baseline_nan_essential.status == "indeterminate"
    assert baseline_nan_essential.indeterminate == ["EX_substrate_e"]


def test_knockout_nan_or_none_objective_is_indeterminate_not_essential():
    from microgrowagents.agents.gemsembler_agent import GEMsemblerAgent

    agent = GEMsemblerAgent.__new__(GEMsemblerAgent)
    agent.log = lambda *args, **kwargs: None

    solutions = iter(
        [
            SimpleNamespace(status="optimal", objective_value=0.5),
            SimpleNamespace(status="optimal", objective_value=float("nan")),
            SimpleNamespace(status="optimal", objective_value=None),
            SimpleNamespace(status="optimal", objective_value=0.0),
            SimpleNamespace(status="optimal", objective_value=0.45),
        ]
    )

    class _KnockoutModel:
        def __init__(self) -> None:
            self.medium: dict[str, float] = {}

        def __enter__(self) -> "_KnockoutModel":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def optimize(self):
            return next(solutions)

    medium = {
        "EX_nan_e": -10.0,
        "EX_none_e": -10.0,
        "EX_essential_e": -10.0,
        "EX_dispensable_e": -10.0,
    }
    result = agent._identify_essential_nutrients(_KnockoutModel(), medium)

    assert list(result) == ["EX_essential_e"]
    assert "EX_nan_e" not in result
    assert "EX_none_e" not in result
    assert result.status == "indeterminate"
    assert result.indeterminate == ["EX_nan_e", "EX_none_e"]
    assert result.status_by_nutrient == {
        "EX_nan_e": "indeterminate",
        "EX_none_e": "indeterminate",
        "EX_essential_e": "essential",
        "EX_dispensable_e": "non_essential",
    }


def test_sbml_round_trip_preserves_fba_and_gene_rule(metabolic_model, tmp_path):
    from cobra.io import read_sbml_model, write_sbml_model

    sbml = tmp_path / "model.xml"
    write_sbml_model(metabolic_model, str(sbml))
    loaded = read_sbml_model(str(sbml))
    loaded.solver = "glpk"
    assert loaded.slim_optimize() == pytest.approx(10)
    assert loaded.reactions.uptake.gene_reaction_rule == "uptake_gene"
    loaded.genes.uptake_gene.knock_out()
    assert loaded.slim_optimize() == pytest.approx(0)

"""Shared pytest configuration.

Many tests are integration tests that need the DuckDB knowledge base and/or
generated reference data that is *not* in the repo (downloaded from the shared
drive or generated from full data). Those inputs are absent in CI and in fresh
checkouts, so the tests error at setup.

Rather than sprinkle `skipif` across dozens of files, this hook centrally skips
the known data-dependent test modules when their sentinel data file is missing.
Locally (with data present) they run normally; in CI (no data) they skip cleanly.

To gate another module, add a (path-substring, sentinel-file) entry to `_GATES`.
Every `_DB` entry also needs its required tables in `_DATABASE_TABLES`; data
tables must contain rows, while runtime tables need only exist. Download the
prebuilt with `just download`, then inspect it with `just verify-db`. Never
rebuild over an existing database; move its database and WAL aside and keep the
backup outside the download paths. Run data-dependent tests against a disposable
database copy (#1031), and provide required data in CI through a service-account
download step.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import Mock
from types import ModuleType
from typing import Any

# Provenance OFF for the whole suite (#74): the skill call sites run through
# BaseAgent.execute(), so without this every skill test would start REAL
# provenance sessions against each agent's default db_path — the production
# DuckDB (the 2026-08-10 incident class through the front door). Tests that
# exercise the tracker itself construct it explicitly against tmp paths and
# are unaffected; tests may monkeypatch the variable to opt back in.
import os

os.environ.setdefault("MGA_PROVENANCE", "off")

import pytest


@pytest.fixture
def http_transport(monkeypatch):
    """#979: real HTTP responses and caches, with no network beyond the adapter."""
    from io import BytesIO
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.response import HTTPResponse

    routes: dict = {}
    sent: list[str] = []

    def send(adapter, request, **kwargs):
        sent.append(request.url)
        for fragment, outcome in routes.items():
            if fragment not in request.url:
                continue
            if isinstance(outcome, BaseException):
                raise outcome
            status, body = outcome
            response = requests.Response()
            response.request = request
            response.url = request.url or ""
            response.status_code = status
            response.headers["Content-Type"] = "application/json"
            response._content = body
            response.raw = HTTPResponse(body=BytesIO(body), status=status, preload_content=False)
            return response
        raise AssertionError(f"unexpected request: {request.url}")

    monkeypatch.setattr(HTTPAdapter, "send", send)
    return routes, sent


ROOT = Path(__file__).resolve().parent.parent


def pytest_configure(config: pytest.Config) -> None:
    """Enable checkout preservation only in explicitly isolated runs (#1029)."""
    if os.environ.get("MGA_CHECKOUT_WRITE_GUARD") == "1":
        from tests.checkout_write_guard import CheckoutWriteGuard

        config.pluginmanager.register(CheckoutWriteGuard(ROOT), "mga-checkout-write-guard")


# Sentinels for "full data is present".
_DB = "data/processed/microgrow.duckdb"                 # built knowledge base
_KO_GO = "data/references/ko_to_go_map_bakta.yaml"      # generated KO->GO map
_KO_EC = "data/references/ko_to_ec_map.yaml"            # generated KO->EC map
_COFAC = "data/references/cofactors_metals_v1.txt"      # generated cofactor ref
_MPPLUS = "data/designs/MP_plus/MP_plus_v3/baseline_formulation.yaml"  # generated design output
_PDFS = "data/pdfs"                                     # downloaded paper/abstract corpus

# (path substring that identifies the module, sentinel data file it requires)
_GATES: list[tuple[str, str]] = [
    # Database-backed tests, named MODULE BY MODULE (#215).
    #
    # These five directory prefixes used to be gated wholesale:
    #   tests/test_agents/  tests/test_skills/  tests/skills/
    #   tests/integration/  tests/agents/
    # …which skipped all 59 modules beneath them whenever the database was absent — i.e.
    # in CI, always. Measured 2026-08-05 by hiding data/processed/microgrow.duckdb and
    # disabling this hook: 931 tests PASSED and failures appeared in only the 13 modules
    # listed below. So 46 modules were skipped in CI purely for where they live, among
    # them schema review, the skill framework, the parallel executor, LinkML validation
    # and MaxPro design — none of which opens the database.
    #
    # Gate the module, never the directory: "does this module need the database?" can be
    # answered by hiding it and running, which is how this list was produced. "Does this
    # directory need the database?" cannot be answered at all.
    ("tests/test_agents/test_cofactor_media_agent", _DB),
    ("tests/test_agents/test_ingredient_cooccurrence_agent", _DB),
    ("tests/test_agents/test_lanthanide_genes_agent", _DB),
    ("tests/test_agents/test_sensitivity_advanced", _DB),
    ("tests/test_agents/test_sql_agent_hierarchical", _DB),
    ("tests/test_agents/test_transporter_agent", _DB),
    ("tests/test_skills/test_analyze_cooccurrence", _DB),
    ("tests/test_skills/test_analyze_lanthanide_genes", _DB),
    ("tests/test_skills/test_recommend_media_validation", _DB),
    ("tests/test_skills/test_search_mediadive_validation", _DB),
    # The #232 known-broken gate stood here 2026-08-05..08 while the Binder Error it
    # cited was fixed by the KGLoader schema work (PR #369). Removed 2026-08-08 with a
    # CI probe first proving GRAPE_AVAILABLE=True on the runner (run 31243385476), so
    # the module executes in CI; on machines whose ensmallen wheel lacks their arch
    # (e.g. arm64 mac) it still self-skips via its own GRAPE marker, reason inline.
    # Analogy tests use synthetic embeddings; only their default-path case needs
    # the local derived cache and checks that prerequisite itself (#1111).
    ("tests/test_genome_integration", _DB),
    # Generated-reference / design-output tests
    ("tests/scripts/test_generate_ko_to_go_maps", _KO_GO),
    ("tests/scripts/test_generate_ko_to_ec_map", _KO_EC),
    ("tests/scripts/test_validate_enhance_cofactors", _COFAC),
    ("tests/test_mp_plus_v3_validation", _MPPLUS),
    # Resource-only modules: pass locally with data, fail only in the no-data CI
    # runner. Gated on the *specific* resource each needs, so they skip in CI (and
    # any env missing just that resource) rather than requiring the whole DB.
    ("tests/test_services/test_evidence_retrieval", _PDFS),      # PDF corpus + evidence store
    # Previously-broken modules now REPAIRED and ungated (run in CI). Kept here as
    # a record; see docs/CI_LINT_TYPE_DEBT.md:
    #   test_visualize_plate_data       — __plot_prefix__ placeholder bug
    #   test_model_growth_response      — _first column drift
    #   test_kg/test_graph_builder      — fixture schema + dangling edges + filter SQL
    #                                     (graph-building tests self-skip without GRAPE)
    #   test_reconcile_agent*          — placeholders / injected prediction fixtures (#1031)
    #   test_kg_validation_with_evidence — real isolated sources and HTTP transport (#979)
    #   test_media_formulation_agent — real minimal evidence fixtures (#1062)
    #   test_media_formulation_agent_validation — mocked dependencies (#1031)
    #   test_analyze_plate_replicates   — use_normalized -> mode API drift
    #   test_analysis_output_validator  — source-id output prefixes
    #   test_database/*                 — duckdb_indexes() catalog + schema precondition
    #   integration/test_mp_plus_v10_audit — checkpoint/report API fixtures (#985)
    #   test_evidence_extraction       — taxonomy/corpus fixtures gate only their consumers
]


# #983: a DuckDB file can exist without containing any loaded tables.
_GENOME_TABLES = ("genome_metadata", "genome_annotations")
_INGREDIENT_TABLES = ("ingredients", "media_ingredients")
_MEDIA_TABLES = ("media",) + _INGREDIENT_TABLES
_KG_TABLES = ("kg_nodes", "kg_edges")
# Keep tables used by optional integration reads as well as required queries:
# a fallback-only pass does not prove the intended data-backed path ran (#1031 F5).
_DATABASE_TABLES: dict[str, tuple[str, ...]] = {
    "tests/test_agents/test_cofactor_media_agent": _GENOME_TABLES,
    "tests/test_agents/test_ingredient_cooccurrence_agent": _INGREDIENT_TABLES + _KG_TABLES,
    "tests/test_agents/test_lanthanide_genes_agent": _GENOME_TABLES,
    "tests/test_agents/test_sensitivity_advanced": _MEDIA_TABLES,
    "tests/test_agents/test_sql_agent_hierarchical": _MEDIA_TABLES + _KG_TABLES,
    "tests/test_agents/test_transporter_agent": ("genome_annotations",),
    "tests/test_skills/test_analyze_cooccurrence": _INGREDIENT_TABLES + _KG_TABLES,
    "tests/test_skills/test_analyze_lanthanide_genes": _GENOME_TABLES,
    "tests/test_skills/test_recommend_media_validation": (
        *_KG_TABLES, "mediadive_media", "genome_metadata",
    ),
    "tests/test_skills/test_search_mediadive_validation": ("mediadive_media",),
    "tests/test_genome_integration": _GENOME_TABLES,
}


# Runtime state is legitimately empty before the first agent session.
_PRESENCE_ONLY_TABLES = frozenset({"provenance_sessions"})


def database_skip_reason(path: Path, tables: tuple[str, ...]) -> str | None:
    """Describe missing, empty, or unreadable inputs without modifying them."""
    import duckdb

    try:
        if not path.is_file():
            return f"requires database not present in this environment: {path}"
        with duckdb.connect(str(path), read_only=True) as connection:
            present = {
                row[0] for row in connection.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
                ).fetchall()
            }
            missing = sorted(set(tables) - present)
            if missing:
                return f"requires tables missing from {path}: {', '.join(missing)}"
            empty = []
            for table in tables:
                if table in _PRESENCE_ONLY_TABLES:
                    continue
                quoted = table.replace('"', '""')
                if connection.execute(f'SELECT 1 FROM "{quoted}" LIMIT 1').fetchone() is None:
                    empty.append(table)
            if empty:
                return f"requires populated tables; empty in {path}: {', '.join(sorted(empty))}"
    except (duckdb.Error, OSError) as exc:
        return f"database unreadable read-only: {path} ({type(exc).__name__}: {exc})"
    return None


def item_data_skip_reason(
    fspath: str, root: Path, database_reasons: dict[str, str | None] | None = None,
) -> str | None:
    """Return the collection gate for one test path under an explicit root."""
    if database_reasons is None:
        database_reasons = {}
    fspath = fspath.replace("\\", "/")
    for substr, sentinel in _GATES:
        if substr not in fspath:
            continue
        if sentinel == _DB:
            if substr not in _DATABASE_TABLES:
                raise ValueError(f"_DATABASE_TABLES requires an entry for database gate {substr}")
            if substr not in database_reasons:
                database_reasons[substr] = database_skip_reason(
                    root / sentinel, _DATABASE_TABLES[substr]
                )
            reason = database_reasons[substr]
        else:
            reason = (
                f"requires data not present in this environment: {sentinel}"
                if not (root / sentinel).exists() else None
            )
        if reason:
            return reason
    return None


def pytest_collection_modifyitems(config, items):
    database_reasons: dict[str, str | None] = {}
    for item in items:
        reason = item_data_skip_reason(str(item.fspath), ROOT, database_reasons)
        if reason:
            item.add_marker(pytest.mark.skip(reason=reason))


@pytest.fixture
def isolated_working_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep relative default databases, caches, and model paths in a test sandbox."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def isolated_agent_http_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Isolate real nested HTTP caches and close their sessions after the test (#1113)."""
    from microgrowagents.agents.literature_agent import LiteratureAgent
    from microgrowagents.chemistry.api_clients.pubchem_client import PubChemClient

    sessions = []

    def track_sessions(original_init: Callable[..., None]) -> Callable[..., None]:
        def initialize(instance: Any, *args: Any, **kwargs: Any) -> None:
            original_init(instance, *args, **kwargs)
            sessions.append(instance.session)

        return initialize

    # Keep the actual constructor/cache; only retain its session for teardown.
    for client, filename in ((LiteratureAgent, "literature.sqlite"), (PubChemClient, "pubchem.sqlite")):
        monkeypatch.setattr(client, "CACHE_FILE", str(tmp_path / filename))
        monkeypatch.setattr(client, "__init__", track_sessions(client.__init__))
    try:
        yield
    finally:
        for session in reversed(sessions):
            session.close()


@pytest.fixture
def without_blast(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise reconciliation without ambient external executables (#1065)."""
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    monkeypatch.setenv("PATH", str(empty_bin))


@pytest.fixture
def reconcile_subagent_constructors(
    monkeypatch: pytest.MonkeyPatch, without_blast: None,
) -> dict[str, Mock]:
    """Isolate optional constructor boundaries, keeping reconciliation real (#1065)."""
    constructors = {}
    for attribute, module, class_name in (
        ("_genome_agent", "genome_function_agent", "GenomeFunctionAgent"),
        ("_fba_agent", "gemsembler_agent", "GEMsemblerAgent"),
        ("_gapmind_agent", "gapmind_agent", "GapMindAgent"),
        ("_literature_agent", "literature_agent", "LiteratureAgent"),
        ("_sql_agent", "sql_agent", "SQLAgent"),
    ):
        # Unused agents have no prediction methods; each prediction test supplies
        # its own response-bearing agent instead of inheriting a permissive mock.
        constructor = Mock(name=class_name, return_value=object())
        monkeypatch.setattr(f"microgrowagents.agents.{module}.{class_name}", constructor)
        constructors[attribute] = constructor
    return constructors


#: matplotlib's state as it is BEFORE any test module is imported. conftest is imported
#: first, so this is the pristine baseline -- which matters because the pollution below
#: happens at COLLECTION time: ``tests/test_visualization_utils.py`` imports
#: ``scripts/visualization_utils``, which USED TO set Arial at import (fixed in #755 --
#: the style is now scoped per call), before a single test runs. The fixture stays: the
#: next import-time mutation will come from somewhere else.
#: Snapshotting per-test would have faithfully restored the already-polluted state, and did:
#: the glyph failure survived the first version of the fixture for exactly that reason.
_matplotlib: ModuleType | None
_PRISTINE_RCPARAMS: Any
try:  # matplotlib is optional for much of the suite
    import matplotlib as _matplotlib_module

    _matplotlib = _matplotlib_module
    _PRISTINE_RCPARAMS = _matplotlib_module.rcParams.copy()
except Exception:  # pragma: no cover - exercised only where matplotlib is absent
    _matplotlib = None
    _PRISTINE_RCPARAMS = None


#: Left alone deliberately. This fixture's business is figures and fonts; the backend is
#: unrelated global state. Restoring it happens to be harmless -- ``RcParams.copy()``
#: resolves the auto-backend sentinel, so the snapshot holds a concrete name by the time it
#: is written back, and ``matplotlib.use("Agg")`` survives (measured, after #757 was filed
#: on the opposite assumption and closed as invalid). Excluding it states the fixture's
#: scope instead of depending on that resolution detail to stay true.
_BACKEND_KEYS = frozenset({"backend", "interactive"})


@pytest.fixture(autouse=True)
def _isolate_global_matplotlib_state():
    """Return matplotlib's process-global state after every test.

    Two of the four failures this repository carried as "pre-existing, ordering-
    sensitive, passes in isolation" across five PRs were this, and nothing else:

    * ``test_the_module_does_not_render_on_import`` asserts ``get_fignums() == []``
      and got ``[1]`` -- an earlier test had left a figure open, so a test whose whole
      subject is "importing this module must not draw" failed because something else
      drew.
    * ``test_end_to_end_drops_the_no_good_fit_condition_from_the_slope_surface_only``
      died on ``UserWarning: Glyph 8324 (SUBSCRIPT FOUR) missing from font(s) Arial``,
      escalated by ``filterwarnings = error``. Nothing in that test asks for Arial:
      ``scripts/visualization_utils.py`` put Arial first in ``font.sans-serif`` at
      IMPORT time (until #755 scoped it per call), and macOS Arial has no U+2084, so any
      test that imported it changed how every later figure in the process rendered.

    Both are the same defect -- global state surviving a test -- and a failure that only
    appears in the full suite is worse than a red build: it trains people to read the
    tier's failures as noise, which is exactly how four of them went unexamined.

    The baseline is the one captured at conftest import, NOT a per-test snapshot -- see
    the comment on ``_PRISTINE_RCPARAMS`` for why the snapshot version could not work.

    ``backend`` is excluded to keep this fixture's scope explicit, not because restoring
    it breaks anything -- see ``_BACKEND_KEYS``.
    """
    if _matplotlib is None:
        yield
        return
    import matplotlib.pyplot as plt

    try:
        yield
    finally:
        plt.close("all")
        # dict.update, not `rcParams = ...`: rcParams is a live singleton others hold.
        # Restored to the PRISTINE baseline, not to a per-test snapshot, so that
        # collection-time pollution is undone rather than preserved.
        _matplotlib.rcParams.update(
            {k: v for k, v in _PRISTINE_RCPARAMS.items() if k not in _BACKEND_KEYS}
        )

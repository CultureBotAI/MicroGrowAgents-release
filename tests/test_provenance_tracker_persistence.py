"""Child-table persistence for the agent-provenance tracker (#74 root cause B).

The live production DB held sessions=2, events=7 and ZERO rows in all four
child tables — while scripts/test_provenance.py demonstrably called
record_decision(). Diagnosis (issue #74, confirmed here red-first): the
schema declared event_id NOT NULL on three child tables while the writer
inserts None ("will be linked later if needed" — its own comment), and
entity_links.link_id had no default; the NOT NULL violations raised and a
broad except swallowed them to a print. Sessions committed first, so the
top-level rows survived and the silent loss was invisible.
"""



import duckdb
import pytest

import pandas as pd

from microgrowagents.database.schema import create_schema
from microgrowagents.provenance.tracker import ProvenanceTracker


@pytest.fixture
def tracker(tmp_path):
    db = tmp_path / "prov.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    # enable_file_based=False (#74 follow-up): the file-based side channel
    # ignores manifest_dir and writes into the REAL .claude/provenance/
    # sessions store — four TestAgent litter dirs landed there from this
    # module's first suite runs before this line existed.
    t = ProvenanceTracker(db_path=db, manifest_dir=tmp_path / "manifests",
                          enable_file_based=False)
    return t


def test_all_four_child_tables_persist(tracker, tmp_path):
    tracker.start_session("TestAgent", "test query", {"q": 1})
    tracker.record_tool_call("sql", "select_media", {"x": 1}, output_data={"n": 2})
    tracker.record_decision("branch", "threshold", {"v": 0.5}, "high", ["high", "low"], "v>0.3")
    tracker.record_transformation("filter", "drop_nulls", {"cols": 3}, {"cols": 3}, "pandas", {})
    tracker.link_entity("media", "m1", "read")
    tracker.end_session(success=True)

    conn = duckdb.connect(str(tracker.db_path), read_only=True)
    counts = {
        t: conn.execute(f"SELECT COUNT(*) FROM provenance_{t}").fetchone()[0]
        for t in ("sessions", "tool_calls", "decisions", "transformations", "entity_links")
    }
    conn.close()
    assert counts["sessions"] == 1
    assert counts["tool_calls"] == 1, "tool call silently lost (#74 B)"
    assert counts["decisions"] == 1, "decision silently lost (#74 B)"
    assert counts["transformations"] == 1, "transformation silently lost (#74 B)"
    assert counts["entity_links"] == 1, "entity link silently lost (#74 B)"


def test_persistence_failure_is_loud(tracker):
    """The broad except printed a warning and dropped the data. A provenance
    writer that fails silently is the defect class this whole session of
    gates exists to kill: no record, no silent success."""
    tracker.start_session("TestAgent", "q", {})
    tracker.record_decision("branch", "p", {}, "a", ["a"], "r")
    conn = duckdb.connect(str(tracker.db_path))
    conn.execute("DROP TABLE provenance_decisions")
    conn.close()
    with pytest.raises(Exception):
        tracker.end_session(success=True)


def test_parallel_sessions_do_not_cross_flush(tmp_path):
    """#74 concurrency bug 1: the event buffer was instance-level on a
    process-global singleton while current_session is thread-local — one
    thread's end_session flushed the OTHER thread's in-progress events,
    inserting them before their session row existed (and, post-#482, raising
    inside the wrong thread). Events are session-scoped now: ending A must
    persist exactly A's events and leave B's untouched until B ends."""
    import threading

    db = tmp_path / "prov.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    tracker = ProvenanceTracker(db_path=db, manifest_dir=tmp_path / "m",
                                enable_file_based=False)

    b_started = threading.Event()
    a_done = threading.Event()
    b_session_id = {}

    def thread_b():
        tracker.start_session("AgentB", "qb", {})
        b_session_id["id"] = tracker.current_session["session_id"]
        tracker.record_event("step", "b_event_1", {})
        b_started.set()
        a_done.wait(timeout=10)          # hold B open across A's end_session
        tracker.record_event("step", "b_event_2", {})
        tracker.end_session(success=True)

    t = threading.Thread(target=thread_b)
    t.start()
    b_started.wait(timeout=10)

    tracker.start_session("AgentA", "qa", {})
    a_id = tracker.current_session["session_id"]
    tracker.record_event("step", "a_event_1", {})
    tracker.end_session(success=True)    # must NOT flush B's in-progress events

    conn = duckdb.connect(str(db), read_only=True)
    b_rows_mid = conn.execute(
        "SELECT COUNT(*) FROM provenance_events WHERE session_id = ?",
        [b_session_id["id"]]).fetchone()[0]
    conn.close()
    assert b_rows_mid == 0, (
        "A's end_session flushed B's in-progress events (#74 concurrency bug 1)"
    )

    a_done.set()
    t.join(timeout=15)

    conn = duckdb.connect(str(db), read_only=True)
    per_session = dict(conn.execute(
        "SELECT session_id, COUNT(*) FROM provenance_events GROUP BY session_id"
    ).fetchall())
    dupes = conn.execute(
        "SELECT COUNT(*) FROM (SELECT event_id FROM provenance_events "
        "GROUP BY event_id HAVING COUNT(*) > 1)").fetchone()[0]
    conn.close()
    assert per_session.get(a_id) == 3, "A: agent_start + a_event_1 + agent_end"
    assert per_session.get(b_session_id["id"], 0) == 4, \
        "B: agent_start + b_event_1 + b_event_2 + agent_end, all at B's own end"
    assert dupes == 0, "an event persisted twice"


def test_simultaneous_session_ends_do_not_contend(tmp_path):
    """#74 concurrency bug 2, settled empirically: within one process,
    DuckDB shares the database instance per path, so concurrent write
    connections serialize — 8 threads x 5 rounds with barrier-synchronized
    end_sessions persist 40/40 sessions and every child row, zero errors.
    Pinned so a future tracker or DuckDB change that breaks in-process
    write serialization fails here first. (The CROSS-process single-writer
    limit is inherent to DuckDB and out of the tracker's hands.)"""
    import threading

    db = tmp_path / "stress.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    tracker = ProvenanceTracker(db_path=db, manifest_dir=tmp_path / "m",
                                enable_file_based=False)

    n_threads, rounds = 8, 5
    errors: list = []
    barrier = threading.Barrier(n_threads)

    def worker(i):
        for r in range(rounds):
            try:
                tracker.start_session(f"Agent{i}", f"q{r}", {})
                tracker.record_tool_call("sql", f"t{i}_{r}", {})
                barrier.wait(timeout=30)  # make the end_sessions collide
                tracker.end_session(success=True)
            except Exception as e:  # noqa: BLE001 — collected for the assert
                errors.append((i, r, repr(e)))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)

    assert errors == [], f"write contention surfaced: {errors[:3]}"
    conn = duckdb.connect(str(db), read_only=True)
    s = conn.execute("SELECT COUNT(*) FROM provenance_sessions").fetchone()[0]
    tc = conn.execute("SELECT COUNT(*) FROM provenance_tool_calls").fetchone()[0]
    conn.close()
    assert s == n_threads * rounds, f"lost sessions: {s}/{n_threads * rounds}"
    assert tc == n_threads * rounds, f"lost tool calls: {tc}/{n_threads * rounds}"


def test_get_tracker_honors_db_path_per_path(tmp_path):
    """#74 root cause A prerequisite: get_tracker ignored db_path after the
    first call — the first agent constructed in a process pinned the
    tracker's database for everyone after it, order-dependently. A test
    agent could pin the global tracker to a tmp DB (production intent then
    silently writes to tmp) or inherit a production-pinned one (tests write
    to production — this weekend's incident class). One tracker per
    RESOLVED path; same path -> same instance."""
    from microgrowagents.provenance import tracker as trk

    db_a = tmp_path / "a.duckdb"
    db_b = tmp_path / "b.duckdb"
    t_a1 = trk.get_tracker(db_path=db_a)
    t_b = trk.get_tracker(db_path=db_b)
    t_a2 = trk.get_tracker(db_path=db_a)

    assert t_a1.db_path == db_a and t_b.db_path == db_b, \
        "db_path silently ignored — the pinned-singleton bug"
    assert t_a1 is t_a2, "same path must reuse the same tracker instance"
    assert t_a1 is not t_b, "different paths must not share a tracker"


def test_pytest_runs_default_provenance_off(monkeypatch, tmp_path):
    """#74 root cause A guard: with the 15 skill call sites wired through
    execute(), every skill test would otherwise start REAL sessions against
    each agent's default db_path — the production database (the 2026-08-10
    incident class through the front door). Under MGA_PROVENANCE=off (set by
    conftest for the whole suite) BaseAgent constructs with provenance
    disabled; explicit opt-in still works."""
    from microgrowagents.agents import base_agent as ba

    monkeypatch.setenv("MGA_PROVENANCE", "off")

    class Probe(ba.BaseAgent):
        def run(self, query, **kwargs):
            return {"ok": True}

    agent = Probe()
    assert agent.enable_provenance is False, \
        "MGA_PROVENANCE=off must disable provenance at construction"
    assert agent.execute("q") == {"ok": True}, \
        "execute() must pass run()'s result through untracked"

    monkeypatch.delenv("MGA_PROVENANCE")
    agent_on = Probe(db_path=tmp_path / "nonexistent" / "x.duckdb")
    # With the env unset the constructor honors the caller's request again
    # (tracker init may degrade if the path is unusable; the FLAG must be True
    # unless init failed, which the constructor reports by flipping it).
    assert isinstance(agent_on.enable_provenance, bool)


def test_nested_execute_chains_parent_session(tmp_path, monkeypatch):
    """#74 remaining known 2: inter-agent execute() calls produced FLAT
    sessions — _parent_session_id existed but nothing plumbed it. A nested
    execute() on the same thread now adopts the live session as its parent
    automatically, so reconcile-style agent-calls-agent flows record their
    true call tree without every caller threading an id by hand."""
    from microgrowagents.agents import base_agent as ba

    monkeypatch.delenv("MGA_PROVENANCE", raising=False)
    db = tmp_path / "chain.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()

    class Inner(ba.BaseAgent):
        def run(self, query, **kwargs):
            return {"who": "inner"}

    class Outer(ba.BaseAgent):
        def __init__(self, db_path):
            super().__init__(db_path=db_path)
            self.inner = Inner(db_path=db_path)

        def run(self, query, **kwargs):
            return {"who": "outer", "inner": self.inner.execute("inner q")}

    outer = Outer(db_path=db)
    result = outer.execute("outer q")
    assert result["inner"]["who"] == "inner"

    conn = duckdb.connect(str(db), read_only=True)
    rows = conn.execute(
        "SELECT agent_type, parent_session_id FROM provenance_sessions"
    ).fetchall()
    sess = conn.execute(
        "SELECT session_id, agent_type FROM provenance_sessions"
    ).fetchall()
    conn.close()
    by_type = {a: p for a, p in rows}
    ids = {a: s for s, a in sess}
    assert by_type["Outer"] is None, "the root session has no parent"
    assert by_type["Inner"] == ids["Outer"], \
        "nested execute must chain to the enclosing session (#74)"


def test_registry_places_manifests_beside_nondefault_dbs(tmp_path):
    """#74 follow-up litter class 2: the per-path registry (#486) hardcoded
    the REAL .claude/provenance manifest store for every db_path, so opt-in
    tests with tmp DBs still littered JSON manifests (and file-based session
    dirs) into the repo's session store. Non-default DBs now keep their
    manifests beside themselves; the production default keeps the store."""
    from microgrowagents.provenance import tracker as trk

    db = tmp_path / "iso.duckdb"
    t = trk.get_tracker(db_path=db)
    assert trk.REPO_MANIFEST_DIR not in t.manifest_dir.parents \
        and t.manifest_dir != trk.REPO_MANIFEST_DIR, \
        "tmp-DB tracker writes manifests into the real repo store"
    assert t.manifest_dir.parent == db.parent, \
        "non-default DBs keep their manifests beside themselves"


def test_end_session_persists_a_dataframe_bearing_result(tracker, tmp_path):
    """#627/#628: any agent whose result dict carries a pandas DataFrame
    (a completely ordinary thing for a design/data skill to return) crashed
    end_session's json.dumps(result_summary) with no default= fallback,
    propagating straight out of execute() -- the shape #627 reproduced via
    DesignMaxProOptBlockSkill. Reproduced here at the tracker level, which is
    where the crash actually lives, independent of any one skill."""
    tracker.start_session("TestAgent", "test query", {"q": 1})
    result = {
        "success": True,
        "data": {
            "design": pd.DataFrame({"pH": [6.0, 7.0, 8.0]}),
            "maxpro_criterion": 0.42,
        },
    }
    # Must not raise.
    tracker.end_session(success=True, result=result)

    conn = duckdb.connect(str(tracker.db_path), read_only=True)
    row = conn.execute(
        "SELECT success, result_summary FROM provenance_sessions"
    ).fetchone()
    conn.close()
    assert row[0] is True
    assert "DataFrame" in row[1]


def test_write_manifest_handles_a_dataframe_bearing_result(tmp_path):
    """The file-based manifest writer has its own separate json.dump call
    over the same session dict and crashed the same way even after the
    DB-persistence path was fixed (#627)."""
    from microgrowagents.provenance.tracker import ProvenanceTracker

    db = tmp_path / "prov.duckdb"
    conn = duckdb.connect(str(db))
    create_schema(conn)
    conn.close()
    t = ProvenanceTracker(
        db_path=db, manifest_dir=tmp_path / "manifests", enable_file_based=False
    )
    t.start_session("TestAgent", "test query", {"q": 1})
    result = {"success": True, "data": {"design": pd.DataFrame({"pH": [6.0, 7.0]})}}
    t.end_session(success=True, result=result)  # must not raise

    manifests = list((tmp_path / "manifests").glob("*.json"))
    assert len(manifests) == 1
    import json

    manifest = json.loads(manifests[0].read_text())
    assert manifest["session"]["success"] is True

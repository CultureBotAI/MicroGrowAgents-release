"""Tests for timezone-aware provenance timestamps — `gap:naive_timestamps`.

The tracker wrote `datetime.utcnow().isoformat()`, which produces a string with no
offset: `2026-07-29T17:04:11`. Nothing in that value says whether it is UTC, and a
reader a year from now cannot tell. That is the recorded gap.

Two things make this more than cosmetic, and both are tested here.

**A live comparison bug.** `queries.py` cut off with `datetime.now()` — the LOCAL clock —
against timestamps the tracker wrote in UTC. In Berkeley that is a silent 7–8 hour skew,
so "sessions in the last 7 days" quietly meant something else. Nobody would see it fail;
they would just get slightly wrong rows.

**A migration hazard.** Existing databases hold naive strings. If new writes become
aware, any code that parses one of each and subtracts them raises
`TypeError: can't subtract offset-naive and offset-aware datetimes` — at which point the
tracker breaks on precisely the rows it wrote before the fix. So parsing must coerce,
not assume, and the coercion has to be documented rather than silent.

The schema keeps the permissive `IsoTimestamp` for values copied verbatim from artifacts
that never recorded an offset — stamping one in would assert a fact the source does not
support. The strict type applies only to timestamps this code generates now.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from microgrowagents.provenance.timestamps import (
    STRICT_ISO_PATTERN,
    parse_iso,
    utc_now,
    utc_now_iso,
)

# --------------------------------------------------------------------------
# What we now write
# --------------------------------------------------------------------------


def test_generated_timestamp_carries_an_offset():
    """The whole point: a reader must be able to tell what timezone this is."""
    s = utc_now_iso()
    assert s.endswith("+00:00"), s


def test_generated_timestamp_round_trips_to_an_aware_datetime():
    dt = datetime.fromisoformat(utc_now_iso())
    assert dt.tzinfo is not None
    assert dt.utcoffset() == timedelta(0)


def test_generated_timestamp_matches_the_strict_schema_pattern():
    """It must satisfy the type the schema applies to newly-generated slots."""
    import re

    assert re.fullmatch(STRICT_ISO_PATTERN, utc_now_iso()), utc_now_iso()


def test_naive_timestamp_is_rejected_by_the_strict_pattern():
    """The old format must not validate against the new type, or nothing changed."""
    import re

    assert re.fullmatch(STRICT_ISO_PATTERN, "2026-07-29T17:04:11") is None


def test_utc_now_is_aware():
    assert utc_now().tzinfo is not None


# --------------------------------------------------------------------------
# Reading what we wrote before — the migration hazard
# --------------------------------------------------------------------------


def test_historical_naive_string_parses_without_raising():
    """Databases written before this change are full of these."""
    dt = parse_iso("2026-07-29T17:04:11")
    assert dt.tzinfo is not None, "must be coerced, not left naive"


def test_naive_input_is_assumed_utc_because_that_is_what_utcnow_wrote():
    """Documented assumption, not a guess: the writer was datetime.utcnow()."""
    assert parse_iso("2026-07-29T17:04:11").utcoffset() == timedelta(0)


def test_aware_input_keeps_its_own_offset():
    """A value that DID record its offset must not be relabelled as UTC."""
    dt = parse_iso("2026-07-29T17:04:11-07:00")
    assert dt.utcoffset() == timedelta(hours=-7)


def test_mixed_naive_and_aware_can_be_subtracted():
    """The exact TypeError this fix would otherwise introduce.

    An old session row (naive start) closed after the upgrade (aware end) must still
    yield a duration rather than crashing the tracker on its own history.
    """
    start = parse_iso("2026-07-29T17:00:00")
    end = parse_iso("2026-07-29T17:00:30+00:00")
    assert (end - start).total_seconds() == pytest.approx(30.0)


def test_parsing_is_idempotent_on_an_already_aware_value():
    s = utc_now_iso()
    assert parse_iso(s) == parse_iso(parse_iso(s).isoformat())


# --------------------------------------------------------------------------
# The comparison bug in queries.py
# --------------------------------------------------------------------------


def test_cutoff_must_be_utc_not_local_clock():
    """`datetime.now()` against UTC-written rows skews by the local offset.

    Berkeley is UTC−7/−8, so a "last 7 days" window silently became 7 days minus 7
    hours. This asserts the shape of the fix: the cutoff is aware and in UTC, so it is
    comparable with what the tracker writes.
    """
    cutoff = utc_now() - timedelta(days=7)
    assert cutoff.tzinfo is not None
    written = parse_iso(utc_now_iso())
    assert written > cutoff


def test_local_naive_cutoff_would_raise_against_an_aware_row():
    """Guards the regression: reintroducing datetime.now() fails loudly, not subtly."""
    naive_cutoff = datetime.now() - timedelta(days=7)
    aware_row = parse_iso(utc_now_iso())
    with pytest.raises(TypeError):
        _ = aware_row > naive_cutoff


def test_utc_cutoff_and_naive_historical_row_are_comparable():
    """Old rows must remain queryable after the fix, which is why parse_iso coerces."""
    cutoff = utc_now() - timedelta(days=1)
    old_row = parse_iso((datetime.now(timezone.utc)).replace(tzinfo=None).isoformat())
    assert old_row > cutoff


# --------------------------------------------------------------------------
# Schema and runtime must agree
# --------------------------------------------------------------------------


def test_schema_strict_type_matches_the_runtime_pattern():
    """Two copies of a regex in different files is a drift waiting to happen.

    The schema validates stored manifests; the runtime validates what we are about to
    write. If they disagree, one of them silently stops meaning what its name says.
    """
    import yaml
    from pathlib import Path as P

    schema = yaml.safe_load(
        (P(__file__).resolve().parents[1]
         / "src/microgrowagents/schema/provenance_manifest.yaml").read_text()
    )
    assert schema["types"]["IsoTimestampUTC"]["pattern"] == STRICT_ISO_PATTERN


def test_permissive_type_is_still_permissive():
    """The historical type must NOT have been tightened along the way.

    Thirteen slots carry values copied from artifacts that never recorded an offset.
    Tightening IsoTimestamp would invalidate all of them at once and would assert a
    timezone the sources do not support.
    """
    import re

    import yaml
    from pathlib import Path as P

    schema = yaml.safe_load(
        (P(__file__).resolve().parents[1]
         / "src/microgrowagents/schema/provenance_manifest.yaml").read_text()
    )
    permissive = schema["types"]["IsoTimestamp"]["pattern"]
    assert re.fullmatch(permissive, "2026-07-29T17:04:11"), "naive must still validate"


# --------------------------------------------------------------------------
# Every SINK, not just the one that was noticed
# --------------------------------------------------------------------------


def test_action_log_timestamp_is_parseable():
    """The JSONL sink had the same `+00:00Z` defect as the YAML writer, unnoticed.

    `_event_to_action` appended "Z" whenever the stored value did not already end in one.
    That was correct while the tracker wrote naive timestamps and wrong the moment it
    wrote aware ones — so the action log has been unparseable since the timezone fix,
    while the YAML manifest beside it was correct. Fixing one sink and testing one sink
    is what let this survive.
    """
    import sys
    from pathlib import Path as P

    sys.path.insert(0, str(P(__file__).resolve().parents[1] / "src"))
    from microgrowagents.provenance.tracker import ProvenanceTracker

    event = {
        "timestamp": utc_now_iso(),
        "sequence_number": 1,
        "event_type": "log",
        "event_name": "test",
        "event_id": 1,
        "event_data": "{}",
    }
    # A stand-in for `self`: the method also calls _map_tool_name, which is irrelevant
    # here. Isolating the timestamp path is the point — constructing a real tracker would
    # drag in a database for no benefit.
    stub = SimpleNamespace(_map_tool_name=lambda *_: "tool", current_session=None)
    action = ProvenanceTracker._event_to_action(stub, event)
    parse_iso(action["timestamp"])  # must not raise
    assert not action["timestamp"].endswith("Z"), action["timestamp"]


def test_action_log_accepts_a_historical_naive_timestamp():
    """Rows written before the timezone fix must still serialise."""
    import sys
    from pathlib import Path as P

    sys.path.insert(0, str(P(__file__).resolve().parents[1] / "src"))
    from microgrowagents.provenance.tracker import ProvenanceTracker

    event = {
        "timestamp": "2026-07-01T12:00:00",
        "sequence_number": 1,
        "event_type": "log",
        "event_name": "test",
        "event_id": 1,
        "event_data": "{}",
    }
    stub = SimpleNamespace(_map_tool_name=lambda *_: "tool", current_session=None)
    action = ProvenanceTracker._event_to_action(stub, event)
    assert parse_iso(action["timestamp"]).utcoffset().total_seconds() == 0


def test_strict_type_is_actually_used_by_at_least_one_slot():
    """A type nothing references validates nothing.

    IsoTimestampUTC was added with tests asserting its pattern matched the runtime
    constant — which passed while ZERO slots used it, so the "schema enforcement" was
    decorative. Assert on the roster, not the definition.
    """
    import yaml
    from pathlib import Path as P

    text = (P(__file__).resolve().parents[1]
            / "src/microgrowagents/schema/provenance_manifest.yaml").read_text()
    assert "range: IsoTimestampUTC" in text, "strict type is defined but unused"
    schema = yaml.safe_load(text)
    assert "IsoTimestampUTC" in schema["types"]

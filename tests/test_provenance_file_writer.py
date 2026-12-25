"""Tests for the session-manifest writer — the path that emitted invalid ISO strings.

`gap:naive_timestamps` was fixed by making the tracker write timezone-aware timestamps
and by parsing them through `parse_iso`. That fix introduced a regression HERE, and no
test caught it: `write_manifest_yaml` serialised with `.isoformat() + "Z"`, which was
correct while the parse returned a NAIVE datetime and wrong the moment it returned an
aware one. The result was

    2026-07-29T19:39:51.496421+00:00Z

— two timezone designators, which `datetime.fromisoformat` rejects outright. So the
manifest looked fine to a human reader and could not be re-read by the code that wrote
it.

Found by an independent review of PR #88. These tests exist because the review was right
that "existing tests do not exercise this writer path", and a provenance record that
cannot be parsed back is worse than one that is merely ugly.
"""

from __future__ import annotations

from datetime import datetime, timezone

import yaml

from microgrowagents.provenance.file_writer import FileBasedProvenanceWriter
from microgrowagents.provenance.timestamps import parse_iso, utc_now_iso


def _session(**overrides) -> dict:
    base = {
        "session_id": "sess-1",
        "start_time": utc_now_iso(),
        "end_time": utc_now_iso(),
        "duration_ms": 30_000,
        "goal": "test",
    }
    base.update(overrides)
    return base


def _write(tmp_path, session: dict) -> dict:
    writer = FileBasedProvenanceWriter(claude_dir=tmp_path)
    session_dir = writer.create_session_dir(datetime(2026, 7, 29, 19, 0, tzinfo=timezone.utc))
    writer.write_manifest_yaml(session_dir, session)
    return yaml.safe_load((session_dir / "manifest.yaml").read_text())


def test_written_timestamps_are_parseable(tmp_path):
    """The regression: `...+00:00Z` is not valid ISO and fromisoformat refuses it."""
    doc = _write(tmp_path, _session())
    for field in ("date_started", "date_ended"):
        value = doc["session"][field]
        assert value, field
        parse_iso(value)  # must not raise


def test_written_timestamps_do_not_carry_two_timezone_designators(tmp_path):
    doc = _write(tmp_path, _session())
    for field in ("date_started", "date_ended"):
        value = str(doc["session"][field])
        assert not value.endswith("Z"), value
        assert value.count("+") <= 1, value


def test_written_timestamps_round_trip_to_the_same_instant(tmp_path):
    """A record that parses but shifts by an offset is a subtler version of the bug."""
    started = utc_now_iso()
    doc = _write(tmp_path, _session(start_time=started, end_time=None))
    assert parse_iso(doc["session"]["date_started"]) == parse_iso(started)


def test_absent_end_time_stays_absent_rather_than_becoming_a_string(tmp_path):
    doc = _write(tmp_path, _session(end_time=None, duration_ms=None))
    assert doc["session"]["date_ended"] is None


def test_historical_naive_start_time_still_writes(tmp_path):
    """Sessions recorded before the timezone fix must remain writable.

    Their `start_time` has no offset; `parse_iso` coerces it to UTC, and the written
    value must be valid ISO like any other.
    """
    doc = _write(tmp_path, _session(start_time="2026-07-01T12:00:00", end_time=None))
    parse_iso(doc["session"]["date_started"])


def test_model_is_never_invented(tmp_path):
    """Guards the 2026-07-28 fix: this field hardcoded a model id for every session."""
    doc = _write(tmp_path, _session())
    assert doc["session"]["model"] == "UNRECORDED"
    assert doc["session"]["model_source"] == "NOT_CAPTURED"

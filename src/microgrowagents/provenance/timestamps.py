"""Timezone-aware timestamps for provenance records — `gap:naive_timestamps`.

The tracker used to write `datetime.utcnow().isoformat()`, producing
`2026-07-29T17:04:11`: a string with no offset. It was UTC, but nothing in the value
says so, and a reader coming to the record later cannot tell UTC from local time from
whatever the machine happened to be set to.

Two consequences, neither cosmetic:

1. `queries.py` cut off with `datetime.now()` — the LOCAL clock — against those UTC
   strings. In Berkeley that is a 7–8 hour skew, so a "last 7 days" filter quietly
   returned a different window than it claimed. It never failed; it just answered
   slightly the wrong question.

2. Making new writes aware creates a migration hazard, because existing databases are
   full of the naive form. Parsing one of each and subtracting raises
   ``TypeError: can't subtract offset-naive and offset-aware datetimes`` — the tracker
   would break on exactly the rows it wrote itself. `parse_iso` therefore COERCES rather
   than assuming: naive input is treated as UTC, which is not a guess but a fact about
   the writer, and aware input keeps whatever offset it recorded.

The schema keeps its permissive ``IsoTimestamp`` for values copied verbatim from
artifacts that never recorded an offset — design metrics, decision logs, correction file
suffixes. Stamping an offset into those would assert a fact the source does not support.
``IsoTimestampUTC`` is the strict type, and it applies only to timestamps this code
generates now.
"""

from __future__ import annotations

from datetime import datetime, timezone

#: Requires an explicit offset. Mirrors `IsoTimestampUTC` in the LinkML schema; kept
#: here so the runtime and the schema cannot drift without a test noticing.
STRICT_ISO_PATTERN = (
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"([.][0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})$"
)


def utc_now() -> datetime:
    """Current time as an aware UTC datetime.

    Use instead of ``datetime.utcnow()``, which returns a naive value that merely
    happens to hold UTC, and instead of ``datetime.now()``, which returns local time.
    """
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Current time as an ISO-8601 string with an explicit ``+00:00`` offset."""
    return utc_now().isoformat()


def parse_iso(value: str) -> datetime:
    """Parse a provenance timestamp to an AWARE datetime, coercing naive input to UTC.

    Naive input is assumed UTC because that is what wrote it: every naive timestamp in
    this project's provenance databases came from ``datetime.utcnow()``. The assumption
    is stated rather than silent, and it is what keeps records written before this
    change comparable with records written after — without it, closing an old session
    after the upgrade would raise on the subtraction.

    Timestamps copied verbatim from EXTERNAL artifacts may be naive local time rather
    than naive UTC. Those live in the manifests under the permissive ``IsoTimestamp``
    type and are not parsed through here; do not extend this coercion to them.
    """
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt

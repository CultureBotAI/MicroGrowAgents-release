"""Reproducibility model over a DBTL provenance manifest.

The manifest schema (``src/microgrowagents/schema/provenance_manifest.yaml``)
records, for every activity, a ``determinism`` class. This module turns that
annotation into concrete answers:

* :func:`deterministic_closure` — which activities can actually be replayed from
  checksummed inputs alone.
* :func:`build_replay_plan` — the ordered commands that do it.
* :func:`boundary_activities` — the steps that cannot be replayed.
* :func:`check_manifest_integrity` — whether the manifest's reproducibility
  claim holds up structurally.
* :func:`verify_entity_checksums` — whether recorded checksums still match disk.

THE CORE RULE. Determinism classes split into two disjoint groups:

>>> sorted(REPLAYABLE_DETERMINISM_CLASSES)
['DETERMINISTIC', 'SEEDED_STOCHASTIC', 'TOLERANCE_REPRODUCIBLE']
>>> sorted(BOUNDARY_DETERMINISM_CLASSES)
['HUMAN_JUDGEMENT', 'NONDETERMINISTIC_COMPUTATIONAL', 'NONDETERMINISTIC_GENERATIVE', 'PHYSICAL_EXECUTION']

A boundary activity cannot be re-run to the same result, so it must *freeze* its
outputs: mark them ``frozen: true`` and record a ``sha256``. A frozen artifact is
a pinned input for everything downstream, which is what lets the deterministic
closure reach *past* a nondeterministic step instead of stopping at it.

An LLM writes an interpretation report; that step is a boundary. But because the
report is frozen under a checksum, the deterministic table-builder that reads it
stays fully replayable:

>>> m = {
...     "entities": [
...         {"entity_id": "e:report", "generated_by": "a:interpret",
...          "frozen": True, "sha256": "b" * 64},
...         {"entity_id": "e:table", "generated_by": "a:tabulate"},
...     ],
...     "activities": [
...         {"activity_id": "a:interpret", "determinism": "NONDETERMINISTIC_GENERATIVE",
...          "used": [], "generated": ["e:report"]},
...         {"activity_id": "a:tabulate", "determinism": "DETERMINISTIC",
...          "used": ["e:report"], "generated": ["e:table"],
...          "replay": {"command": "python tabulate.py", "environment_ref": "env:1"}},
...     ],
... }
>>> deterministic_closure(m)
['a:tabulate']
>>> [a["activity_id"] for a in boundary_activities(m)]
['a:interpret']

Drop the freeze and the guarantee evaporates — the downstream step's input is no
longer pinned, so it leaves the closure and the manifest is flagged:

>>> m["entities"][0].pop("frozen")
True
>>> deterministic_closure(m)
[]
>>> [i.code for i in check_manifest_integrity(m) if i.code == "UNFROZEN_BOUNDARY_OUTPUT"]
['UNFROZEN_BOUNDARY_OUTPUT']
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

import yaml

__all__ = [
    "REPLAYABLE_DETERMINISM_CLASSES",
    "BOUNDARY_DETERMINISM_CLASSES",
    "INTEGRITY_ERROR_CODES",
    "IntegrityIssue",
    "ReplayStep",
    "ChecksumResult",
    "load_manifest",
    "canonical_manifest_sha256",
    "deterministic_closure",
    "boundary_activities",
    "build_replay_plan",
    "check_manifest_integrity",
    "unacknowledged_errors",
    "summarize_reproducibility",
    "verify_entity_checksums",
    "regenerated_notes",
    "classify_missing",
    "MissingVerdict",
]

#: Activities in these classes can be re-executed to the recorded result
#: (bitwise, or within a declared tolerance) given the pinned environment.
REPLAYABLE_DETERMINISM_CLASSES: frozenset[str] = frozenset(
    {"DETERMINISTIC", "SEEDED_STOCHASTIC", "TOLERANCE_REPRODUCIBLE"}
)

#: Activities in these classes cannot be re-executed to an identical result.
#: They must freeze their outputs and document their nondeterminism.
BOUNDARY_DETERMINISM_CLASSES: frozenset[str] = frozenset(
    {
        "NONDETERMINISTIC_COMPUTATIONAL",
        "NONDETERMINISTIC_GENERATIVE",
        "HUMAN_JUDGEMENT",
        "PHYSICAL_EXECUTION",
    }
)

#: Every code `check_manifest_integrity` raises as an ERROR. A gap acknowledges an
#: error only by naming its code in `acknowledges` (#2250), and the schema's
#: IntegrityErrorCodeEnum lists the same codes; tests hold the three together.
INTEGRITY_ERROR_CODES: frozenset[str] = frozenset(
    {
        "CYCLE",
        "DANGLING_REFERENCE",
        "MISSING_NONDETERMINISM_RECORD",
        "MISSING_REPLAY_SPEC",
        "MISSING_SEED",
        "UNFROZEN_BOUNDARY_OUTPUT",
    }
)

_CHECKSUM_CHUNK_BYTES = 1024 * 1024


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IntegrityIssue:
    """A structural problem with a manifest.

    ``acknowledged`` marks an issue that the manifest already declares as a
    :code:`ProvenanceGap` naming the same subject. A provenance record is allowed
    to describe a broken chain — real campaigns have them — as long as the break
    is declared rather than papered over. The distinction that matters is
    acknowledged-versus-silent, not present-versus-absent.

    >>> str(IntegrityIssue("MISSING_SEED", "ERROR", "act:design", "no seed recorded"))
    '[ERROR] MISSING_SEED act:design: no seed recorded'
    >>> str(IntegrityIssue("X", "ERROR", "s", "m", acknowledged=True))
    '[ERROR] X s: m (acknowledged by a declared gap)'
    """

    code: str
    severity: str
    subject: str
    message: str
    acknowledged: bool = False

    def __str__(self) -> str:
        suffix = " (acknowledged by a declared gap)" if self.acknowledged else ""
        return f"[{self.severity}] {self.code} {self.subject}: {self.message}{suffix}"


@dataclass(frozen=True)
class ReplayStep:
    """One command in an ordered replay plan."""

    activity_id: str
    label: str
    command: str
    working_directory: str
    environment_ref: str
    determinism: str
    uses: tuple[str, ...] = ()
    generates: tuple[str, ...] = ()
    random_seeds: tuple[tuple[str, int], ...] = ()
    comparison_method: str = "NOT_COMPARED"


@dataclass(frozen=True)
class ChecksumResult:
    """Outcome of re-hashing one entity's file."""

    entity_id: str
    path: Optional[str]
    #: MATCH | MISMATCH | MISSING | SKIPPED, and for a file a deposit copy marks
    #: NOT_RELEASED that is present anyway: REGENERATED_MATCH | REGENERATED_DIFFERS (#1794).
    status: str
    recorded_sha256: Optional[str] = None
    actual_sha256: Optional[str] = None


# ---------------------------------------------------------------------------
# Loading and indexing
# ---------------------------------------------------------------------------


def load_manifest(path: str | Path) -> dict:
    """Load a provenance manifest from YAML."""
    return yaml.safe_load(Path(path).read_text())


#: Slots excluded from a manifest's canonical content digest, because they
#: describe when the record was assembled rather than what it says.
_NON_CONTENT_SLOTS = ("generated_at",)


def canonical_manifest_sha256(manifest: dict) -> str:
    """SHA256 of a manifest's *content*, ignoring assembly metadata.

    A round manifest that cites an upstream round needs a checksum that is
    stable across rebuilds; hashing the file itself would change every time the
    ``generated_at`` stamp moves, even when nothing substantive differs. This
    hashes a canonical YAML serialization with the non-content slots removed and
    keys sorted, so the digest tracks meaning rather than build time.

    Verifiable in one line::

        python -c "import yaml,sys; from microgrowagents.provenance.manifest import \\
            canonical_manifest_sha256 as h, load_manifest as l; print(h(l(sys.argv[1])))" FILE

    >>> a = {"manifest_id": "m", "generated_at": "2026-01-01T00:00:00Z", "round_id": "R"}
    >>> b = {"manifest_id": "m", "generated_at": "2026-07-24T12:00:00Z", "round_id": "R"}
    >>> canonical_manifest_sha256(a) == canonical_manifest_sha256(b)
    True
    >>> canonical_manifest_sha256({**a, "round_id": "OTHER"}) == canonical_manifest_sha256(a)
    False
    """
    content = {k: v for k, v in manifest.items() if k not in _NON_CONTENT_SLOTS}
    serialized = yaml.safe_dump(content, sort_keys=True, allow_unicode=True, default_flow_style=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _activities(manifest: dict) -> list[dict]:
    return manifest.get("activities") or []


def _entities(manifest: dict) -> list[dict]:
    return manifest.get("entities") or []


def _activity_index(manifest: dict) -> dict[str, dict]:
    return {a["activity_id"]: a for a in _activities(manifest)}


def _entity_index(manifest: dict) -> dict[str, dict]:
    return {e["entity_id"]: e for e in _entities(manifest)}


def _refs(value: Any) -> list[str]:
    """Normalize a slot that may be absent, a scalar ref, or a list of refs."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


# ---------------------------------------------------------------------------
# The determinism model
# ---------------------------------------------------------------------------


def boundary_activities(manifest: dict) -> list[dict]:
    """Activities that cannot be replayed to an identical result.

    >>> m = {"activities": [{"activity_id": "a", "determinism": "PHYSICAL_EXECUTION"},
    ...                     {"activity_id": "b", "determinism": "DETERMINISTIC"}]}
    >>> [a["activity_id"] for a in boundary_activities(m)]
    ['a']
    """
    return [a for a in _activities(manifest) if a.get("determinism") in BOUNDARY_DETERMINISM_CLASSES]


def _is_pinned(entity: dict) -> bool:
    """An entity is pinned when its exact content is fixed by a checksum.

    Root inputs are pinned by their checksum. Outputs of boundary activities are
    pinned only if explicitly frozen — an unfrozen boundary output could differ
    on the next run, so a checksum alone would be a snapshot, not a contract.
    """
    if not entity.get("sha256"):
        return False
    if entity.get("generated_by") is None:
        return True
    return bool(entity.get("frozen"))


def _has_executable_replay(activity: dict) -> bool:
    replay = activity.get("replay") or {}
    return bool(replay.get("command")) and bool(replay.get("environment_ref"))


def deterministic_closure(manifest: dict) -> list[str]:
    """Activity ids replayable from pinned inputs alone, in dependency order.

    An activity joins the closure when all three hold:

    1. its determinism class is REPLAYABLE,
    2. it carries a runnable :class:`ReplaySpec` (command + environment), and
    3. every entity it uses is either pinned (checksummed root input, or a
       frozen boundary output) or produced by an activity already in the closure.

    Computed as a least fixed point, so ordering in the manifest does not matter.

    >>> m = {
    ...     "entities": [
    ...         {"entity_id": "e:raw", "sha256": "a" * 64},
    ...         {"entity_id": "e:stats", "generated_by": "a:stats"},
    ...         {"entity_id": "e:plot", "generated_by": "a:plot"},
    ...     ],
    ...     "activities": [
    ...         {"activity_id": "a:plot", "determinism": "DETERMINISTIC",
    ...          "used": ["e:stats"], "generated": ["e:plot"],
    ...          "replay": {"command": "plot", "environment_ref": "env:1"}},
    ...         {"activity_id": "a:stats", "determinism": "DETERMINISTIC",
    ...          "used": ["e:raw"], "generated": ["e:stats"],
    ...          "replay": {"command": "stats", "environment_ref": "env:1"}},
    ...     ],
    ... }
    >>> deterministic_closure(m)
    ['a:stats', 'a:plot']
    """
    entities = _entity_index(manifest)
    candidates = [
        a
        for a in _activities(manifest)
        if a.get("determinism") in REPLAYABLE_DETERMINISM_CLASSES and _has_executable_replay(a)
    ]

    available: set[str] = {eid for eid, e in entities.items() if _is_pinned(e)}
    closure: list[str] = []
    remaining = list(candidates)

    progressed = True
    while progressed:
        progressed = False
        still_remaining = []
        for activity in remaining:
            inputs = _refs(activity.get("used"))
            if all(eid in available for eid in inputs):
                closure.append(activity["activity_id"])
                available.update(_refs(activity.get("generated")))
                progressed = True
            else:
                still_remaining.append(activity)
        remaining = still_remaining

    return closure


def build_replay_plan(manifest: dict) -> list[ReplayStep]:
    """Ordered, executable replay plan for the deterministic closure.

    Steps appear in dependency order: every entity a step consumes is either
    pinned or produced by an earlier step.
    """
    activities = _activity_index(manifest)
    plan: list[ReplayStep] = []

    for activity_id in deterministic_closure(manifest):
        activity = activities[activity_id]
        replay = activity.get("replay") or {}
        seeds = tuple(
            (seed["name"], seed["value"])
            for seed in (replay.get("random_seeds") or [])
            if "value" in seed
        )
        plan.append(
            ReplayStep(
                activity_id=activity_id,
                label=activity.get("label", activity_id),
                command=replay["command"],
                working_directory=replay.get("working_directory", "."),
                environment_ref=replay["environment_ref"],
                determinism=activity["determinism"],
                uses=tuple(_refs(activity.get("used"))),
                generates=tuple(_refs(activity.get("generated"))),
                random_seeds=seeds,
                comparison_method=replay.get("comparison_method", "NOT_COMPARED"),
            )
        )
    return plan


def summarize_reproducibility(manifest: dict) -> dict:
    """Compute the :code:`ReproducibilitySummary` for a manifest.

    Regenerating this and comparing it to the stored block is how manifest drift
    is detected: if someone adds an activity without a replay spec, the stored
    closure and the computed closure diverge.
    """
    activities = _activities(manifest)
    closure = deterministic_closure(manifest)
    boundary = [a["activity_id"] for a in boundary_activities(manifest)]

    counts: dict[str, int] = {}
    for activity in activities:
        determinism = activity.get("determinism", "UNKNOWN")
        counts[determinism] = counts.get(determinism, 0) + 1

    replayable_total = sum(
        1 for a in activities if a.get("determinism") in REPLAYABLE_DETERMINISM_CLASSES
    )
    verified = sum(
        1
        for a in activities
        if (a.get("replay") or {}).get("verification_status") == "VERIFIED"
    )
    not_attempted = sum(
        1
        for a in activities
        if (a.get("replay") or {}).get("verification_status") == "NOT_ATTEMPTED"
    )
    # FAILED counted explicitly (#414/H1): while this summary knew only
    # VERIFIED and NOT_ATTEMPTED, a FAILED replay silently left BOTH the
    # numerator and denominator — so three steady-state FAILED stamps
    # generated "3 of 3 VERIFIED" in the same manifest that recorded them,
    # and the statement-consistency check compared against the same wrong
    # counts. FAILED became steady-state the day the untouched-output guard
    # landed (#403/#412), which is what made this reachable.
    failed = sum(
        1
        for a in activities
        if (a.get("replay") or {}).get("verification_status") == "FAILED"
    )

    # Pin coverage (#467): the closure is computed from which entities carry
    # checksums, and checksums come from hashing local files at build time —
    # so the closure figure is a property of the ARTIFACT SET, not the
    # repository. Recording pinned/pinnable alongside it makes a number
    # computed on an incomplete checkout self-evidently incomplete (a
    # worktree without outputs/ reported 96% where main reported 100%, and
    # nothing said why).
    entities = _entities(manifest)
    pinnable = [e for e in entities if e.get("path")]
    pinned = [e for e in pinnable if e.get("sha256")]

    return {
        "total_activities": len(activities),
        "activity_counts_by_determinism": [
            {"determinism": k, "count": counts[k]} for k in sorted(counts)
        ],
        "deterministic_closure": closure,
        "boundary_activities": boundary,
        "frozen_entities": [e["entity_id"] for e in _entities(manifest) if e.get("frozen")],
        "closure_coverage_fraction": (
            round(len(closure) / replayable_total, 4) if replayable_total else 0.0
        ),
        "replay_verified_count": verified,
        "replay_not_attempted_count": not_attempted,
        "replay_failed_count": failed,
        "entities_pinned": len(pinned),
        "entities_pinnable": len(pinnable),
    }


# ---------------------------------------------------------------------------
# Integrity checking
# ---------------------------------------------------------------------------


def _iter_reference_slots(manifest: dict) -> Iterator[tuple[str, str, str]]:
    """Yield ``(subject, slot, referenced_entity_id)`` for entity-valued slots."""
    for activity in _activities(manifest):
        subject = activity["activity_id"]
        for slot in ("used", "generated"):
            for ref in _refs(activity.get(slot)):
                yield subject, slot, ref
        replay = activity.get("replay") or {}
        for ref in _refs(replay.get("expected_outputs")):
            yield subject, "replay.expected_outputs", ref

    for correction in manifest.get("corrections") or []:
        subject = correction["correction_id"]
        for slot in ("superseded_entities", "corrected_entities"):
            for ref in _refs(correction.get(slot)):
                yield subject, slot, ref

    for claim in manifest.get("claims") or []:
        subject = claim["claim_id"]
        for evidence in claim.get("evidence") or []:
            if evidence.get("entity_ref"):
                yield subject, "evidence.entity_ref", evidence["entity_ref"]

    # Gaps were the one record type whose references nothing validated. That is not a
    # theoretical hole: two OPEN gaps written on 2026-07-27 cited ent:r2_nd_within_plate
    # and act:r2_three_way_pareto, neither of which exists, and both passed every gate
    # the project had. A gap that points at nothing still reads as precise.
    for gap in manifest.get("gaps") or []:
        subject = gap["gap_id"]
        for ref in _refs(gap.get("affected_entities")):
            yield subject, "affected_entities", ref


def _detect_cycles(manifest: dict) -> list[str]:
    """Return activity ids participating in a lineage cycle."""
    entities = _entity_index(manifest)
    producers = {
        eid: e["generated_by"] for eid, e in entities.items() if e.get("generated_by")
    }

    graph: dict[str, set[str]] = {}
    for activity in _activities(manifest):
        deps = {
            producers[eid]
            for eid in _refs(activity.get("used"))
            if eid in producers
        }
        deps.update(_refs(activity.get("informed_by")))
        graph[activity["activity_id"]] = deps

    WHITE, GREY, BLACK = 0, 1, 2
    color = dict.fromkeys(graph, WHITE)
    in_cycle: set[str] = set()

    def visit(node: str, stack: list[str]) -> None:
        color[node] = GREY
        stack.append(node)
        for dep in graph.get(node, ()):
            if dep not in color:
                continue
            if color[dep] == GREY:
                in_cycle.update(stack[stack.index(dep) :])
            elif color[dep] == WHITE:
                visit(dep, stack)
        stack.pop()
        color[node] = BLACK

    for node in graph:
        if color[node] == WHITE:
            visit(node, [])

    return sorted(in_cycle)


def check_manifest_integrity(manifest: dict) -> list[IntegrityIssue]:
    """Validate a manifest's reproducibility claim structurally.

    LinkML validation checks that the *shape* is right. This checks that the
    manifest means what it says: that nondeterminism is fenced, seeds are
    recorded, references resolve, and lineage is acyclic.

    ERROR-level codes:

    ``DANGLING_REFERENCE``
        A slot references an entity or activity that is not declared.
    ``UNFROZEN_BOUNDARY_OUTPUT``
        A nondeterministic activity produced an entity that is not frozen, so
        downstream replay has no pinned input.
    ``MISSING_SEED``
        A ``SEEDED_STOCHASTIC`` activity records no seed, so it is not in fact
        reproducible.
    ``MISSING_REPLAY_SPEC``
        A replayable-class activity has no command or no pinned environment.
    ``MISSING_NONDETERMINISM_RECORD``
        A boundary activity does not document what varies or how to audit it.
    ``CYCLE``
        Lineage contains a cycle.

    WARNING-level codes: ``MISSING_CHECKSUM``, ``MISSING_TOLERANCE``,
    ``UNVERIFIED_REPLAY``, ``UNSUPPORTED_CLAIM``, ``INCOMPLETE_AGENT``.

    >>> m = {"activities": [{"activity_id": "a:x", "determinism": "SEEDED_STOCHASTIC",
    ...                      "replay": {"command": "c", "environment_ref": "e"}}],
    ...      "entities": []}
    >>> [i.code for i in check_manifest_integrity(m) if i.severity == "ERROR"]
    ['MISSING_SEED']
    """
    issues: list[IntegrityIssue] = []
    entities = _entity_index(manifest)
    activities = _activity_index(manifest)

    def error(code: str, subject: str, message: str) -> None:
        if code not in INTEGRITY_ERROR_CODES:
            raise ValueError(f"integrity error code {code!r} is not in INTEGRITY_ERROR_CODES")
        issues.append(IntegrityIssue(code, "ERROR", subject, message))

    def warn(code: str, subject: str, message: str) -> None:
        issues.append(IntegrityIssue(code, "WARNING", subject, message))

    # --- references resolve
    for subject, slot, ref in _iter_reference_slots(manifest):
        if ref in entities:
            continue
        # Gaps are SHARED across round manifests, so a gap in round2 may legitimately
        # name a round1 entity. From inside one manifest that is indistinguishable from
        # a typo, so it is a WARNING here; scripts/verify_provenance_manifest.py resolves
        # gap references against the union of all manifests and errors there.
        if subject.startswith("gap:"):
            warn(
                "DANGLING_REFERENCE",
                subject,
                f"{slot} references {ref!r}, absent from THIS manifest — expected in a "
                "sibling round manifest; the cross-manifest check is authoritative",
            )
        else:
            error("DANGLING_REFERENCE", subject, f"{slot} references unknown entity {ref!r}")

    # Activity-valued gap slots. Checked separately from _iter_reference_slots, which
    # resolves against the entity index.
    for gap in manifest.get("gaps") or []:
        for ref in _refs(gap.get("affected_activities")):
            if ref not in activities:
                warn(
                    "DANGLING_REFERENCE",
                    gap["gap_id"],
                    f"affected_activities references {ref!r}, absent from THIS manifest — "
                    "expected in a sibling round manifest; see the cross-manifest check",
                )

    for entity in _entities(manifest):
        producer = entity.get("generated_by")
        if producer and producer not in activities:
            error(
                "DANGLING_REFERENCE",
                entity["entity_id"],
                f"generated_by references unknown activity {producer!r}",
            )
        for ref in _refs(entity.get("derived_from")):
            if ref not in entities:
                error(
                    "DANGLING_REFERENCE",
                    entity["entity_id"],
                    f"derived_from references unknown entity {ref!r}",
                )

    # --- per-activity determinism contract
    for activity in _activities(manifest):
        activity_id = activity["activity_id"]
        determinism = activity.get("determinism")
        replay = activity.get("replay") or {}

        if determinism in REPLAYABLE_DETERMINISM_CLASSES:
            if not _has_executable_replay(activity):
                error(
                    "MISSING_REPLAY_SPEC",
                    activity_id,
                    f"{determinism} activity needs replay.command and replay.environment_ref",
                )
            if determinism == "SEEDED_STOCHASTIC" and not (replay.get("random_seeds") or []):
                error(
                    "MISSING_SEED",
                    activity_id,
                    "SEEDED_STOCHASTIC activity records no random seed",
                )
            if determinism == "TOLERANCE_REPRODUCIBLE" and not (
                replay.get("relative_tolerance") or replay.get("absolute_tolerance")
            ):
                warn(
                    "MISSING_TOLERANCE",
                    activity_id,
                    "TOLERANCE_REPRODUCIBLE activity declares no tolerance",
                )
            if replay.get("verification_status") in (None, "NOT_ATTEMPTED"):
                warn("UNVERIFIED_REPLAY", activity_id, "replay recorded but never exercised")

        elif determinism in BOUNDARY_DETERMINISM_CLASSES:
            record = activity.get("nondeterminism")
            if not record:
                error(
                    "MISSING_NONDETERMINISM_RECORD",
                    activity_id,
                    f"{determinism} activity must document its nondeterminism",
                )
            elif not record.get("verification_strategy"):
                error(
                    "MISSING_NONDETERMINISM_RECORD",
                    activity_id,
                    "nondeterminism record must state a verification_strategy",
                )
            for entity_id in _refs(activity.get("generated")):
                output = entities.get(entity_id)
                if output is None:
                    continue  # already reported as dangling
                if not output.get("frozen"):
                    error(
                        "UNFROZEN_BOUNDARY_OUTPUT",
                        activity_id,
                        f"output {entity_id} of a {determinism} activity is not frozen",
                    )
                elif not output.get("sha256"):
                    error(
                        "UNFROZEN_BOUNDARY_OUTPUT",
                        activity_id,
                        f"frozen output {entity_id} has no sha256 to pin it",
                    )
        else:
            error(
                "MISSING_REPLAY_SPEC",
                activity_id,
                f"unknown determinism class {determinism!r}",
            )

    # --- entity checksums
    for entity in _entities(manifest):
        if entity.get("availability") in ("IN_REPO", "GITIGNORED") and not entity.get("sha256"):
            warn(
                "MISSING_CHECKSUM",
                entity["entity_id"],
                "artifact is present locally but has no recorded sha256",
            )

    # --- agents carry the fields their type promises
    required_by_agent_type = {
        "INSTRUMENT": ("model",),
        "LANGUAGE_MODEL": ("model_id", "provider"),
    }
    for agent in manifest.get("agents") or []:
        for slot in required_by_agent_type.get(agent.get("agent_type"), ()):
            if not agent.get(slot):
                warn(
                    "INCOMPLETE_AGENT",
                    agent["agent_id"],
                    f"{agent['agent_type']} agent is missing {slot}",
                )
        if agent.get("agent_type") == "SOFTWARE" and not (
            agent.get("version") or agent.get("git_commit")
        ):
            warn(
                "INCOMPLETE_AGENT",
                agent["agent_id"],
                "SOFTWARE agent has neither version nor git_commit",
            )

    # --- claims carry evidence
    for claim in manifest.get("claims") or []:
        if claim.get("status") in ("SUPPORTED", "REFUTED") and not (claim.get("evidence") or []):
            warn(
                "UNSUPPORTED_CLAIM",
                claim["claim_id"],
                f"claim is {claim['status']} but cites no evidence",
            )

    # --- lineage is acyclic
    for activity_id in _detect_cycles(manifest):
        error("CYCLE", activity_id, "activity participates in a lineage cycle")

    return _mark_acknowledged(issues, manifest)


def _gap_covered_subjects(manifest: dict) -> dict[str, set[str]]:
    """For each error code, the subjects named by a non-closed gap that acknowledges it.

    A gap acknowledges only the codes it states in `acknowledges`; a gap that states
    none acknowledges none (#2250). The code and the subject come from the same gap, so
    one gap's subjects are never combined with another gap's codes.
    """
    covered: dict[str, set[str]] = {}
    for gap in manifest.get("gaps") or []:
        if gap.get("status") == "CLOSED":
            continue
        subjects = set(_refs(gap.get("affected_activities"))) | set(_refs(gap.get("affected_entities")))
        for code in gap.get("acknowledges") or []:
            covered.setdefault(code, set()).update(subjects)
    return covered


def _mark_acknowledged(issues: list[IntegrityIssue], manifest: dict) -> list[IntegrityIssue]:
    """Flag issues whose subject a gap names and whose code that gap acknowledges."""
    covered_by_code = _gap_covered_subjects(manifest)
    entities = _entity_index(manifest)
    activities = _activity_index(manifest)

    def is_covered(issue: IntegrityIssue) -> bool:
        covered = covered_by_code.get(issue.code)
        if not covered:
            return False
        if issue.subject in covered:
            return True
        # An activity-level issue is covered when the gap names the offending
        # output entity instead of the activity that produced it.
        activity = activities.get(issue.subject)
        if activity and any(eid in covered for eid in _refs(activity.get("generated"))):
            return True
        entity = entities.get(issue.subject)
        if entity and entity.get("generated_by") in covered:
            return True
        return False

    return [
        IntegrityIssue(i.code, i.severity, i.subject, i.message, acknowledged=is_covered(i))
        for i in issues
    ]


def unacknowledged_errors(manifest: dict) -> list[IntegrityIssue]:
    """ERROR-level issues that no declared gap acknowledges.

    This is the gate a manifest must pass: not "nothing is broken", but "nothing
    is broken silently". A gap acknowledges an error when it names the error's subject
    and states the error's code in `acknowledges` (#2250).
    """
    return [
        issue
        for issue in check_manifest_integrity(manifest)
        if issue.severity == "ERROR" and not issue.acknowledged
    ]


# ---------------------------------------------------------------------------
# Checksum verification
# ---------------------------------------------------------------------------


def sha256_file(path: str | Path) -> str:
    """SHA256 of a file, streamed."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHECKSUM_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_entity_checksums(
    manifest: dict, repo_root: str | Path, entity_ids: Optional[Iterable[str]] = None
) -> list[ChecksumResult]:
    """Re-hash in-repo entities and compare against their recorded checksums.

    Entities that live outside the repository, or that were not retained, are
    reported as ``SKIPPED`` rather than silently dropped.

    A deposit copy marks a file that is in neither the public release nor the deposit
    ``NOT_RELEASED`` (#1776). A reader does not have it, so its absence is ``SKIPPED``. A
    reader who has regenerated it does: it is then hashed, and reported as
    ``REGENERATED_MATCH`` or ``REGENERATED_DIFFERS`` (#1794). Neither status is a
    ``MATCH``/``MISMATCH``: some regenerated files need not reproduce byte for byte, and
    the bytes alone do not tell an imperfect replay from a wrong file, so a difference
    never fails the check (:func:`regenerated_notes` says when it is unexpected). Its
    presence must not make absent siblings count as lost (:func:`classify_missing`
    ignores both statuses).
    """
    root = Path(repo_root)
    wanted = set(entity_ids) if entity_ids is not None else None
    results: list[ChecksumResult] = []

    for entity in _entities(manifest):
        entity_id = entity["entity_id"]
        if wanted is not None and entity_id not in wanted:
            continue

        recorded = entity.get("sha256")
        path = entity.get("path")

        availability = entity.get("availability")
        if availability == "NOT_RELEASED" and path and recorded:
            target = root / path
            if not target.is_file():
                results.append(ChecksumResult(entity_id, path, "SKIPPED", recorded, None))
                continue
            actual = sha256_file(target)
            status = "REGENERATED_MATCH" if actual == recorded else "REGENERATED_DIFFERS"
            results.append(ChecksumResult(entity_id, path, status, recorded, actual))
            continue
        if availability not in ("IN_REPO", "GITIGNORED") or not path or not recorded:
            results.append(ChecksumResult(entity_id, path, "SKIPPED", recorded, None))
            continue

        target = root / path
        if not target.exists():
            results.append(ChecksumResult(entity_id, path, "MISSING", recorded, None))
            continue

        actual = sha256_file(target)
        status = "MATCH" if actual == recorded else "MISMATCH"
        results.append(ChecksumResult(entity_id, path, status, recorded, actual))

    return results


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


@dataclass
class ManifestReport:
    """Human-readable rollup of a manifest's reproducibility state."""

    manifest_id: str
    summary: dict
    issues: list[IntegrityIssue] = field(default_factory=list)
    checksums: list[ChecksumResult] = field(default_factory=list)

    @property
    def errors(self) -> list[IntegrityIssue]:
        return [i for i in self.issues if i.severity == "ERROR"]

    @property
    def warnings(self) -> list[IntegrityIssue]:
        return [i for i in self.issues if i.severity == "WARNING"]

    def render(self) -> str:
        lines = [
            f"Provenance manifest: {self.manifest_id}",
            "",
            f"  activities            {self.summary['total_activities']}",
            f"  deterministic closure {len(self.summary['deterministic_closure'])}"
            f" ({self.summary['closure_coverage_fraction']:.0%} of replayable activities)",
            f"  boundary activities   {len(self.summary['boundary_activities'])}",
            f"  frozen entities       {len(self.summary['frozen_entities'])}",
            "",
            "  determinism breakdown:",
        ]
        for row in self.summary["activity_counts_by_determinism"]:
            lines.append(f"    {row['determinism']:<32} {row['count']}")

        mismatches = [c for c in self.checksums if c.status == "MISMATCH"]
        missing = [c for c in self.checksums if c.status == "MISSING"]
        matched = [c for c in self.checksums if c.status == "MATCH"]
        lines += [
            "",
            f"  checksums: {len(matched)} match, {len(mismatches)} mismatch, "
            f"{len(missing)} missing",
        ]
        regenerated = [c for c in self.checksums if c.status.startswith("REGENERATED_")]
        if regenerated:
            same = sum(1 for c in regenerated if c.status == "REGENERATED_MATCH")
            lines.append(
                f"  unreleased files found here: {same} match, {len(regenerated) - same} differ"
            )
        lines += [
            "",
            f"  integrity: {len(self.errors)} error(s), {len(self.warnings)} warning(s)",
        ]
        for issue in self.errors + self.warnings:
            lines.append(f"    {issue}")
        return "\n".join(lines)


#: Steps whose output is expected to be the same bytes when they are run again, unless
#: their replay record names another way of comparing.
_BYTE_REPRODUCIBLE = frozenset({"DETERMINISTIC", "SEEDED_STOCHASTIC"})
_NOT_A_STEP = "not a step of this manifest"


def _reference_names(value: Any) -> list[str]:
    """References as strings; a value that is neither a string nor a list is one reference."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


def regenerated_notes(manifest: dict, checksums: Iterable[ChecksumResult]) -> list[str]:
    """One line per ``NOT_RELEASED`` file that was present and hashed (#1794).

    A difference never fails the check, because the file is ``NOT_RELEASED``. The line says
    how the file was generated and, where a difference is unexpected, why (#1804, #1808):

    - the file is frozen, so it cannot be regenerated and a different file is another file;
    - no step generated it, so it is an input;
    - a deterministic or seeded step generated it and its replay is compared byte for byte.

    For a deterministic or seeded step whose replay is compared another way, the line names
    that way and does not call the bytes expected. This function reads text for a warning;
    it must not raise on a manifest the checksum pass accepted.
    """
    entities = {str(e.get("entity_id")): e for e in manifest.get("entities") or []}
    known: dict[str, tuple[str, str]] = {}
    made_by: dict[str, list[str]] = {}
    for activity in manifest.get("activities") or []:
        name = str(activity.get("activity_id") or "an unnamed step")
        kind = str(activity.get("determinism") or "class not recorded")
        method = str((activity.get("replay") or {}).get("comparison_method") or "BYTEWISE")
        known[name] = (kind, method)
        for entity_id in _reference_names(activity.get("generated")):
            listed = made_by.setdefault(entity_id, [])
            if name not in listed:
                listed.append(name)
    notes: list[str] = []
    for result in checksums:
        if result.status == "REGENERATED_MATCH":
            notes.append(
                f"[INFO] REGENERATED_MATCH {result.entity_id}: {result.path} equals the "
                "recorded file"
            )
        elif result.status == "REGENERATED_DIFFERS":
            entity = entities.get(str(result.entity_id), {})
            names = list(made_by.get(str(result.entity_id), []))
            for name in _reference_names(entity.get("generated_by")):
                if name not in names:
                    names.append(name)
            steps = [(name, *known.get(name, (_NOT_A_STEP, ""))) for name in names]
            if steps:
                origin = "it was generated by " + " and ".join(
                    f"{name} ({kind})" for name, kind, _ in steps)
            else:
                origin = "the manifest names no step that generated it"
            exact = [method for _, kind, method in steps if kind in _BYTE_REPRODUCIBLE]
            if entity.get("frozen"):
                reason = ("; it is frozen, so it cannot be regenerated and a different file "
                          "here is worth a look")
            elif not steps:
                reason = "; it is an input, so a different file here is worth a look"
            elif "BYTEWISE" in exact:
                reason = "; its step is expected to give the same bytes, so it is worth a look"
            elif exact:
                reason = (f"; its replay is compared by {' and '.join(sorted(set(exact)))}, "
                          "so it need not be the same bytes")
            else:
                reason = ""
            notes.append(
                f"[WARNING] REGENERATED_DIFFERS {result.entity_id}: {result.path} differs "
                f"from the recorded file; {origin}. A NOT_RELEASED file never fails this check"
                + reason
            )
    return notes


def report(manifest: dict, repo_root: str | Path) -> ManifestReport:
    """Assemble a full report for a manifest."""
    return ManifestReport(
        manifest_id=manifest.get("manifest_id", "<unknown>"),
        summary=summarize_reproducibility(manifest),
        issues=check_manifest_integrity(manifest),
        checksums=verify_entity_checksums(manifest, repo_root),
    )


@dataclass(frozen=True)
class MissingVerdict:
    """How a set of absent checksummed artifacts should be read.

    An unbuilt workspace and a lost artifact both surface as ``MISSING``, and treating them
    alike makes the check unusable: ``outputs/`` is gitignored, so a fresh clone or any CI
    checkout is missing all 67 entities recorded under it. Failing there would train everyone
    to ignore the result — the same way #109's always-passing figure gate did, in reverse.

    The discriminator is siblings. If EVERY checksummed entity under a root is absent, the
    workspace was never built and nothing was lost. If some are absent while their siblings
    are present, something that existed is gone, and that is the case #111 is about.

    Only files the manifest expects are siblings. A file a deposit copy marks
    ``NOT_RELEASED`` that a reader has regenerated (status ``REGENERATED_MATCH`` or
    ``REGENERATED_DIFFERS``, #1794) is left out: finding it says nothing about whether the
    deposit was downloaded.
    """

    lost: tuple  # entity ids that vanished from a populated tree — a real failure
    unbuilt_roots: tuple  # roots absent in their entirety — expected on a fresh clone

    @property
    def failed(self) -> bool:
        return bool(self.lost)


def classify_missing(checksums) -> MissingVerdict:
    """Split absent artifacts into 'lost' and 'workspace never built'.

    >>> from collections import namedtuple
    >>> C = namedtuple("C", "entity_id path status")
    >>> # one gone, a sibling still present -> lost
    >>> v = classify_missing([C("a", "outputs/x/1.tsv", "MISSING"),
    ...                       C("b", "outputs/x/2.tsv", "MATCH")])
    >>> v.lost, v.unbuilt_roots, v.failed
    (('a',), (), True)
    >>> # the whole root absent -> unbuilt, not a failure
    >>> v = classify_missing([C("a", "outputs/x/1.tsv", "MISSING"),
    ...                       C("b", "outputs/x/2.tsv", "MISSING")])
    >>> v.lost, v.unbuilt_roots, v.failed
    ((), ('outputs',), False)
    """
    from pathlib import PurePath

    by_root: dict = {}
    for c in checksums:
        if c.status not in ("MISSING", "MATCH", "MISMATCH") or not c.path:
            continue
        root = PurePath(c.path).parts[0]
        by_root.setdefault(root, []).append(c)

    lost: list[str] = []
    unbuilt: list[str] = []
    for root, entries in sorted(by_root.items()):
        absent = [e for e in entries if e.status == "MISSING"]
        if not absent:
            continue
        # A root is only ever "not yet built" if it is a DIRECTORY. A path with a single
        # component is a file at the repository root (input_data_manifest.json, uv.lock);
        # the repository always exists, so such a file cannot be unbuilt — it either exists
        # or was lost. Without this the file becomes its own root, "all entities under it
        # are missing" is trivially true, and a vanished curated-input manifest PASSES —
        # the exact #111 defect, reproduced inside its own fix (#185).
        is_directory_root = all(len(PurePath(e.path).parts) >= 2 for e in entries)
        if is_directory_root and len(absent) == len(entries):
            unbuilt.append(root)
        else:
            lost.extend(e.entity_id for e in absent)
    return MissingVerdict(tuple(lost), tuple(unbuilt))

"""Explicit, hash-pinned selection of curated ingredient evidence.

Historical annotations remain replay inputs. A retrieved paper, legacy lexical
verdict, recipe dose, or scoped observation is never implicitly a growth bound.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


SCOPE_FIELDS = frozenset(
    {
        "element",
        "chemical_form",
        "organism",
        "strain",
        "genotype",
        "endpoint",
        "concentration_basis",
        "units",
        "conditions",
    }
)
PRIMARY_EXTENTS = frozenset({"primary_full_text", "primary_abstract", "primary_protocol"})
DISPOSITIONS = frozenset(
    {
        "retain_scoped",
        "revise_scoped",
        "exclude_conflict",
        "exclude_unsupported",
        "exclude_unresolved",
        "secondary_context",
        "exclude_pending_primary_review",
    }
)
AUDIT_OUTCOMES = frozenset({"VERIFIED", "QUALIFIED", "CONTRADICTED", "UNSUPPORTED", "UNRESOLVED"})


class CorpusError(ValueError):
    """A corpus selection, lineage record, or evidence assertion is invalid."""


class EvidenceExcluded(CorpusError):
    """Evidence does not authorize the requested scientific use."""


def json_bytes(value: Any) -> bytes:
    """Encode deterministic UTF-8 JSON without run-time metadata."""
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def _review_dependency_pins(value: Any) -> dict[str, dict[str, str]]:
    """Validate portable dependency declarations before any filesystem access."""
    if not isinstance(value, list):
        raise CorpusError("Corpus review dependencies must be a list")
    pins: dict[str, dict[str, str]] = {}
    for item in value:
        if not isinstance(item, dict):
            raise CorpusError("Corpus review dependency must be an object")
        name, digest, kind = (item.get(k) for k in ("path", "sha256", "kind"))
        if (
            not isinstance(name, str)
            or not name
            or "\x00" in name
            or "\\" in name
            or Path(name).is_absolute()
            or name in pins
        ):
            raise CorpusError("Corpus review dependency path is invalid or duplicated")
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise CorpusError("Corpus review dependency needs a lowercase SHA-256")
        if not isinstance(kind, str) or kind not in {"followup", "prior_curation"}:
            raise CorpusError("Unknown corpus review dependency kind")
        pins[name] = {"sha256": digest, "kind": kind}
    return pins


def _read_review_dependencies(directory: Path, declarations: Any) -> dict[str, bytes]:
    """Read pinned review records only within the selected corpus family."""
    inputs: dict[str, bytes] = {}
    for name, pin in _review_dependency_pins(declarations).items():
        try:
            path = (directory / name).resolve()
            if not path.is_relative_to(directory.parent.resolve()):
                raise CorpusError("Corpus review dependency escapes its version family")
            raw = path.read_bytes()
        except (OSError, RuntimeError, ValueError) as exc:
            raise CorpusError(f"Cannot read corpus review dependency: {name}") from exc
        if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise CorpusError(f"Corpus review dependency SHA-256 mismatch: {name}")
        inputs[name] = raw
    return inputs


def _review_records(raw: bytes, name: str) -> dict[int, dict[str, Any]]:
    """Decode each unique row record instead of trusting its file hash alone."""
    try:
        document = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise CorpusError(f"Invalid JSON in corpus review dependency: {name}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("rows"), list):
        raise CorpusError(f"Corpus review dependency requires row records: {name}")
    records: dict[int, dict[str, Any]] = {}
    for record in document["rows"]:
        if not isinstance(record, dict):
            raise CorpusError(f"Malformed corpus review row: {name}")
        row_id = record.get("row_id")
        if type(row_id) is not int or not 1 <= row_id <= 403 or row_id in records:
            raise CorpusError(f"Invalid or duplicated corpus review row identity: {name}")
        records[row_id] = record
    return records


def _resolve_review_link(
    link: Any,
    row_id: int,
    kind: str,
    hash_field: str,
    pins: Mapping[str, dict[str, str]],
    records: Mapping[str, dict[int, dict[str, Any]]],
) -> dict[str, Any]:
    """Resolve a row link against the same pinned historical row."""
    if not isinstance(link, dict):
        raise CorpusError("Corpus review row link must be an object")
    name = link.get("review_record")
    if not isinstance(name, str) or name not in pins or pins[name]["kind"] != kind:
        raise CorpusError("Corpus review row link identifies an undeclared dependency")
    if link.get("review_file_sha256") != pins[name]["sha256"]:
        raise CorpusError("Corpus review row link has a mismatched file hash")
    record = records[name].get(row_id)
    if record is None or type(link.get("row_id")) is not int or link["row_id"] != row_id:
        raise CorpusError("Corpus review row link must resolve to the same historical row")
    if link.get(hash_field) != hashlib.sha256(json_bytes(record)).hexdigest():
        raise CorpusError("Corpus review row link has a mismatched record hash")
    return record


def _validate_row_review_evidence(
    row: Mapping[str, Any], record: Mapping[str, Any], prior: Mapping[str, Any]
) -> None:
    """Bind adopted evidence to the explicit row-level adoption judgment.

    A free-text access narrative is not parsed into an evidence tier. The
    reviewed adoption tuple is the authority; its raw inspected-extent narrative
    and source/locator/paraphrase must remain linked to that same reviewed row.
    """
    bindings = record.get("adoption_evidence")
    if not isinstance(bindings, list):
        raise CorpusError("Corpus review evidence requires explicit adoption bindings")
    reviewed_sources = {source["source_id"]: source for source in record["sources"]}
    prior_evidence = [
        {"claim_id": claim["id"], "evidence": evidence}
        for claim in prior.get("claims", [])
        for evidence in claim["evidence"]
    ]
    expected = []
    for binding in bindings:
        if not isinstance(binding, dict) or set(binding) != {"claim_id", "evidence", "basis"}:
            raise CorpusError("Malformed corpus review evidence binding")
        evidence, basis = binding["evidence"], binding["basis"]
        if not isinstance(evidence, dict) or not isinstance(basis, dict):
            raise CorpusError("Malformed corpus review evidence or inspection basis")
        if not isinstance(binding["claim_id"], str) or not isinstance(
            evidence.get("source_id"), str
        ):
            raise CorpusError("Malformed corpus review evidence claim/source identity")
        item = {"claim_id": binding["claim_id"], "evidence": evidence}
        if basis.get("kind") == "followup_review":
            source = reviewed_sources.get(evidence.get("source_id"))
            if source is None or basis.get("inspected_extent") != source["extent"]:
                raise CorpusError("Corpus review evidence has an unrelated inspected extent")
            for evidence_key, source_key in (
                ("locator", "locator"),
                ("paraphrase", "evidence_summary"),
                ("source_url", "url"),
            ):
                if evidence.get(evidence_key) != source.get(source_key):
                    raise CorpusError("Corpus review evidence does not match its located source")
        elif basis.get("kind") == "prior_curation":
            if item not in prior_evidence:
                raise CorpusError("Corpus review evidence differs from the reconfirmed prior item")
        else:
            raise CorpusError("Unknown corpus review evidence inspection basis")
        expected.append(item)
    actual = [
        {"claim_id": claim["id"], "evidence": evidence}
        for claim in row.get("claims", [])
        for evidence in claim["evidence"]
    ]
    if Counter(json_bytes(item) for item in actual) != Counter(
        json_bytes(item) for item in expected
    ):
        raise CorpusError("Corpus review evidence differs from its explicit row-level adoption")


def _validate_review_links(document: Mapping[str, Any], inputs: Mapping[str, bytes]) -> None:
    """Enforce semantic review lineage for both producer and runtime consumers."""
    pins = _review_dependency_pins(document.get("review_dependencies", []))
    if set(inputs) != set(pins):
        raise CorpusError("Corpus review dependency bytes are missing or unexpected")
    records: dict[str, dict[int, dict[str, Any]]] = {}
    followups: dict[int, dict[str, Any]] = {}
    for name, pin in pins.items():
        if (
            hashlib.sha256(inputs[name]).hexdigest() != pin["sha256"]
            or document.get("input_sha256", {}).get(name) != pin["sha256"]
        ):
            raise CorpusError("Corpus review dependency input hash is inconsistent")
        records[name] = _review_records(inputs[name], name)
        if pin["kind"] == "followup":
            if set(records[name]) & set(followups):
                raise CorpusError("Corpus review row occurs in multiple follow-up dependencies")
            followups.update(records[name])

    sources = {source["source_id"]: source for source in document.get("sources", [])}
    expected_sources: dict[str, dict[str, Any]] = {}
    for row in document["rows"]:
        row_id = row["row_id"]
        prior_links = [value for key, value in row.items() if key.startswith("prior_curation_")]
        if row_id not in followups:
            if "followup_review" in row or prior_links:
                raise CorpusError("Corpus review row links have no declared follow-up record")
            continue
        record = _resolve_review_link(
            row.get("followup_review"), row_id, "followup", "record_sha256", pins, records
        )
        if len(prior_links) != 1:
            raise CorpusError("Corpus review amendment requires one prior-curation row link")
        prior = _resolve_review_link(
            prior_links[0], row_id, "prior_curation", "row_sha256", pins, records
        )
        for key, original_key in (
            ("ingredient", "ingredient"),
            ("property", "property"),
            ("original_claim", "full_value"),
            ("original_doi", "doi"),
        ):
            if record.get(key) != row["original"][original_key]:
                raise CorpusError("Corpus review record does not match its historical assertion")
        reviewed_sources = record.get("sources")
        if not isinstance(reviewed_sources, list):
            raise CorpusError("Corpus review sources must be a list")
        row_source_ids: set[str] = set()
        for source in reviewed_sources:
            if not isinstance(source, dict) or not all(
                isinstance(source.get(k), str) and source[k]
                for k in ("source_id", "title", "url", "extent", "locator")
            ):
                raise CorpusError("Malformed corpus review source record")
            source_id = source["source_id"]
            declared = sources.get(source_id)
            if declared is None or source_id in row_source_ids:
                raise CorpusError("Corpus review source identity is missing or duplicated")
            row_source_ids.add(source_id)
            if any(source.get(k, "") != declared.get(k, "") for k in ("doi", "title", "url")):
                raise CorpusError("Corpus review source bibliographic identity is inconsistent")
            expected = expected_sources.setdefault(
                source_id,
                {"rows": [], "extents": set(), "file": row["followup_review"]["review_record"]},
            )
            if expected["file"] != row["followup_review"]["review_record"]:
                raise CorpusError("Corpus review source spans ambiguous review dependencies")
            expected["rows"].append(row_id)
            expected["extents"].add(source["extent"])
        for claim in row.get("claims", []):
            for evidence in claim["evidence"]:
                cited = sources[evidence["source_id"]]
                if "followup_rows" in cited and evidence["source_id"] not in row_source_ids:
                    raise CorpusError("Corpus review evidence source is unrelated to its row")
        _validate_row_review_evidence(row, record, prior)

    for source_id, source in sources.items():
        association = expected_sources.get(source_id)
        if association is None:
            if any(k in source for k in ("review_record", "review_file_sha256", "followup_rows")):
                raise CorpusError("Corpus review source link has no associated review record")
            continue
        name = source.get("review_record")
        if (
            name != association["file"]
            or source.get("review_file_sha256") != pins[association["file"]]["sha256"]
        ):
            raise CorpusError("Corpus review source link identifies an undeclared file or hash")
        rows = source.get("followup_rows")
        if (
            not isinstance(rows, list)
            or any(type(row_id) is not int for row_id in rows)
            or sorted(rows) != association["rows"]
        ):
            raise CorpusError("Corpus review source row associations are inconsistent")
        extents = source.get("followup_review_extents")
        if (
            not isinstance(extents, list)
            or any(not isinstance(extent, str) for extent in extents)
            or set(extents) != association["extents"]
        ):
            raise CorpusError("Corpus review source extents are inconsistent")


def validate_claim(claim: Mapping[str, Any]) -> None:
    """Reject identity-only evidence and unlicensed promotion to constraints."""
    if claim.get("support") not in {"primary", "secondary"}:
        raise CorpusError("Scientific support must be primary or explicitly secondary")
    if not claim.get("id") or not claim.get("statement") or not claim.get("property"):
        raise CorpusError("Claim identity, statement and corrected property are required")
    scope = claim.get("scope", {})
    if set(scope) != SCOPE_FIELDS or any(not isinstance(v, str) or not v for v in scope.values()):
        raise CorpusError("All scope dimensions need explicit values, including unknowns")
    uses = set(claim.get("permitted_uses", []))
    # This schema version deliberately has no numeric-constraint authorization.
    # Adding it requires a new schema and independent bound/endpoint validation.
    allowed = (
        {"description", "scoped_observation"} if claim["support"] == "primary" else {"background"}
    )
    if not uses or not uses <= allowed:
        raise CorpusError("This evidence schema does not authorize a numeric constraint")
    evidence = claim.get("evidence", [])
    if not evidence:
        raise CorpusError("An adopted claim requires located evidence")
    for item in evidence:
        if not all(
            item.get(k) for k in ("source_id", "locator", "paraphrase", "extent", "relation")
        ):
            raise CorpusError("Evidence requires source identity, extent, relation and locator")
        if item["relation"] != "supports":
            raise CorpusError("A counterexample/context citation cannot support an adopted claim")
        if claim["support"] == "primary" and item["extent"] not in PRIMARY_EXTENTS:
            raise CorpusError("Metadata and secondary text are not primary scientific support")
        if claim["support"] == "secondary" and item["extent"] != "secondary":
            raise CorpusError("Secondary context must identify its actual evidence extent")


def validate_ledger(
    document: Mapping[str, Any], *, review_inputs: Mapping[str, bytes] | None = None
) -> None:
    """Validate complete historical accounting and each adopted claim's lineage."""
    if document.get("schema_version") != 1 or not document.get("version"):
        raise CorpusError("Unsupported corpus schema or missing version")
    rows = document.get("rows", [])
    if [row.get("row_id") for row in rows] != list(range(1, 404)):
        raise CorpusError(
            "The ledger must contain each historical row 1..403 exactly once, in order"
        )
    # Sequential ids prove numbering, not coverage: two rows may describe the SAME
    # historical cell while the sequence stays intact, silently dropping the cell they
    # no longer cover from the overlay and from the remaining-evidence register. The
    # historical identity of a row is its (ingredient, property) pair, so that pair is
    # what has to be unique.
    cells = [
        (row.get("original", {}).get("ingredient"), row.get("original", {}).get("property"))
        for row in rows
    ]
    if len(set(cells)) != len(cells):
        duplicated = sorted({cell for cell in cells if cells.count(cell) > 1})
        raise CorpusError(
            "Each historical (ingredient, property) cell must appear exactly once; "
            f"duplicated: {duplicated}"
        )
    sources = {s["source_id"]: s for s in document.get("sources", [])}
    if len(sources) != len(document.get("sources", [])):
        raise CorpusError("Duplicate source identities")
    claim_ids: set[str] = set()
    for row in rows:
        if row.get("disposition") not in DISPOSITIONS or not row.get("reviewed_at"):
            raise CorpusError(f"Missing implementation disposition for row {row['row_id']}")
        if row.get("prior_audit", {}).get("outcome") not in AUDIT_OUTCOMES:
            raise CorpusError("Prior source review must remain separate from implementation")
        original = row.get("original", {})
        if not all(
            k in original
            for k in ("ingredient", "property", "value", "full_value", "doi", "legacy_label")
        ):
            raise CorpusError("Historical identity and full value are required")
        if not original["full_value"] or not row.get("exclusion_reason"):
            raise CorpusError("Full claim and numeric exclusion reason are required")
        for claim in row.get("claims", []):
            validate_claim(claim)
            if claim["id"] in claim_ids or not claim["id"].startswith(f"{row['row_id']}."):
                raise CorpusError("Duplicate or incorrectly linked claim identity")
            claim_ids.add(claim["id"])
            for evidence in claim["evidence"]:
                source = sources.get(evidence["source_id"])
                if not source or not source.get("identity_confirmed") or not source.get("title"):
                    raise CorpusError("An adopted claim needs a resolved bibliographic identity")
                if evidence.get("artifact_sha256"):
                    if not any(
                        a["name"] == evidence.get("artifact_name")
                        and a["sha256"] == evidence["artifact_sha256"]
                        for a in source["artifacts"]
                    ):
                        raise CorpusError("Evidence artifact does not match its source record")
                elif not evidence.get("access_limitation"):
                    raise CorpusError(
                        "Evidence needs an artifact hash or an explicit access limitation"
                    )
        if row["disposition"].startswith("exclude_") and row.get("claims"):
            raise CorpusError("Excluded rows must not carry adopted claims")
        if not row.get("claims") and not row.get("evidence_gaps"):
            raise CorpusError("Excluded assertions require an explicit remaining evidence gap")
        if not row.get("searches_and_access") or not row.get("evidence_resolution"):
            raise CorpusError("Scientific resolution and access attempts must remain explicit")
    _validate_review_links(document, review_inputs or {})


@dataclass(frozen=True)
class CorpusSelection:
    """A prospective selection requires both a version and the expected ledger hash."""

    directory: Path
    version: str
    ledger_sha256: str

    def load(self) -> CuratedCorpus:
        """Load only the requested corpus; missing or altered files always raise."""
        raw = (self.directory / "ledger.json").read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != self.ledger_sha256:
            raise CorpusError("Selected ledger SHA-256 mismatch")
        document = json.loads(raw)
        if document.get("version") != self.version:
            raise CorpusError("Selected corpus version mismatch")
        review_inputs = _read_review_dependencies(
            self.directory, document.get("review_dependencies", [])
        )
        validate_ledger(document, review_inputs=review_inputs)
        return CuratedCorpus(self, document)


class CuratedCorpus:
    """Validated evidence with explicit exclusion and scope-aware access."""

    def __init__(self, selection: CorpusSelection, document: dict[str, Any]):
        self.selection = selection
        self._document = copy.deepcopy(document)

    @property
    def rows(self) -> list[dict[str, Any]]:
        """Return independent records so callers cannot mutate validated evidence."""
        return copy.deepcopy(self._document["rows"])

    @property
    def provenance(self) -> dict[str, Any]:
        """Return portable identity of the selected scientific inputs."""
        return {
            "corpus_version": self.selection.version,
            "ledger_sha256": self.selection.ledger_sha256,
            "historical_csv_sha256": self._document["historical_csv_sha256"],
            "schema_version": 1,
        }

    def row(self, row_id: int) -> dict[str, Any]:
        """Get a complete original row and its correction lineage."""
        if not 1 <= row_id <= len(self._document["rows"]):
            raise CorpusError(f"Unknown historical row: {row_id}")
        return copy.deepcopy(self._document["rows"][row_id - 1])

    def historical_bytes(self) -> bytes:
        """Read the separately retained historical input for explicit replay."""
        raw = (self.selection.directory / "historical.csv").read_bytes()
        if hashlib.sha256(raw).hexdigest() != self._document["historical_csv_sha256"]:
            raise CorpusError("Historical replay input SHA-256 mismatch")
        return raw

    def require(self, row_id: int, *, use: str, scope: Mapping[str, str]) -> list[dict[str, Any]]:
        """Require an authorized use at the complete, exact recorded scope.

        No inference is made from ingredient names, taxonomic similarity, missing
        context, or paper retrieval. Description returns the scope with the claim;
        applying an observation additionally requires every scope dimension.
        """
        row = self.row(row_id)
        authorized = [c for c in row["claims"] if use in c["permitted_uses"]]
        if not authorized:
            raise EvidenceExcluded(f"row {row_id}: {use} excluded: {row['exclusion_reason']}")
        matches = [
            c
            for c in authorized
            if (
                (use in {"description", "background"} or dict(scope) == c["scope"])
                and all(c["scope"].get(k) == v for k, v in scope.items())
            )
        ]
        if not matches:
            raise EvidenceExcluded(f"row {row_id}: scope mismatch for {use}")
        return matches

    def concentration_result(self, ingredients: list[str]) -> dict[str, Any]:
        """Report missing admissible bounds without consulting a legacy cache."""
        from microgrowagents.failures import report_degraded_operation

        records = []
        for ingredient in ingredients:
            rows = [r for r in self._document["rows"] if r["original"]["ingredient"] == ingredient]
            reasons = [{"row_id": r["row_id"], "reason": r["exclusion_reason"]} for r in rows]
            message = (
                f"{ingredient}: no admissible concentration constraints in {self.selection.version}"
                if rows
                else f"{ingredient}: no exact ingredient match in {self.selection.version}"
            )
            failure = report_degraded_operation(
                "corpus_constraint_admission",
                EvidenceExcluded(message),
                ingredient=ingredient,
                reasons=reasons,
                **self.provenance,
            )
            records.append(
                {
                    "name": ingredient,
                    "concentration_low": None,
                    "concentration_high": None,
                    "unit": None,
                    "status": "excluded",
                    "reason": message,
                    "excluded_row_ids": [r["row_id"] for r in rows],
                    "exclusions": reasons,
                    "diagnostic": failure.as_dict(),
                }
            )
        return {
            "success": False,
            "status": "excluded",
            "data": records,
            "error": "Concentration prediction excluded: no admissible bounds in selected corpus",
            "corpus_provenance": self.provenance,
        }


def build_overlay(corpus: CuratedCorpus) -> bytes:
    """Derive the prospective retrieval view without dropping excluded rows."""
    return json_bytes(
        {
            "provenance": corpus.provenance,
            "constraint_claims": [],
            "rows": [
                {
                    "row_id": row["row_id"],
                    "ingredient": row["original"]["ingredient"],
                    "original_property": row["original"]["property"],
                    "disposition": row["disposition"],
                    "claims": row["claims"],
                    "numeric_exclusion_reason": row["exclusion_reason"],
                }
                for row in corpus.rows
            ],
        }
    )


def build_bundle(directory: Path, *, check: bool = False) -> dict[str, str]:
    """Build or verify the versioned view from portable, reviewed scientific inputs.

    Source review is a separate, explicit input; this operation does not promote
    audit verdicts or retrieve papers. Existing historical bytes are only read.
    """
    inputs = {
        name: (directory / name).read_bytes()
        for name in (
            "historical_rows.json",
            "source_records.json",
            "curation.json",
            "historical.csv",
            "conversion_checks.json",
        )
    }
    inventory = json.loads(inputs["historical_rows.json"])
    review = json.loads(inputs["curation.json"])
    dependencies = review.get("review_dependencies", [])
    review_inputs = _read_review_dependencies(directory, dependencies)
    inputs.update(review_inputs)
    original_rows = inventory["rows"]
    decisions = review["rows"]
    if [r["row_id"] for r in original_rows] != [r["row_id"] for r in decisions]:
        raise CorpusError("Curation and historical row identities differ")
    historical_hash = hashlib.sha256(inputs["historical.csv"]).hexdigest()
    if historical_hash != inventory["historical_csv_sha256"]:
        raise CorpusError("Historical input changed; do not regenerate over it")
    document = {
        "schema_version": 1,
        "version": review["version"],
        "review_method": review["review_method"],
        "historical_csv_sha256": historical_hash,
        "frozen_inputs": inventory["frozen_inputs"],
        "audit_artifacts": inventory["audit_artifacts"],
        "input_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in inputs.items()},
        "sources": json.loads(inputs["source_records.json"])["sources"],
        "rows": [{**original, **decision} for original, decision in zip(original_rows, decisions)],
    }
    if dependencies:
        document["review_dependencies"] = dependencies
    validate_ledger(document, review_inputs=review_inputs)
    ledger = json_bytes(document)
    digest = hashlib.sha256(ledger).hexdigest()
    corpus = CuratedCorpus(CorpusSelection(directory, review["version"], digest), document)
    gaps = [
        {
            "row_id": r["row_id"],
            "ingredient": r["original"]["ingredient"],
            "property": r["original"]["property"],
            "original_doi": r["original"]["doi"],
            "prior_outcome": r["prior_audit"]["outcome"],
            "disposition": r["disposition"],
            "evidence_resolution": r["evidence_resolution"],
            "missing_evidence": r["evidence_gaps"],
            "searches_and_access": r["searches_and_access"],
            "prospective_constraint_exclusion": r["exclusion_reason"],
        }
        for r in corpus.rows
        if r["evidence_gaps"]
    ]
    transition: dict[str, dict[str, int]] = {}
    for outcome in sorted(AUDIT_OUTCOMES):
        transition[outcome] = dict(
            sorted(
                Counter(
                    r["disposition"] for r in corpus.rows if r["prior_audit"]["outcome"] == outcome
                ).items()
            )
        )
    outputs = {
        "ledger.json": ledger,
        "overlay.json": build_overlay(corpus),
        "remaining_evidence.json": json_bytes({"provenance": corpus.provenance, "rows": gaps}),
    }
    outputs["manifest.json"] = json_bytes(
        {
            "schema_version": 1,
            "version": review["version"],
            "ledger_sha256": digest,
            "inputs": document["input_sha256"],
            "outputs": {k: hashlib.sha256(v).hexdigest() for k, v in outputs.items()},
            "row_count": len(corpus.rows),
            "claim_count": sum(len(r["claims"]) for r in corpus.rows),
            "dispositions": dict(sorted(Counter(r["disposition"] for r in corpus.rows).items())),
            "transition": transition,
            "rows_with_evidence_gaps": len(gaps),
            "constraint_admissible_rows": 0,
        }
    )
    for name, raw in outputs.items():
        path = directory / name
        if check:
            if path.read_bytes() != raw:
                raise CorpusError(f"Generated corpus artifact is stale: {name}")
        else:
            path.write_bytes(raw)
    return {k: hashlib.sha256(v).hexdigest() for k, v in outputs.items()}


def _positive_finite(value: float, name: str) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")


def elemental_mg_l_to_um(mg_per_l: float, atomic_mass: float) -> float:
    """Convert elemental mass per litre to micromolar elemental metal."""
    _positive_finite(atomic_mass, "atomic_mass")
    if not math.isfinite(mg_per_l) or mg_per_l < 0:
        raise ValueError("mg_per_l must be finite and nonnegative")
    return mg_per_l * 1000 / atomic_mass


def salt_stock_to_um(
    stock_mg_l: float,
    hydrate_molar_mass: float,
    aliquot_ml: float,
    final_volume_ml: float,
) -> float:
    """Convert the specified hydrate stock and dilution to final salt micromolarity.

    The final volume includes the aliquot. This is salt formula-unit concentration;
    elemental equivalents require the formula's explicit metal stoichiometry.
    """
    _positive_finite(aliquot_ml, "aliquot_ml")
    _positive_finite(final_volume_ml, "final_volume_ml")
    if aliquot_ml > final_volume_ml:
        raise ValueError("Aliquot cannot exceed final volume")
    return elemental_mg_l_to_um(stock_mg_l, hydrate_molar_mass) * aliquot_ml / final_volume_ml

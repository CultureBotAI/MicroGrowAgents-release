"""Prepare a privacy derivative without changing the pinned Nd-PQQ source (#966)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import TypedDict

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode


ORIGINAL_PATH = Path("data/references/nd_pqq_precipitation_reference.yaml")
ORIGINAL_SHA256 = "5736cfce04707a1b7b5dc31be5f4fce86f5ae8a8024cdc881e4348c7696c5779"
DERIVATIVE_PATH = Path("data/references/redacted/nd_pqq_precipitation_reference.redacted.yaml")
RECORD_PATH = Path("data/references/redacted/redaction.json")
REDACTED_FIELDS = [
    "header_comments", "abstract_excerpt.annotation", "provenance.entered_project_via",
    "provenance.raised_by", "provenance.note",
]


class DerivativeRecord(TypedDict):
    """Hashes and field keys identify the derivation without private values."""

    original_path: str
    original_sha256: str
    derivative_path: str
    derivative_sha256: str
    redacted_fields: list[str]


def _mapping(node: Node | None) -> dict[str, Node]:
    if not isinstance(node, MappingNode):
        raise ValueError("Expected the pinned reference mapping structure")
    result: dict[str, Node] = {}
    for key, value in node.value:
        if not isinstance(key, ScalarNode) or key.value in result:
            raise ValueError("Expected unique scalar reference keys")
        result[key.value] = value
    return result


def _scalar(nodes: dict[str, Node], name: str) -> ScalarNode:
    node = nodes.get(name)
    if not isinstance(node, ScalarNode):
        raise ValueError(f"Expected the pinned scalar field: {name}")
    return node


def redact_document(text: str) -> str:
    """Replace only private metadata, preserving the public quotation and science."""
    document = yaml.compose(text, Loader=yaml.SafeLoader)
    fields = _mapping(document)
    provenance = _mapping(fields.get("provenance"))
    excerpt = _scalar(fields, "abstract_excerpt")
    lines = excerpt.value.splitlines()
    if len(lines) != 2 or not (lines[0].startswith('"') and lines[0].endswith('"')):
        raise ValueError("Expected a quoted scientific excerpt followed by its annotation")
    quotation = lines[0]
    replacements = {
        "entered_project_via": "Raised by a project collaborator by email.",
        "raised_by": "A project collaborator.",
        "note": "Identifying correspondence details withheld for privacy; scientific content retained.",
    }
    assert document is not None
    spans = [(0, document.start_mark.index,
              "# Privacy derivative of the pinned Nd-PQQ reference.\n"
              "# Identifying correspondence details are withheld.\n"
              "# The original stays private and unchanged; see redaction.json.\n\n")]
    for name, neutral in replacements.items():
        node = _scalar(provenance, name)
        suffix = "\n" if text[node.start_mark.index:node.end_mark.index].endswith("\n") else ""
        spans.append((node.start_mark.index, node.end_mark.index, json.dumps(neutral) + suffix))
    neutral_annotation = (
        "Quoted from the article's graphical abstract; raised by a project collaborator by email."
    )
    spans.append((excerpt.start_mark.index, excerpt.end_mark.index,
                  f"|-\n  {quotation}\n  {neutral_annotation}\n"))
    result = text
    for start, end, replacement in sorted(spans, reverse=True):
        result = result[:start] + replacement + result[end:]
    after = _scalar(_mapping(yaml.compose(result, Loader=yaml.SafeLoader)), "abstract_excerpt")
    if after.value.splitlines()[0].encode("utf-8") != quotation.encode("utf-8"):
        raise ValueError("Redaction must preserve the scientific quotation byte-for-byte")
    return result


def _refuse_occupied_outputs(root: Path) -> None:
    for relative in (DERIVATIVE_PATH, RECORD_PATH):
        current = root
        for component in ("", *relative.parts[:-1]):
            current /= component
            if current.is_symlink():
                raise FileExistsError(f"Refusing a symlink in the output directory: {current}")
        target = root / relative
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Refusing to overwrite an existing redaction artifact: {target}")


def prepare_derivative(source: Path, root: Path) -> DerivativeRecord:
    """Verify the exact source pin, then exclusively create the derivative and record."""
    original = source.read_bytes()
    source_hash = hashlib.sha256(original).hexdigest()
    if source_hash != ORIGINAL_SHA256:
        raise ValueError("Refusing redaction: source does not match the pinned original")
    redacted = redact_document(original.decode("utf-8")).encode("utf-8")
    record: DerivativeRecord = {
        "original_path": str(ORIGINAL_PATH),
        "original_sha256": source_hash,
        "derivative_path": str(DERIVATIVE_PATH),
        "derivative_sha256": hashlib.sha256(redacted).hexdigest(),
        "redacted_fields": list(REDACTED_FIELDS),
    }
    _refuse_occupied_outputs(root)
    derivative = root / DERIVATIVE_PATH
    derivative.parent.mkdir(parents=True, exist_ok=True)
    with derivative.open("xb") as stream:
        stream.write(redacted)
    with (root / RECORD_PATH).open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    return record


def main() -> int:
    """Prepare local review files only; this command never uploads or edits originals."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Read-only pinned private source")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="Destination worktree; existing artifacts are never overwritten")
    args = parser.parse_args()
    record = prepare_derivative(args.source, args.root)
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Show that the manifest changes of #2075 are exactly the intended records, and nothing else.

Purpose: evidence for re-pinning SEMANTIC_GOLDEN in tests/test_provenance_builder_modules.py
after #2075 brought the structured instrument and modality records in line with the
operator's answers of 2026-12-10 and 2026-12-11 (docs/EXPERIMENTALIST_QS_RESOLVED.md,
section 0h), and after the review fixes of #2095, #2104-#2107, #2114 and #2115.

Both modes build in memory with a read-only hash cache. Besides the four manifests of
``build_all()``, both build round 3 (``build_round3``), which the orchestrator does not
release and SEMANTIC_GOLDEN does not pin.

``--dump PATH``     run at the base commit: writes, for every built manifest, the exact
                    text SEMANTIC_GOLDEN's digest hashes (the YAML of its semantic content).
``--compare PATH``  run at the head:
  - recomputes every base digest from the dumped text and requires it to equal the base
    pin, and round 3's to equal the digest a --dump at the base commit gave. An edited
    dump fails here (#2109);
  - requires every (record, field path) in EXPECTED to differ between base and head, so an
    intended change that did not happen fails (#2109);
  - masks exactly those paths on both sides, then requires the rest to serialize
    identically. Record order and value types count, so a reordered list, or 1 where true
    stood, fails (#2109);
  - requires the head digests to equal the current SEMANTIC_GOLDEN.
It prints field paths only, never values (#2111).

Limits: round 3's base digest is the one a --dump at the base commit gave; round 3 has no
pin in the test suite, so rerunning --dump at the base commit is the way to check it.
Fields the semantic digest leaves out (generated_at, agent:mga's checkout-dependent fields,
entity checksums, the reference hashes of the round files) are not compared, as in the pins.

Input:  the working tree; at --compare, the dump written at the base commit.
Output: printed paths and digests; exit 1 if any check fails.
Serves: #2075, #2095 and the review issues above. Date: 2026-12-12.
Reproduce: at the base commit, copy this script in and run --dump; at the head, --compare.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.provenance import builder  # noqa: E402
from microgrowagents.provenance.builder.runtime import read_only_hash_cache  # noqa: E402
from tests.test_provenance_builder_modules import SEMANTIC_GOLDEN, _digest, _semantic_content  # noqa: E402

BASE_COMMIT = "2a11e016"
ROUND3 = "round3_manifest.yaml"
BASE_PINS = {  # SEMANTIC_GOLDEN at the base commit, plus round 3's --dump digest there
    "campaign_index.yaml": "fc9178dd71dee903be971a3d37104cbaa79dbfa79164e82e507d76c097fa4f7b",
    "round0_manifest.yaml": "552cecb7d484bc61e0b521aca0fd9d40bc5f1ef2b42a1d5e8bb5577c1ea8fdfc",
    "round1_manifest.yaml": "22d1a4e26234b8587d342dfa4d5caf071c83313ab8a93cd6f83f6a6e79db9ce3",
    "round2_manifest.yaml": "15e1c95744b82738faa0abfc7b715937ca0d56161b001438ff978876f089e2ba",
    ROUND3: "7a4d8622183e6c292ed495d92531e58524f072a3e10c8dd2cb5cdce9bba94df5",
}
ID_KEYS = ("agent_id", "modality_id", "gap_id", "activity_id", "entity_id", "plan_id", "objective_id", "id")
WAVELENGTH_TEXT = (("wavelength_evidence", "basis"), ("wavelength_evidence", "revision_note"))
#: Per manifest: (record identifier, field path inside the record) that must change, and
#: the only paths allowed to. An empty path means the whole record is added or removed.
EXPECTED: dict[str, set[tuple[str, tuple[str, ...]]]] = {
    "campaign_index.yaml": set(),
    "round0_manifest.yaml": set(),
    "round1_manifest.yaml": {
        ("agent:plate_reader_r1", ("name",)),
        ("agent:plate_reader_r1", ("model",)),
        ("agent:plate_reader_r1", ("description",)),
        *(("mod:r1_od600", path) for path in WAVELENGTH_TEXT),
        *(("mod:r1_nd", path) for path in WAVELENGTH_TEXT),
        ("mod:r1_nd", ("wavelength_evidence", "evidence_class")),
        ("mod:r1_nd", ("wavelength_evidence", "attributed_by")),
    },
    "round2_manifest.yaml": {
        ("agent:arsenazo_plate_reader", ("name",)),
        ("agent:arsenazo_plate_reader", ("model",)),
        ("agent:arsenazo_plate_reader", ("description",)),
        ("agent:plate_reader_48well", ()),
        ("mod:r2_arsenazo_od600", ("wavelength_evidence", "basis")),
        ("mod:r2_arsenazo_od600", ("wavelength_evidence", "attributed_by")),
        ("mod:r2_nd", ("wavelength_evidence", "basis")),
        ("mod:r2_nd", ("wavelength_evidence", "attributed_by")),
        ("ent:r2_expert_prior_nd_pqq", ("external_location",)),
    },
    ROUND3: {
        ("agent:arsenazo_plate_reader_r3", ()),
        ("mod:r3_deepwell_od600", ("instrument",)),
        ("mod:r3_nd_650", ("instrument",)),
    },
}
ABSENT = "<absent>"
MASK = "<masked: an EXPECTED change>"


def _semantic_text(manifest: dict[str, Any]) -> str:
    """The exact text SEMANTIC_GOLDEN's digest hashes."""
    return yaml.safe_dump(_semantic_content(manifest), sort_keys=True, allow_unicode=True)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _build() -> dict[str, dict[str, Any]]:
    with read_only_hash_cache():  # must not write data/provenance/.describe_file_cache.json
        built = dict(builder.build_all())
        built[ROUND3] = builder.build_round3(built["round2_manifest.yaml"])
    return built


def _occurrences(node: Any, record: str, out: list[tuple[list[Any], int]]) -> None:
    """Every (list, index) at which a dict identified as ``record`` sits."""
    if isinstance(node, dict):
        for value in node.values():
            _occurrences(value, record, out)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            if isinstance(item, dict) and any(item.get(key) == record for key in ID_KEYS):
                out.append((node, index))
            _occurrences(item, record, out)


def _value(content: Any, record: str, path: tuple[str, ...]) -> str:
    """Serialized value of ``path`` in every occurrence of ``record`` (ABSENT where missing)."""
    found: list[tuple[list[Any], int]] = []
    _occurrences(content, record, found)
    values: list[Any] = []
    for container, index in found:
        node: Any = container[index]
        for key in path:
            node = node.get(key, ABSENT) if isinstance(node, dict) else ABSENT
        values.append(node)
    return yaml.safe_dump(values, sort_keys=True, allow_unicode=True)


def _mask(content: Any, record: str, path: tuple[str, ...]) -> None:
    found: list[tuple[list[Any], int]] = []
    _occurrences(content, record, found)
    if not path:  # the whole record: drop it, last index first
        for container, index in sorted(found, key=lambda hit: -hit[1]):
            del container[index]
        return
    for container, index in found:
        node: Any = container[index]
        for key in path[:-1]:
            node = node.get(key) if isinstance(node, dict) else None
        if isinstance(node, dict):
            node[path[-1]] = MASK  # set on both sides, so presence alone cannot differ


def _key(item: Any, index: int) -> str:
    if isinstance(item, dict):
        for key in ID_KEYS:
            if isinstance(item.get(key), str):
                return str(item[key])
    return f"[{index}]"


def _diff(old: Any, new: Any, path: tuple[str, ...], out: list[str]) -> None:
    """Paths at which two contents differ, by value, type or order."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(set(old) | set(new), key=str):
            _diff(old.get(key, ABSENT), new.get(key, ABSENT), (*path, str(key)), out)
    elif isinstance(old, list) and isinstance(new, list):
        old_keys = [_key(item, i) for i, item in enumerate(old)]
        new_keys = [_key(item, i) for i, item in enumerate(new)]
        if len(set(old_keys)) != len(old) or len(set(new_keys)) != len(new):
            old_keys = [f"[{i}]" for i in range(len(old))]
            new_keys = [f"[{i}]" for i in range(len(new))]
        old_keyed, new_keyed = dict(zip(old_keys, old)), dict(zip(new_keys, new))
        common = set(old_keys) & set(new_keys)
        if [k for k in old_keys if k in common] != [k for k in new_keys if k in common]:
            out.append("/".join((*path, "<order>")))
        for key in sorted(set(old_keys) | set(new_keys)):
            _diff(old_keyed.get(key, ABSENT), new_keyed.get(key, ABSENT), (*path, key), out)
    elif type(old) is not type(new) or old != new:
        out.append("/".join(path))


def dump(target: Path) -> int:
    texts = {}
    for name, manifest in _build().items():
        text = _semantic_text(manifest)
        assert _sha(text) == _digest(manifest), f"{name}: the dumped text is not what the digest hashes"
        texts[name] = text
    target.write_text(json.dumps(texts, sort_keys=True, indent=1), encoding="utf-8")
    for name, text in sorted(texts.items()):
        print(f"{name}: {_sha(text)}")
    return 0


def compare(source: Path) -> int:
    base_text: dict[str, str] = json.loads(source.read_text(encoding="utf-8"))
    head_text = {name: _semantic_text(manifest) for name, manifest in _build().items()}
    failures: list[str] = []
    if set(base_text) != set(EXPECTED) or set(head_text) != set(EXPECTED):
        failures.append(f"manifests: base {sorted(base_text)}, head {sorted(head_text)}, expected {sorted(EXPECTED)}")
    for name in sorted(set(EXPECTED) & set(base_text) & set(head_text)):
        base_digest, head_digest = _sha(base_text[name]), _sha(head_text[name])
        print(f"\n{name}: base {base_digest[:12]}  head {head_digest[:12]}")
        if base_digest != BASE_PINS[name]:
            failures.append(f"{name}: the dumped text hashes to {base_digest}, not the base digest {BASE_PINS[name]}")
        if name != ROUND3 and head_digest != SEMANTIC_GOLDEN[name]:
            failures.append(f"{name}: head digest {head_digest} is not the pinned {SEMANTIC_GOLDEN[name]}")
        base, head = yaml.safe_load(base_text[name]), yaml.safe_load(head_text[name])
        for record, path in sorted(EXPECTED[name]):
            where = "/".join((record, *path))
            if _value(base, record, path) == _value(head, record, path):
                failures.append(f"{name}: expected a change at {where}, found none")
                print(f"  MISSING {where}")
            else:
                print(f"  changed {where}")
            _mask(base, record, path)
            _mask(head, record, path)
        if yaml.safe_dump(base, sort_keys=True, allow_unicode=True) != yaml.safe_dump(head, sort_keys=True, allow_unicode=True):
            differences: list[str] = []
            _diff(base, head, (), differences)
            for where in differences or ["<somewhere the keyed diff cannot name>"]:
                print(f"  UNEXPECTED {where}")
                failures.append(f"{name}: unexpected change at {where}")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dump", type=Path, help="write the base build's semantic text here (run at the base commit)")
    mode.add_argument("--compare", type=Path, help="compare the head build with this base dump")
    args = parser.parse_args()
    return dump(args.dump) if args.dump else compare(args.compare)


if __name__ == "__main__":
    sys.exit(main())

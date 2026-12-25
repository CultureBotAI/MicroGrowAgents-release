"""#965/#1017: inputs pinned in input_data_manifest.json must download from immutable sources.

A live Google Sheet export or a GitHub branch URL returns whatever the source holds today,
so a fresh clone can silently receive different inputs than the manuscript analyses used.
"""

import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = sorted(ROOT.glob("download*.yaml"))
PINNED = json.loads((ROOT / "input_data_manifest.json").read_text())["checksums"]
IMMUTABLE = [
    re.compile(r"^gdrive:[A-Za-z0-9_-]{20,}$"),
    re.compile(r"^https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/"),
    re.compile(r"^https://github\.com/[^/]+/[^/]+/raw/[0-9a-f]{40}/"),
]


def _pinned_entries():
    """(manifest, local_name, url) for every entry whose download lands on a pinned input."""
    for manifest in MANIFESTS:
        for entry in yaml.safe_load(manifest.read_text()) or []:
            url = entry["url"]
            name = entry.get("local_name") or url.rsplit("/", 1)[-1]
            if f"data/raw/{name}" in PINNED:
                yield manifest.name, name, url


def test_some_pinned_inputs_are_downloaded():
    """Guard against the check passing vacuously if paths or manifests move."""
    assert len(list(_pinned_entries())) >= 3


@pytest.mark.parametrize(("manifest", "name", "url"), list(_pinned_entries()),
                         ids=lambda v: v if isinstance(v, str) and "/" not in v else None)
def test_pinned_inputs_come_from_immutable_sources(manifest, name, url):
    assert any(p.match(url) for p in IMMUTABLE), (
        f"{manifest}: {name} is pinned in input_data_manifest.json but downloads from a moving "
        f"source ({url}); use a gdrive file id or a commit-pinned URL")


def test_every_manifest_fetches_a_pinned_input_from_the_same_source():
    sources = {}
    for manifest, name, url in _pinned_entries():
        sources.setdefault(name, set()).add(url)
    assert {n: s for n, s in sources.items() if len(s) > 1} == {}

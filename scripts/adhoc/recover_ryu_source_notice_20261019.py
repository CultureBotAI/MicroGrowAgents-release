#!/usr/bin/env python3
"""Recover Ryu source/notice correspondence; #1462, 2026-10-19.

Inputs: pinned SciPy sdist, immutable upstream commits, optional pinned acquisition.
Outputs: exclusive source-only comparison/notice packet and retained acquisition.
No candidate execution, build, original-packet change or licence election occurs.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import ssl
import tarfile
from typing import Any
import urllib.request

Json = dict[str, Any]
SCIPY_SHA = "01e87659402762f43bd2fee13370553a17ada367d42e7487800bf2916535aecb"
SCIPY_COMMIT = "7e96eff33bb864a6413ea1475b3b1cb486e652b5"
FMM_COMMIT = "363264229a5552a81139981dd3e28282ae5265cb"
RYU_COMMIT = "75d5a85440ed356ad7b23e9e6002d71f62a6255c"
PREFIX = "scipy-1.16.3/scipy/io/_fast_matrix_market/fast_matrix_market/dependencies/ryu/"
FILES = ("common.h", "d2fixed.c", "d2fixed_full_table.h", "d2s.c", "d2s_full_table.h",
         "d2s_intrinsics.h", "d2s_small_table.h", "digit_table.h", "f2s.c",
         "f2s_full_table.h", "f2s_intrinsics.h", "ryu.h")
REPOSITORIES = {
    "scipy": ("scipy/scipy", SCIPY_COMMIT, "scipy/io/_fast_matrix_market/fast_matrix_market/dependencies/ryu/"),
    "fmm": ("alugowski/fast_matrix_market", FMM_COMMIT, "dependencies/ryu/"),
    "ryu": ("ulfjack/ryu", RYU_COMMIT, ""),
}


def sha(raw: bytes) -> str:
    """Return SHA256 for exact bytes."""
    return hashlib.sha256(raw).hexdigest()


def safe_path(path: Path) -> None:
    """Refuse symlinks, including ancestors, before any read/write."""
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("symlink path refused")


def new_directory(path: Path) -> None:
    """Create an exclusive owned output directory."""
    safe_path(path)
    path.mkdir(parents=True, exist_ok=False)


def scipy_members(raw: bytes, expected_sha: str = SCIPY_SHA) -> dict[str, bytes]:
    """Read the complete fixed source set and full selected notice from a pinned tar."""
    if sha(raw) != expected_sha:
        raise ValueError("SciPy archive hash mismatch")
    required = {PREFIX + "ryu/" + name for name in FILES}
    required |= {PREFIX + "LICENSE-Boost", "scipy-1.16.3/LICENSES_bundled.txt"}
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive.getmembers():
            if (member.name in {PREFIX + "LICENSE-Apache", PREFIX + "LICENSE-Apache2"}
                    or (member.name.startswith(PREFIX + "ryu/") and not member.isdir() and member.name not in required)):
                raise ValueError("Scoped SciPy Ryu inventory differs")
            if member.name not in required:
                continue
            if member.name in result or not member.isfile() or member.size > 2_000_000:
                raise ValueError("Duplicate or nonregular selected SciPy member")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("Missing member bytes")
            result[member.name] = stream.read()
    if set(result) != required:
        raise ValueError("Incomplete selected SciPy member set")
    return result


def urls(names: tuple[str, ...]) -> dict[str, str]:
    """Declare exact immutable repository endpoints; no mutable ref is fetched."""
    result = {}
    for label, (repository, commit, prefix) in REPOSITORIES.items():
        result[label + "--commit.json"] = f"https://api.github.com/repos/{repository}/commits/{commit}"
        for name in names:
            result[label + "--" + name] = f"https://raw.githubusercontent.com/{repository}/{commit}/{prefix}ryu/{name}"
        for name in (("LICENSE-Boost",) if label == "scipy" else ("LICENSE-Boost", "LICENSE-Apache2")):
            result[label + "--" + name] = f"https://raw.githubusercontent.com/{repository}/{commit}/{prefix}{name}"
    return result


def validate_url(url: str) -> None:
    """Require one of the specifically scoped immutable primary-source URLs."""
    if url not in set(urls(FILES).values()):
        raise ValueError("URL outside declared immutable input set")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirection rather than silently change immutable source endpoints."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> None:
        raise ValueError("Redirect refused for immutable upstream input")


def fetch(url: str) -> bytes:
    """Retrieve bounded public metadata/source bytes with normal TLS verification."""
    import certifi

    validate_url(url)
    context = ssl.create_default_context(cafile=certifi.where())
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))
    request = urllib.request.Request(url, headers={"User-Agent": "MGA-source-notice-audit", "Accept-Encoding": "identity"})
    with opener.open(request, timeout=45) as response:
        validate_url(response.geturl())
        if response.geturl() != url:
            raise ValueError("Resolved upstream URL differs")
        raw = response.read(2_000_001)
    if not raw or len(raw) > 2_000_000:
        raise ValueError("Empty or oversized upstream input")
    return raw


def replay_input(root: Path, name: str, receipt: Json) -> bytes:
    """Verify exact saved bytes against a separately pinned acquisition receipt."""
    if Path(name).name != name or name in {".", ".."}:
        raise ValueError("Unsafe acquisition name")
    row = receipt[name]
    validate_url(row["url"])
    path = root / name
    safe_path(path)
    raw = path.read_bytes()
    if sha(raw) != row["sha256"] or len(raw) != row["bytes"]:
        raise ValueError("Saved bytes differ from acquisition")
    return raw


def compare(local: dict[str, bytes], upstream: dict[str, bytes], names: tuple[str, ...]) -> list[Json]:
    """Retain differences; equality does not identify a unique historical revision."""
    if not names or len(set(names)) != len(names) or set(local) != set(names) or set(upstream) != set(names):
        raise ValueError("Incomplete or duplicated comparison source set")
    return [{"path": name, "scipy_sha256": sha(local[name]), "upstream_sha256": sha(upstream[name]),
             "comparison": "identical" if local[name] == upstream[name] else "different",
             "scope": "source byte comparison; consumed upstream revision unproved"} for name in names]


def commit_record(record: Json, expected: str) -> Json:
    """Keep immutable identity/date/tree only, omitting personal API metadata."""
    if record.get("sha") != expected:
        raise ValueError("Upstream commit metadata identity differs")
    return {"sha": expected, "tree": record["commit"]["tree"]["sha"],
            "committer_date": record["commit"]["committer"]["date"],
            "parents": [row["sha"] for row in record["parents"]]}


def run(archive: Path, output: Path, *, canary: bool = False,
        replay: Path | None = None, acquisition_sha: str | None = None) -> Json:
    """Recover a bounded comparison packet without modifying retained inputs."""
    safe_path(archive)
    archive_bytes = archive.read_bytes()
    sources = scipy_members(archive_bytes)
    names = ("ryu.h",) if canary else FILES
    selected_urls = urls(names)
    retained: Json | None = None
    if replay is not None:
        safe_path(replay / "acquisition.json")
        original = (replay / "acquisition.json").read_bytes()
        if not acquisition_sha or sha(original) != acquisition_sha:
            raise ValueError("Offline acquisition receipt hash differs or is unpinned")
        retained = json.loads(original)
        if set(retained["inputs"]) != set(selected_urls):
            raise ValueError("Offline acquisition input set differs")
        if any(retained["inputs"][name]["url"] != url for name, url in selected_urls.items()):
            raise ValueError("Offline acquisition URL mapping differs")
    elif acquisition_sha is not None:
        raise ValueError("Acquisition hash requires offline acquisition")
    new_directory(output)
    raw_directory = output / "raw"
    raw_directory.mkdir()
    inputs, acquired = {}, {}
    for name, url in selected_urls.items():
        raw = replay_input(replay / "raw", name, retained["inputs"]) if retained is not None and replay is not None else fetch(url)
        (raw_directory / name).write_bytes(raw)
        inputs[name] = raw
        acquired[name] = {"url": url, "bytes": len(raw), "sha256": sha(raw)}
    acquisition = retained if retained is not None else {
        "acquired_utc": datetime.now(timezone.utc).isoformat(), "inputs": acquired,
        "trust_basis": "HTTPS primary repositories at declared immutable commits; no signature verification",
    }
    acquisition_bytes = (json.dumps(acquisition, indent=2, sort_keys=True) + "\n").encode()
    (output / "acquisition.json").write_bytes(acquisition_bytes)
    packet = output / "packet"
    packet.mkdir()
    materials = {}
    for name, raw in inputs.items():
        if name.endswith("commit.json"):
            continue
        target = packet / "materials" / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(raw)
        materials["materials/" + name] = {"sha256": sha(raw), "bytes": len(raw)}
    bundled = sources["scipy-1.16.3/LICENSES_bundled.txt"]
    (packet / "materials/scipy-1.16.3-LICENSES_bundled.txt").write_bytes(bundled)
    materials["materials/scipy-1.16.3-LICENSES_bundled.txt"] = {"sha256": sha(bundled), "bytes": len(bundled)}
    local = {name: sources[PREFIX + "ryu/" + name] for name in names}
    comparisons = {label: compare(local, {name: inputs[label + "--" + name] for name in names}, names)
                   for label in REPOSITORIES}
    if archive.read_bytes() != archive_bytes:
        raise ValueError("Original source archive changed during inspection")
    report = {"schema_version": 1, "issue": 1462, "helper_sha256": sha(Path(__file__).read_bytes()),
              "canary": canary, "scipy_archive_sha256": SCIPY_SHA, "source_prefix": PREFIX,
              "acquisition_sha256": sha(acquisition_bytes), "input_bytes_unchanged": True,
              "upstream": {label: {"repository": row[0], **commit_record(json.loads(inputs[label + "--commit.json"]), row[1])}
                           for label, row in REPOSITORIES.items()},
              "comparisons": comparisons, "materials": materials,
              "boost_sdist_import_bytes_equal": sources[PREFIX + "LICENSE-Boost"] == inputs["scipy--LICENSE-Boost"],
              "source_revision_selection": {
                  "scipy": "Recorded import commit in SciPy path history through v1.16.3.",
                  "fmm": "Recorded Add Ryu import commit in the upstream fast_matrix_market repository.",
                  "ryu": "Comparison candidate: upstream Ryu tip before the FMM import date; not a recovered consumed revision.",
              },
              "limits": ["Source byte equality does not prove a unique original Ryu checkout or historical build consumption.",
                         "The full LICENSE-Apache2 is recovered from immutable upstream source commits; it was absent from the selected SciPy sdist member set.",
                         "SciPy's bundled licence record states BSL-1.0; this supplement preserves both upstream alternatives without electing one.",
                         "No wheel was executed, built, installed, modified or replaced; this is not incorporation closure or release approval."]}
    (packet / "receipt.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (packet / "acquisition.json").write_bytes(acquisition_bytes)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scipy-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--replay-acquisition", type=Path)
    parser.add_argument("--acquisition-sha256")
    args = parser.parse_args()
    report = run(args.scipy_archive, args.output, canary=args.canary,
                 replay=args.replay_acquisition, acquisition_sha=args.acquisition_sha256)
    print(json.dumps({"canary": report["canary"], "comparison_counts": {
        name: {status: sum(row["comparison"] == status for row in rows) for status in ("identical", "different")}
        for name, rows in report["comparisons"].items()}}))


if __name__ == "__main__":
    main()

"""Scan snapshot bytes for excluded publication and runtime-data markers (#1021).

This supplements SQL checks; absence of these markers is not a general proof that
arbitrary private material is absent. The builder never writes excluded rows.
The publication markers are names from the local full-text corpus, not titles,
DOIs or URLs, so the distributed publications-tab metadata does not trip them.
"""

from __future__ import annotations

import argparse
from pathlib import Path

MARKERS = (
    b"1-s2.0-S0021925817494166", b"ChemBioChem - 2018",
    b"Environmental Microbiology - 2002", b"PMID_24816778",
    b"MaxProOptBlockAgent", b"/Users/", b"Object of type DataFrame",
    b"Critical metabolic gaps", b"rec_SAMN31331780", b"pred_SAMN31331780",
)


def scan(path: Path, chunk_size: int = 256 << 20) -> dict[bytes, int]:
    """Count markers across chunk boundaries without counting overlaps twice."""
    if chunk_size < 1:
        raise ValueError("chunk_size must be positive")
    overlap = max(map(len, MARKERS)) - 1
    counts = dict.fromkeys(MARKERS, 0)
    with path.open("rb") as stream:
        tail = b""
        while block := stream.read(chunk_size):
            buffer = tail + block
            for marker in MARKERS:
                start = max(0, len(tail) - len(marker) + 1)
                counts[marker] += buffer.count(marker, start)
            tail = buffer[-overlap:]
    return counts


def main(path: str) -> int:
    """Return failure if any excluded-data marker is found."""
    counts = scan(Path(path))
    for marker, count in counts.items():
        print(f"{marker.decode():<36} {count:>6}")
    return int(any(counts.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot")
    raise SystemExit(main(parser.parse_args().snapshot))

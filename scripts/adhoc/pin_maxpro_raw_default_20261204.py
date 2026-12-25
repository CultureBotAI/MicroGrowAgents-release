#!/usr/bin/env python3
"""Pin what MaxProOptBlockAgent produces today in native units, before #1924 adds unit scaling.

Purpose: the raw-unit default must stay byte-identical, so the archived Round-1/Round-2
         generators still reproduce. This runs the unchanged agent (origin/main 32ff0854) on the
         small problems tests/test_agents/test_maxpro_criterion_scale.py uses and prints the
         SHA-256 of each design's float64 bytes and its criterion, which that test pins.
Inputs:  none (the problems are defined here and in the test).
Outputs: stdout only (JSON).
Serves:  #1924. Date: 2026-12-04.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np

from microgrowagents.agents.maxpro_optblock_agent import MaxProOptBlockAgent

#: Three factors whose ranges differ by six orders of magnitude, as mM methanol, NH4 and PQQ do.
FACTORS = [
    {"name": "wide", "min": 15.0, "max": 500.0},
    {"name": "middle", "min": 0.5, "max": 100.0},
    {"name": "narrow", "min": 0.0, "max": 0.005},
]


def fingerprint(result: dict) -> dict:
    """SHA-256 of the design's float64 bytes, and the criterion."""
    design = np.ascontiguousarray(result["data"]["design"].to_numpy(dtype=np.float64))
    return {"design_sha256": hashlib.sha256(design.tobytes()).hexdigest(),
            "maxpro_criterion": result["data"]["maxpro_criterion"]}


def main() -> int:
    agent = MaxProOptBlockAgent()
    plain = agent.run("generate design", n_samples=12, factors=FACTORS, seed=7, max_iterations=20)
    blocked = agent.run("optimize blocked", n_samples=12, factors=FACTORS, block_sizes=[6, 6], seed=7,
                        max_iterations=20)
    assert plain["success"] and blocked["success"], (plain.get("error"), blocked.get("error"))
    print(json.dumps({"generate": fingerprint(plain), "blocked": fingerprint(blocked)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

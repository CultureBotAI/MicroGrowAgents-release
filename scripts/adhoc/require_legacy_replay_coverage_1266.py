#!/usr/bin/env python3
"""Require coverage of current targets before accepting legacy hashes (#1266).

2026-10-13 review round 2: input is replay_code.py's first cd correction;
output rejects a legacy candidate set that omits an actual resolved script.
No historical sidecar or scientific artifact is read or modified.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "src/microgrowagents/provenance/replay_code.py"
text = path.read_text()
old = '        if _script_records(command, root) is None:\n'
new = '        current_records = _script_records(command, root)\n        if current_records is None:\n'
assert text.count(old) == 1
text = text.replace(old, new)
old = '        digest = hashlib.sha256()\n        for name, content in sorted(records):\n'
new = '''        legacy_contents = dict(records)
        if any(legacy_contents.get(name) != content for name, content in current_records):
            return CodeBinding("UNVERIFIABLE", "legacy digest does not cover the current command scripts")
        digest = hashlib.sha256()
        for name, content in sorted(records):
'''
assert text.count(old) == 1
path.write_text(text.replace(old, new))

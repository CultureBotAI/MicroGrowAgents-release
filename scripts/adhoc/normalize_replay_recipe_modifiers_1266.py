#!/usr/bin/env python3
"""Normalize native just line modifiers for portable binding (2026-10-13).

Input: shared replay_code.py. Output: portable recipe analysis sees quiet and
ignore-error prefixed commands; legacy discovery stays unchanged. Serves #1266
and the independently reproduced recipe-prefix review finding.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "src/microgrowagents/provenance/replay_code.py"
text = path.read_text()
old = '    body = [line for line in body if not line.lstrip().startswith("#")]\n'
new = '''    # Native just quiet/ignore-error prefixes are not shell command text.
    # Normalize them only for portable analysis, after legacy discovery returns.
    body = [line.lstrip().lstrip("@-").lstrip() for line in body]
    body = [line for line in body if not line.startswith("#")]
'''
assert text.count(old) == 1
path.write_text(text.replace(old, new))

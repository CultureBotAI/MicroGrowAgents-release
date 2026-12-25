#!/usr/bin/env python3
"""Close #1386's recipe route without implementing a shell parser (2026-10-13).

Input: shared replay_code.py. Output: direct recipe-script binding only when
working-directory or shell control-flow interpretation is unnecessary.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "src/microgrowagents/provenance/replay_code.py"
text = path.read_text()
old = '    return [root / token for line in body\n'
new = '''    body = [line for line in body if not line.lstrip().startswith("#")]
    unsupported = re.compile(
        r"(?:^|[\\s;&|()])(?:cd|pushd|popd|if|elif|else|then|fi|for|while|until|do|done|"
        r"case|esac|function|eval|exec|source)(?:[\\s;&|()]|$)"
    )
    if any(unsupported.search(line) for line in body):
        return []
    return [root / token for line in body
'''
assert text.count(old) == 1
path.write_text(text.replace(old, new))

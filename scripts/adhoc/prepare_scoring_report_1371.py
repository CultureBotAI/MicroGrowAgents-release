#!/usr/bin/env python3
"""Prepare reports privately and share exclusive publication (#1371; 2026-10-13).

Inputs: maintained scorer, archived-replay publication primitive and typing manifest.
Outputs: shared unchanged rename primitive, staged scorer and helper classification.
No scoring records, scientific artifacts or frozen inputs are read or written.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
archive = ROOT / "src/microgrowagents/analysis/archived_reasoning_replay.py"
text = archive.read_text()
start = text.index("def _rename_exclusively(")
end = text.index("def _verify_published(", start)
primitive = text[start:end].replace("def _rename_exclusively(", "def rename_exclusively(", 1)
primitive = primitive.replace("Use the benchmark replay's no-replace primitive, anchored to one parent FD.",
                              "Atomically rename within one directory FD without replacing any entry.")
shared = ROOT / "src/microgrowagents/utils/directory_publication.py"
assert not shared.exists()
shared.write_text('''"""Exclusive publication shared by immutable report writers."""
from __future__ import annotations

import ctypes
import errno
import os
import sys


''' + primitive.rstrip() + "\n")
text = text[:start] + text[end:]
text = text.replace("import ctypes\n", "import ctypes as ctypes  # Retain the existing publication test seam.\n", 1)
text = text.replace("import errno\n", "", 1).replace("import sys\n", "", 1)
text = text.replace("from typing import Any\n", "from typing import Any\n\nfrom microgrowagents.utils.directory_publication import rename_exclusively as _rename_exclusively\n", 1)
archive.write_text(text)

scorer = ROOT / "scripts/prereg/score_program.py"
text = scorer.read_text()
text = text.replace("import math\n", "import math\nimport os\n", 1)
text = text.replace("from collections import Counter, defaultdict\n", "from collections import Counter, defaultdict\nfrom collections.abc import Iterator\nfrom contextlib import contextmanager\n", 1)
text = text.replace("from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance\n", "from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance\nfrom microgrowagents.utils.directory_publication import rename_exclusively\n", 1)
helper = '''@contextmanager
def prepared_report(output: Path) -> Iterator[Path]:
    """Publish only a sealed report; preserve failed private stages for diagnosis."""
    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"retain the existing report destination: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    parent = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        candidate = Path(tempfile.mkdtemp(prefix=".score-report-", dir=output.parent))
        initial = candidate.lstat()
        yield candidate
        problems = verify_bundle(candidate)
        if problems:
            raise ValueError("invalid prepared report: " + "; ".join(problems))
        current = candidate.lstat()
        bound_parent = os.fstat(parent)
        current_parent = output.parent.stat()
        if (candidate.is_symlink()
                or (initial.st_dev, initial.st_ino) != (current.st_dev, current.st_ino)
                or (bound_parent.st_dev, bound_parent.st_ino)
                != (current_parent.st_dev, current_parent.st_ino)):
            raise ValueError("report staging or parent changed during preparation")
        rename_exclusively(parent, candidate.name, output.name)
    finally:
        os.close(parent)


'''
marker = "def deterministic_fault_controls("
assert text.count(marker) == 1
text = text.replace(marker, helper + marker, 1)
start = text.index("    args.output.mkdir(parents=True, exist_ok=False)\n")
end_marker = "    seal_report(args.output, register_path, ROOT, commit, register_sha)\n"
end = text.index(end_marker, start) + len(end_marker)
body_lines = text[start:end].splitlines(keepends=True)[1:]
body = "".join("    " + line if line.strip() else line for line in body_lines)
body = body.replace("args.output", "report")
text = text[:start] + "    with prepared_report(args.output) as report:\n" + body + text[end:]
scorer.write_text(text)

manifest = ROOT / "config/mypy_historical_scripts.txt"
lines = manifest.read_text().splitlines()
entry = "scripts/adhoc/prepare_scoring_report_1371.py"
assert entry not in lines
comments = [line for line in lines if line.startswith("#")]
paths = [line for line in lines if line and not line.startswith("#")]
manifest.write_text("\n".join(comments + sorted(paths + [entry])) + "\n")

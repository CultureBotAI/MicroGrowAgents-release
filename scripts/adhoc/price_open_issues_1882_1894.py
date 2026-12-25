"""Price two open options for PR test selection: import reach (#1882) and a stricter "regression" rule (#1894).
Usage: uv run --no-sync python scripts/adhoc/price_open_issues_1882_1894.py MODULES.tsv (as written by
measure_pr_test_tier_1877.py --modules-tsv). Read-only; prints to stdout. Date: 2026-12-03. An exploratory estimate
with its own import resolver; price_import_reach_1882.py prices the selector that was built from it. The #1882 rows
differ only at a49dffed, before that selector followed imports.
Import edges go to the module that defines a name (package re-exports are followed), not through __init__ chains."""

import ast
import io
import re
import statistics as st
import subprocess
import sys
import tokenize
from pathlib import Path

sys.path.insert(0, ".")
from scripts import build_critical_tier as t, select_pr_tests as s

sec = {
    row.split("\t")[0]: float(row.split("\t")[2] or 0)
    for row in open(sys.argv[1]).read().splitlines()[1:]
}
files = [
    p
    for p in subprocess.check_output(
        ["git", "ls-files", "src", "scripts", "tests"], text=True
    ).split()
    if p.endswith(".py") and Path(p).is_file()
]


def dotted(p):
    parts = list(Path(p).with_suffix("").parts)
    if parts[0] == "src":
        parts = parts[1:]
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


mod = {dotted(p): p for p in files}
trees = {}
for p in files:
    try:
        trees[p] = ast.parse(Path(p).read_text(errors="replace"))
    except SyntaxError:
        pass


def base(p, n):
    if not n.level:
        return n.module or ""
    pkg = dotted(p).split(".")
    pkg = pkg if p.endswith("__init__.py") else pkg[:-1]
    pkg = pkg[: len(pkg) - n.level + 1]
    return ".".join(pkg + ([n.module] if n.module else []))


def resolve(m, name, depth=0):
    if f"{m}.{name}" in mod:
        return mod[f"{m}.{name}"]
    p = mod.get(m)
    if p and p.endswith("__init__.py") and depth < 5 and p in trees:
        for n in ast.walk(trees[p]):
            if isinstance(n, ast.ImportFrom):
                for a in n.names:
                    if (a.asname or a.name) == name:
                        return resolve(base(p, n), a.name, depth + 1) or p
    return p


imp = {}
for p, tr in trees.items():
    out = set()
    for n in ast.walk(tr):
        if isinstance(n, ast.Import):
            out |= {mod[a.name] for a in n.names if a.name in mod}
        elif isinstance(n, ast.ImportFrom):
            out |= {resolve(base(p, n), a.name) for a in n.names}
    imp[p] = {x for x in out if x and x != p}
rev = {}
for p, xs in imp.items():
    for x in xs:
        rev.setdefault(x, set()).add(p)


def reach(changed, hops):
    seen, front = set(changed), set(changed)
    for _ in range(hops):
        front = {q for p in front for q in rev.get(p, ())} - seen
        if not front:
            break
        seen |= front
    return {p for p in seen if p in mods}


mods = s.test_modules(s.REPO)
tier = set(t.read_list())
def cost(x):
    return sum(sec.get(m, 0) for m in x)
R = {k: [] for k in ("now", "1 hop", "2 hops", "all hops")}
add = {k: [] for k in R}
shas = subprocess.check_output(
    ["git", "rev-list", "--first-parent", "--max-count=61", "origin/main"], text=True
).split()[1:]
for sha in shas:
    ch = s.changed_paths(f"{sha}^1", sha)
    sel = tier | set(s.select(ch) or [])
    src = [c for c in ch if c.endswith(".py")]
    for k, h in (("now", 0), ("1 hop", 1), ("2 hops", 2), ("all hops", 99)):
        full = sel | (reach(src, h) if h else set())
        R[k].append(cost(full))
        add[k].append(len(full - sel))
print(
    "#1882 test seconds per PR over",
    len(shas),
    "PRs: median / p90 / max / mean; extra modules median / max",
)
for k, v in R.items():
    print(
        f"  {k:9s} {st.median(v):6.0f} {sorted(v)[53]:6.0f} {max(v):6.0f} {st.mean(v):6.0f}   {st.median(add[k]):4.0f} {max(add[k]):4d}"
    )
word = re.compile(r"(?<![A-Za-z_])(?<!linear )(?<!logistic )regression", re.I)


def prose(p):
    tr = ast.parse(mods[p])
    d = [
        ast.get_docstring(n) or ""
        for n in ast.walk(tr)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]
    return "\n".join(
        d
        + [
            k.string
            for k in tokenize.generate_tokens(io.StringIO(mods[p]).readline)
            if k.type == tokenize.COMMENT
        ]
    )


rule = [m for m in t.derive() if m not in t.CURATED]
drop = [
    m for m in rule if not re.search(r"gap:[a-z0-9_]+", mods[m], re.I) and not word.search(prose(m))
]
print(
    f"#1894 stricter rule (docstrings and comments only): drops {len(drop)} of {len(rule)} rule modules, {cost(drop):.1f} s"
)
for m in sorted(drop, key=lambda m: -sec.get(m, 0))[:6]:
    print(f"   {sec.get(m, 0):5.1f} {m}")
slow = sorted(tier, key=lambda m: -sec.get(m, 0))[:5]
print(
    "#1886 slowest in the tier:",
    [(m[6:], round(sec.get(m, 0))) for m in slow],
    "total",
    round(cost(tier)),
)

"""Fail when a tracked document cites a WITHDRAWN output as if it were current (#244).

Two severities, because conflating them would make the check something people argue with
rather than heed:

* ENFORCED — the directory carries `RETIRED.md`. It is withdrawn; citing it as current is
  wrong, and the citing text must say so.
* ADVISORY — the directory carries `RETRACTED_PAIRING.md`. It is not withdrawn; some
  conclusions inside it rest on the retracted growth-vs-Nd pairing. Reported so the count
  is visible, never failed on: demanding a status word on all 19 mentions of
  `round2_recommendations` would produce pressure to weaken the whole gate.

Skips LOUDLY when `outputs/` is absent. The markers live there, so with no outputs tree
there is nothing to discover and a green result would mean only that it could not look —
the vacuous-gate failure of #109.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from microgrowagents.analysis.retired_citations import (  # noqa: E402
    advisory_directories,
    citation_problems,
    retired_directories,
)


def main() -> int:
    if not (REPO / "outputs").is_dir():
        print("  ⚠️  CANNOT CHECK — outputs/ is absent, so no retirement marker can be")
        print("     discovered. This is NOT 'no unmarked citations'.")
        return 0

    enforced = retired_directories(REPO)
    advisory = advisory_directories(REPO)
    print(f"  {len(enforced)} withdrawn output(s); {len(advisory)} resting on a retracted pairing.")

    if advisory:
        from microgrowagents.analysis.retired_citations import citation_problems as _cp

        notes = _cp(REPO, directories=advisory)
        if notes:
            print(f"\n  ADVISORY — {len(notes)} citation(s) of an output whose conclusions")
            print("  rest on the retracted pairing. Not a failure; worth a caption.")
            for n in notes[:10]:
                print(f"    {n.path.relative_to(REPO)}:{n.line_number}  {n.directory}")

    problems = citation_problems(REPO)
    if not problems:
        print("\n  No tracked document cites a withdrawn output without saying so.")
        return 0

    print(f"\n  ✗ {len(problems)} citation(s) of a WITHDRAWN output with no status given:\n")
    for p in problems:
        print(f"    {p.path.relative_to(REPO)}:{p.line_number}")
        print(f"        {p.line.strip()[:100]}")
        print(f"        cites {p.directory}, which carries a RETIRED marker")
    print(
        "\n  Say so at the citation. The marker inside the directory is read AFTER someone\n"
        "  has already chosen and cited it — which is how STATUS.md reported the retired\n"
        "  three-way frontier's 8 winners for a week (#239)."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())

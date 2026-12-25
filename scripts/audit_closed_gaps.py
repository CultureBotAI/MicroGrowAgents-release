"""Check that every CLOSED provenance gap actually did what it claims.

A closed gap is a promise: it says the problem is gone and, in its remediation,
usually says how. Nothing verifies that promise. Twice in one day a gap was closed
here on partial evidence — once claiming a file had been marked when it had not,
once closing a four-part question after three parts were answered — and both times
the record read as clean until someone re-read it by hand.

This makes that re-read mechanical. It does NOT try to judge whether a remediation
was a good idea; it checks the cheap, objective things a false claim usually trips:

- **Cited paths exist.** A remediation naming a file that is not there is either
  stale or was never done.
- **Cited commands exist.** ``just <recipe>`` must be a real recipe; a referenced
  script must be a real script.
- **CLOSED gaps say how they were resolved.** The schema tests already require
  "RESOLVED" in the description; this repeats it so one report covers everything.
- **Hedging language in a CLOSED gap.** "remains", "still", "unresolved", "pending"
  inside something marked closed is the signature of a partial close.
- **Undated replay counts in a CLOSED gap.** Replay verification is local machine
  state, so a bare "N of M VERIFIED" is a live claim that is true on one machine and
  false on a fresh clone (#211). Counts must be dated ("as of YYYY-MM-DD") or quoted
  as history; the audit itself consults nothing machine-local, so the same record
  gets the same verdict on every checkout. The trade is explicit (#326): a dated
  count is TRUSTED, not checked — a text-only gate cannot verify past facts; what
  dating buys is that the claim can never silently decay into falsehood.

Findings are advisory. A path under gitignored ``data/`` or ``outputs/`` may be
absent on a machine that has not built it, so those are reported as UNVERIFIABLE
rather than FAILED — the distinction matters, because treating them as failures
would train the reader to ignore the report.

Run::

    just audit-closed-gaps        # exits 1 if any FAILED finding

Intended before any release, not only when someone thinks to ask.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from microgrowagents.provenance.count_claims import undated_replay_counts  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_DIR = REPO_ROOT / "data" / "provenance"

# Paths under these roots are generated/local-only, so absence is not evidence of
# a false claim on a fresh checkout.
LOCAL_ONLY = ("data/", "outputs/")

HEDGES = (
    "remains", "still ", "unresolved", "not yet", "pending", "outstanding", "TODO",
    # "is unknown" in a CLOSED gap's consequence is how a stale partial close reads:
    # the text describes an open question the closure supposedly answered.
    "is unknown", "cannot be", "no value is recorded",
)

# A remediation that says "Done" and then issues an instruction is ambiguous between
# "done, here is what was done" and "done in principle, someone still has to do X".
# gap:r1_factor_identity_unresolved read "Done. Mark or archive <file>…" while the
# file sat unmarked, and the path check passed because the file existed.
IMPERATIVES = (
    "mark ", "archive ", "add ", "upload ", "create ", "write ", "record ",
    "obtain ", "deposit ", "reconcile ", "capture ", "persist ", "emit ",
)

PATH_RE = re.compile(r"(?<![\w/])((?:scripts|src|docs|tests|data|outputs|notes)/[\w./\-{}*]+)")
# Backtick-anchored (#86): the bare pattern parsed the English adverb —
# "just the calibration" yielded recipe="the" and failed the gate (fired
# during PR #81; worked around then by rewording, which was the wrong fix).
# Recipe citations in gap prose are backticked; prose is not.
JUST_RE = re.compile(r"`just ([a-z][a-z0-9-]+)")

# "N of M VERIFIED" written into a CLOSED gap is a snapshot, and snapshots go stale.
# gap:r2_unverified_replay sat CLOSED asserting "24 of 24 VERIFIED" while every round-2
# replay spec read NOT_ATTEMPTED, because editing a replayed script correctly invalidates
# its stamp and nothing re-checked the prose. A closure claim that can quietly become
# false is worth no more than no closure claim. What makes a count acceptable (#211): a
# date bound DIRECTLY to it, or quotation. The rule lives in
# microgrowagents.provenance.count_claims and is SHARED with the narrative-document gate
# in verify_provenance_manifest.py, so the two cannot drift apart on what a count claim
# must satisfy (#331).


def just_recipes() -> set[str]:
    """Recipe names declared in the justfile."""
    text = (REPO_ROOT / "justfile").read_text() if (REPO_ROOT / "justfile").exists() else ""
    return set(re.findall(r"^([a-z][a-z0-9-]*)(?:\s+[^:\n]*)?:", text, re.M))


def check_gap(gap: dict, recipes: set[str]) -> list[tuple[str, str]]:
    """Return (severity, message) findings for one CLOSED gap.

    Deliberately takes nothing machine-local (#211): the verdict must be a function
    of the text alone, so the same record passes or fails identically on every
    checkout, whatever replays that machine happens to have run.
    """
    out: list[tuple[str, str]] = []
    gid = gap.get("gap_id", "<no id>")
    desc = str(gap.get("description", ""))
    rem = str(gap.get("remediation", ""))
    cons = str(gap.get("consequence", ""))
    blob = f"{desc}\n{rem}"

    # A replay count in a CLOSED gap must be a dated snapshot or a quotation — see
    # microgrowagents.provenance.count_claims for why comparing it to live counts was
    # itself the defect. All three prose fields, each scanned on its own: the
    # consequence is where a partial close hides (#327), and a date in one field must
    # not retroactively bless a count in another (#332).
    for field, text in (("description", desc), ("remediation", rem), ("consequence", cons)):
        for claim in undated_replay_counts(text):
            out.append((
                "FAILED",
                f"{gid}: CLOSED {field} quotes an undated replay count ({claim}). "
                "Replay verification is local machine state, so an undated count is a "
                "live claim that decays (#211) — date it ('N of M VERIFIED as of "
                "YYYY-MM-DD'), quote it as history, or point at "
                "`just verify-provenance-replay` instead.",
            ))

    if "RESOLVED" not in desc.upper():
        out.append(("FAILED", f"{gid}: CLOSED but its description never says how it was resolved"))

    # Scan the CONSEQUENCE as well as the remediation. A partial close usually
    # betrays itself in the consequence, which nobody rewrites: it goes on
    # describing the open question the closure claims to have answered.
    for field, text in (("remediation", rem), ("consequence", str(gap.get("consequence", "")))):
        low = text.lower()
        hit = next((h for h in HEDGES if h.lower() in low), None)
        if hit:
            snippet = " ".join(text.split())
            idx = snippet.lower().find(hit.lower())
            out.append((
                "REVIEW",
                f"{gid}: CLOSED but its {field} hedges — …{snippet[max(0, idx - 45):idx + 75]}…",
            ))
            break

    low_rem = rem.lower()
    if low_rem.startswith("done") or "done." in low_rem[:40]:
        after = low_rem.split("done", 1)[1] if "done" in low_rem else ""
        verb = next((v for v in IMPERATIVES if v in after), None)
        if verb:
            out.append((
                "REVIEW",
                f"{gid}: remediation says 'Done' then instructs — '{verb.strip()}…'. "
                "Verify the action happened; a cited file existing is not evidence it was changed.",
            ))

    for match in set(PATH_RE.findall(blob)):
        # Trailing sentence punctuation is not part of the path. Without this the
        # checker reports "scripts/foo.py." as missing and fails on its own regex —
        # a tool that cries wolf trains the reader to ignore it.
        raw = match.rstrip(".,;:)")
        # Skip glob/brace patterns — they name a family, not a file.
        if any(ch in raw for ch in "{}*"):
            continue
        path = REPO_ROOT / raw
        if path.exists():
            continue
        # A gap may legitimately cite a path *because* it does not exist — that is
        # what several of these gaps are about. Don't report the record for being
        # accurate.
        window = blob[max(0, blob.find(raw) - 120): blob.find(raw) + len(raw) + 120].lower()
        if any(phrase in window for phrase in ("does not exist", "never has", "absent", "no longer exists")):
            continue
        sev = "UNVERIFIABLE" if raw.startswith(LOCAL_ONLY) else "FAILED"
        note = " (local-only; absent here does not disprove the claim)" if sev == "UNVERIFIABLE" else ""
        out.append((sev, f"{gid}: cites `{raw}` which does not exist{note}"))

    for recipe in set(JUST_RE.findall(blob)):
        if recipe not in recipes:
            out.append(("FAILED", f"{gid}: cites `just {recipe}`, which is not a justfile recipe"))

    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--manifest-dir", type=Path, default=MANIFEST_DIR)
    p.add_argument(
        "--strict", action="store_true",
        help="Treat UNVERIFIABLE findings as failures too (use in CI with data present).",
    )
    args = p.parse_args()

    manifests = sorted(args.manifest_dir.glob("*_manifest.yaml"))
    if not manifests:
        print(f"No manifests in {args.manifest_dir} — run `just build-provenance-manifest` first.")
        print("Reporting nothing is NOT the same as finding nothing.")
        return 1

    recipes = just_recipes()
    findings: list[tuple[str, str]] = []
    n_closed = 0
    docs = [yaml.safe_load(mf.read_text()) for mf in manifests]
    for data in docs:
        for gap in data.get("gaps", []):
            if gap.get("status") != "CLOSED":
                continue
            n_closed += 1
            findings.extend(check_gap(gap, recipes))

    # De-duplicate: shared gaps appear in both round manifests.
    seen, unique = set(), []
    for sev, msg in findings:
        if msg not in seen:
            seen.add(msg)
            unique.append((sev, msg))

    order = {"FAILED": 0, "REVIEW": 1, "UNVERIFIABLE": 2}
    unique.sort(key=lambda f: (order.get(f[0], 3), f[1]))

    print(f"Checked {n_closed} CLOSED gap records across {len(manifests)} manifest(s).\n")
    if not unique:
        print("  No findings. Every closed gap says how it was resolved and cites things that exist.")
        return 0
    for sev, msg in unique:
        print(f"  [{sev:12s}] {msg}")

    failed = sum(1 for s, _ in unique if s == "FAILED")
    review = sum(1 for s, _ in unique if s == "REVIEW")
    unver = sum(1 for s, _ in unique if s == "UNVERIFIABLE")
    print(f"\n  {failed} FAILED · {review} REVIEW · {unver} UNVERIFIABLE")
    if review:
        print("  REVIEW findings need a human: hedging language may be honest history "
              "rather than a partial close.")
    return 1 if (failed or (args.strict and unver)) else 0


if __name__ == "__main__":
    raise SystemExit(main())

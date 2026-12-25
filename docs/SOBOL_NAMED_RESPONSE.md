# Sobol on named responses — the response-dependence result (#544)

**Purpose.** The manuscript's Sobol sensitivity indices were fit to a response nobody
named. `generate_optimization_report.py` falls back to a `max_{measurement}_{mode}`
column — the maximum across timepoints — and cached the fitted GP **without recording
which response it was fit to** (#545, the root cause). So a table captioned as a
sensitivity analysis of, say, "740 nm growth" was actually the sensitivity of *max over
{3, 24, 47.67} h of Abs740*, and that provenance was unrecoverable from the artifact.

This one-pager is the **analysis home** for the fix: it records what the named-response
recompute found, how it reproduces the published numbers, and how to rerun it. The
manuscript-facing *decisions* it raises (which cells to ship, which figure to relabel)
live in the manuscript session's `NEXT_TASKS.md` (§"#544"), cross-referenced in §6 — not
duplicated here.

**One-line status (2026-09-07).** The recompute is done and its canary reproduces the
published round-2 table within ±0.012, rank-identical. Two findings stand: **the
top-sensitivity factor is response-dependent** (Phosphate leads at 740 nm; NH₄/succinate
lead at 600 nm), and **PQQ is robustly bottom-2 on every response tested**. The root-cause
producer defect is fixed and merged (#547). **All four reporting decisions are now settled
and carried downstream (§6); #544 is CLOSED.**

---

## 1. What was wrong

- **Unnamed response.** The published indices were fit to `max_Abs740_absolute` (the
  max-across-timepoints fallback), but the artifact recorded no response column, so the
  table could not be captioned truthfully.
- **Keyless GP cache.** The producer reloaded `gp_models_absolute.pkl` without checking
  the response, so changing the response silently reused a GP fit to the *old* one.
- **Unseeded sampler.** The SALib Sobol sampler was unseeded, so "the same" analysis
  drifted run to run (the #501/#503 drift), on the order of the ±0.012 residue below.

## 2. The harness and its canary

`scripts/recompute_sobol_named_response.py` makes the response an **explicit, required
argument** (no fallback — that is the whole point) and holds the GP config *identical* to
the producer (isotropic RBF, `alpha=1e-6`, 10 restarts, `normalize_y`), so any difference
in the indices is attributable to the **response choice**, not to a model or sampler
change. Every run writes `RUN_METADATA.json` naming the response column, wavelength,
wavelength evidence, elapsed-time-as-reported, input SHA256, seed, sample count, and
library versions.

**Canary (the guarantee).** Run it against the published response and it reproduces the
published table within the ±0.012 residue of the producer's unseeded sampler, rank order
identical:

| Factor | Published ST | Recompute (canary) |
|---|---|---|
| Phosphate | 0.653 | 0.665 |
| (NH₄)₂SO₄ | 0.258 | 0.249 |
| Succinate | 0.203 | 0.207 |
| Methanol | 0.155 | 0.160 |
| CoCl₂ | 0.103 | 0.113 |
| PQQ | 0.060 | 0.057 |

All six within ±0.012; rank order identical. The frozen baseline reported **0 drifted**
both before and after the recompute. Test: `tests/test_recompute_sobol_named_response.py`.

## 3. The matrix — Sobol total-order index (ST) by named response

Each column is a *distinct, named* response; the rank (#) is beside each value because the
**ordering is what changes**, not just the magnitudes.

| Factor | 740 peak¹ | 740 AUC² | 600 peak³ | 600 AUC⁴ | Round 1⁵ |
|---|---|---|---|---|---|
| **Phosphate** | **0.665 #1** | **0.646 #1** | 0.122 #3 | 0.116 #3 | 0.282 #3 |
| **(NH₄)₂SO₄** | 0.249 #2 | 0.356 #2 | **0.515 #1** | **0.508 #1** | **0.526 #1** |
| **Succinate** | 0.207 #3 | 0.220 #3 | **0.473 #2** | **0.437 #2** | 0.380 #2 |
| **Methanol** | 0.160 #4 | 0.159 #4 | 0.094 #4 | 0.112 #4 | 0.280 #4 |
| **CoCl₂** | 0.113 #5 | 0.101 #5 | 0.015 #6 | 0.020 #6 | 0.214 #6 |
| **PQQ** | 0.057 #6 | 0.058 #6 | 0.022 #5 | 0.021 #5 | 0.238 #5 |

¹ `max_Abs740_absolute` — round-2 Biolog 740 nm, max over {3.00, 24.00, 47.67} h (the published response).
² `AUC_740_mean` — round-2 740 nm area-under-curve.
³ `max_OD600_absolute` — round-2 600 nm peak.
⁴ 600 nm AUC by 3-point trapezoid (`AUC600_trap_3pt`, over 3/6/9 h) — **degenerate**, see §5.
⁵ `max_OD600_absolute`, round 1 — endpoint labelled "maximum over {17, 30, 46} h" (undecided; see §6).

## 4. Two findings

**(a) The top factor is response-dependent.** On the 740 nm responses **Phosphate**
dominates (ST ≈ 0.65, roughly 2.5× the next factor). On every 600 nm response — round 2
peak, round 2 AUC, and round 1 — **(NH₄)₂SO₄ and succinate** lead and Phosphate drops to
third. A sentence of the form "phosphate is the most sensitive factor" is therefore
**only true of the 740 nm readout** and must name it. This is the substantive consequence
of §1's unnamed-response defect: the headline depends entirely on the response that was
never written down.

**(b) PQQ is robustly bottom.** PQQ is **last (#6) on both 740 nm responses** and
**5th of 6 on all three 600 nm responses** (above only CoCl₂). It is never above 5th on
any response tested. This is consistent with — and independent evidence for — the
manuscript's "PQQ is the lowest-importance *endpoint* factor" thread (see
`docs/PQQ_STORY.md` §4), and it does **not** contradict keeping PQQ variable, because
these are all endpoint/summary responses and the PQQ case rests on *rate*, which they miss.

## 5. The 600 nm AUC is degenerate

The 600 nm AUC column is computed by a **3-point trapezoid** over three equally-spaced
timepoints (3/6/9 h), which is algebraically a **1:2:1 weighted mean** of the endpoints —
a rescaled average, not an independent integral. Empirically it is near-collinear with the
600 nm peak: **Pearson ρ = 0.981, Spearman ρ = 0.964 (n = 70 wells)**. Its ranking is a
near-copy of the 600 peak column (identical top-4 and bottom-2 order). It is reported here
for completeness but should **not** be presented as an independent integral of the growth
curve; there is no true area-under-curve for round 2 at 600 nm in these data.

## 6. What this handed downstream — SETTLED 2026-09-07 (#544 closed)

The recompute raised four reporting decisions that were the **authors' call**, not the
analysis'. All four are now decided. The working copy, with the recommendations that led
here, is `repo-research-writer/manuscript/MicroGrowAgents_v8/NEXT_TASKS.md` (§"#544 — Sobol
on named responses"). The outcomes, so this doc is self-contained:

1. **600 nm AUC — ✅ SETTLED as recommended: three real cells plus a stated absence.** The
   740 peak, 740 AUC and 600 peak are reported; the 600 nm AUC is not shipped as a fourth
   cell, because it is degenerate (§5, Pearson ρ = 0.981 against the 600 peak) and placing it
   beside a 144-point kinetic integral under one "AUC" header is exactly the
   `gap:metric_heterogeneity_across_layers` error. That the 600 nm axis **has no independent
   integral to offer** is itself the reportable finding.
2. **Which AUC — ⚠️ SETTLED AGAINST the recommendation: the raw `AUC_740_mean` is kept, and
   named as raw.** The recommendation was the baseline-subtracted variant; the decision was
   to keep the computed cell and **label it explicitly as the raw, not baseline-subtracted,
   integrated run** rather than recompute. That is defensible, because naming rather than the
   choice of integral was the defect — but it means the reported 740 AUC index still carries
   the starting-inoculum contribution, and the label is now load-bearing. If a
   baseline-subtracted index is ever wanted, recompute that cell here first; do not silently
   reinterpret the existing number as baseline-subtracted.
3. **Round-1 response — ✅ SETTLED as recommended: labelled "maximum over {17, 30, 46} h",
   never "the endpoint".** The bimodal peak timing (45 of 69 conditions peak at 30 h, 23 at
   46 h) is disclosed, and the round-1 PQQ Sₜ = 0.244 is quoted with both its round and its
   response attached. No round-1 Sobol value is quoted downstream without them.
4. **Figure S3 inset — ⚠️ SETTLED AGAINST the recommendation: KEEP the 740 nm ranking and
   disclose the mismatch.** The inset was *not* swapped to the 600 nm axis of the panel it
   sits in. The stated rationale is that the 740 nm response is instrument-recorded while the
   600 nm read is attested by the experimentalists without an instrument record, so 740 nm is
   designated the headline factor-sensitivity measure. The disclosure that carries this: the
   inset is fit to a different measurement from the frontier in its own panel, and the
   ranking is response-dependent (Phosphate leads at 740 nm; ammonium and succinate lead at
   600 nm, Phosphate falling to 0.122).
   *(2026-10-09: the manuscript session reports that the figure this inset sits in, the
   output of `scripts/figures/dbtl_summary_figure.py`, is not in the SI. The 740 nm headline
   designation is not revisited here; where the paper now quotes factor sensitivity is an
   author check (`STATUS.md`, "Added 2026-10-09"). The record above is kept; the inset's
   issue is #964.)*

**A coupling to hold on to:** the headline designation in (4) and the raw-AUC label in (2)
are load-bearing on each other. If the inset is ever regenerated on the 600 nm axis, the
headline changes with it — the leading factor becomes ammonium/succinate rather than
Phosphate — and that is a scientific statement, not a formatting fix. Reopen this section
rather than editing the figure alone.

Related: the PQQ half of this result — bottom-2 on every response tested, which is what makes
the "#502 PQQ least important" claim response-robust — is written up in `docs/PQQ_STORY.md`
§4. The phrasing that follows from it is "among the least influential", not "the least",
because CoCl₂ is marginally lower on the 600 nm axis.

## 7. The producer fix (#545 → #547, merged)

`scripts/generate_optimization_report.py` was fixed so this defect cannot recur:

- **Response-aware cache** — `_training_cache_key()` (sha256 of the measurement→column
  mapping + a hash of the ingredient and response columns) is stored in the pickle; the
  load path **refits** unless the saved key matches. An old-format keyless pickle is
  treated as stale and refit.
- **Loud fallback** — `_warn_max_over_time_fallback()` prints a `RESPONSE FALLBACK …
  MAXIMUM ACROSS TIMEPOINTS` banner whenever a `max_{measurement}` column is used, so the
  fallback is never again silent.
- **Seeded sampler** — `SOBOL_SEED = 42` threads through all SALib `sample`/`analyze`
  calls, so runs are reproducible.

Tests: `tests/test_optreport_cache_and_seed.py` (refit-on-response-change,
old-format-pickle-stale, loud fallback, seeded reproducibility).

## 8. Reproduce

```bash
# One named response (canary — reproduces the published 740 nm table):
python scripts/recompute_sobol_named_response.py \
    --stats outputs/plate_designs_v10_maxprooptblock_long__round2_results_experimental_analysis_absolute/v10_maxprooptblock_long__round2_results_replicate_statistics_absolute.tsv \
    --response max_Abs740_absolute --wavelength 740 \
    --evidence RECORDED_BY_INSTRUMENT \
    --elapsed "max over 3.00/24.00/47.67 h" \
    --out-dir outputs/sobol_named_response/CANARY_r2_max740 \
    --seed 0 --n-samples 1024
```

Swap `--response` (and `--wavelength`/`--elapsed`) for the other rows in §3. The harness
**refuses to write into an existing analysis dir** and records `RUN_METADATA.json`
alongside each CSV.

## 9. Artifacts

- **Harness:** `scripts/recompute_sobol_named_response.py` (PR #546).
- **Producer fix:** `scripts/generate_optimization_report.py` (PR #547).
- **Tests:** `tests/test_recompute_sobol_named_response.py`,
  `tests/test_optreport_cache_and_seed.py`.
- **Local-only outputs (gitignored):** `outputs/sobol_named_response/` — one cell per
  named response (`CANARY_r2_max740*`, `r1_max600`, `r2_600_peak`, `r2_600_AUC_trap`,
  `r2_740_24h`, `r2_740_AUC`), each with its CSV + `RUN_METADATA.json`.
- **Manuscript decisions:** `repo-research-writer/manuscript/MicroGrowAgents_v8/NEXT_TASKS.md`
  §"#544".
- **Related:** `docs/PQQ_STORY.md` §4 (PQQ ST-by-round, the rate-vs-endpoint tension);
  `docs/ROUND2_PARETO_ROBUSTNESS_CHECKS.md` (plate-blocked Nd response surface and
  corrected MC-Pareto resampling, #732/#733/#737 — the other round-2 robustness one-pager);
  `repo-research-writer/manuscript/MicroGrowAgents_v8/MANUSCRIPT_REVISIONS_FROM_AUDIT.md` §2.8 (the response-dependence note).

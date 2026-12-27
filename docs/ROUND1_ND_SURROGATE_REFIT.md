# Round-1 Nd surrogate refit — diagnostic results and artifact identities (#770)

**Decision (2026-09-11).** The round-1 Nd (arsenazo) arm is **not worth a surrogate**. Under
three kernel families no Gaussian-process surrogate of `max_Nd_uM_absolute` over the six
designed factors predicts a held-out condition better than the mean. The refit's
six-factor `producer` diagnostic has all-zero indices as its noise-free kernel
memorises the design points; its leave-one-out R² is about −0.03, the null.
That diagnostic is distinct from the pinned August table `ent:r1_nd_sobol`.

## Artifact identities

The [frozen baseline](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/frozen_baseline.json) owns the pinned entity identities;
the [Round-1 provenance definitions](https://github.com/CultureBotAI/MicroGrowAgents/blob/main/src/microgrowagents/provenance/builder/round1.py)
record their production and diagnostic history (#638, #643, #754, #770, #803).

| Artifact | Identity and scope |
|---|---|
| Historical February Nd table | Historical records describe all-zero indices and a generic `OD600` label for the Nd response. Its original CSV bytes and checksum have not been recovered; neither the August pin nor the later diagnostic hash identifies it. |
| Pinned August Nd regeneration, `ent:r1_nd_sobol` | `outputs/plate_designs_v10_maxprooptblock_long__results_asezuran_experimental_analysis_absolute/optimization/sensitivity_sobol_absolute.csv`, SHA256 `2ef96e2d…`. Seven rows, including `max_Nd_uM_absolute` as a factor: the known response-as-factor defect. This table is not all zeros and must not receive biological interpretation. |
| Later six-factor surrogate refit | `outputs/round1_nd_surrogate_refit/sobol_producer.csv` is the all-zero diagnostic discussed below. The comparison is registered as `ent:r1_nd_surrogate_comparison`; it does not replace the frozen Nd table. |
| Separate frozen growth table, `ent:r1_sobol` | SHA256 `864b4731…`; six designed factors, `OD600` response, nonzero indices. Its February growth-sensitivity dependency remains valid and must not be attributed to either Nd generation. |

The [native activity follow-up](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/58482ff59ff73d481793275f37061da50a53cf88/provenance/historical_recovery/2026-10-06/README.md#earlier-growth-run-and-later-nd-activity)
adds evidence for an earlier growth run and the February 23 Nd pipeline. It does
not recover the original Nd CSV or replace any identity above.

## What was measured

`scripts/refit_r1_nd_surrogate.py` (`just refit-r1-nd-surrogate`) fits three surrogates
side by side using six designed factors and the Nd response. It excludes the response
from the factor matrix, unlike the pinned August generation,
and writes `outputs/round1_nd_surrogate_refit/surrogate_comparison.csv` (registered as
`act:r1_nd_surrogate_refit`, replay verified to tolerance):

| arm | kernel | R² train | **LOO R²** | spread at design pts | spread over the box | Sobol |
|---|---|---|---|---|---|---|
| `producer` | isotropic RBF, ℓ ∈ (0.01, 100), no noise — producer configuration in the six-factor diagnostic | 1.000 | −0.030 | 7.23 (= response sd) | 4 × 10⁻¹⁶ | exact zeros (degenerate) |
| `noise_floor` | isotropic RBF, ℓ ≥ 0.1, + WhiteKernel | 0.471 | −0.030 | 1.97 | 4 × 10⁻⁵ | flat surrogate: indices are numerical noise |
| `noise_floor_ard` | per-factor RBF, ℓ ≥ 0.1, + WhiteKernel | 1.000 | −0.197 | 7.23 | 4.5 | non-degenerate, but predicts worse than the mean |

n = 69 conditions; LOO = leave-one-condition-out, each fold fitted with the same 10 optimizer
restarts as the reported fit (#803); seeds as the producer's (`random_state=42`, Sobol seed 42,
SALib's bootstrap seeded explicitly).

Reading the rows:

- **producer** collapses exactly as #770 diagnosed: ℓ runs to its lower bound, every design
  point is reproduced, and the surrogate is constant between them, so the variance
  decomposition over the box is zero. The #176 guard refuses to write that table; here it is
  reported as `degenerate = true` instead of refused, so the collapse is visible beside the
  alternatives.
- **noise_floor** cannot memorise (the length-scale floor and the noise term forbid it) and
  fits the training points at R² 0.47 — but its held-out R² is the null. Its prediction
  spread over the box is about 0.00058% of the response's, so it is a flat surrogate; its Sobol
  indices (ST sum ≈ 5.9) decompose numerical noise and are written for the record, not for
  reading (`flat_surrogate = true`).
- **noise_floor_ard** is the arm that *could* have found structure: it is not flat and not
  degenerate, its Sobol puts weight on phosphate and PQQ — and it predicts held-out
  conditions **worse than the mean** (LOO R² −0.20), because with six length scales it
  memorises again (noise level at its floor, R² train 1.0). Its Sobol table describes an
  interpolant of the training points, not the response.

So: no kernel in these families gives this arm a surrogate with held-out skill. That is a
statement about `max_Nd_uM_absolute` at this design and dose (round 1 delivered ~2 µM Nd),
not about the growth arm, where the same producer configuration finds real signal (#585).

**Flatness-threshold decision (#804, 2026-09-11).** Keep the chosen 1% threshold:
`flat_surrogate` means `pred_sd_box < 0.01 * response_sd`. The ratios on the comparison
artifact are 6.15 × 10⁻¹⁷ (`producer`), 5.76 × 10⁻⁶ (`noise_floor`), and 0.622832
(`noise_floor_ard`). Every relative threshold from 10⁻⁵ through 0.6 gives the same two flat
arms and one non-flat arm. The classification therefore does not depend on choosing 1%
within that interval. The artifact check in `tests/test_refit_r1_nd_surrogate_770.py`
requires that separation to persist; revisit the threshold if a future dataset puts an
arm near it.

## What this changes, and what it does not

- `act:r1_nd_optimization` keeps its frozen outputs and its `INPUT_SUPERSEDED` /
  `UNSEEDED_STOCHASTIC` records; its verification strategy now ends with this decision.
- Both archived Nd generations and the separate growth table retain their identities;
  all pins and numerical results remain unchanged.
- The response-as-factor defect invalidates biological interpretation of the August
  Nd indices. The later refit's lack of held-out skill does not establish an absence
  of biological factor sensitivity.

## Tests

`tests/test_refit_r1_nd_surrogate_770.py`: on synthetic data a learnable response gives
held-out skill under the noise kernels and pure noise does not (reported, not refused);
the frozen directory is refused as an output; on the artifact of record (skipped where
absent) the producer memorises, no arm has held-out skill, `noise_floor` is flat and
`noise_floor_ard` predicts worse than the mean — the assertions that would fire if a
kernel ever found skill here and the decision had to be revisited.

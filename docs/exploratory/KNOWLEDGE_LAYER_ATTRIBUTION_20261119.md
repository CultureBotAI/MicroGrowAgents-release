# Knowledge-layer attribution, 2026-11-19 (WP8: A0, A1, A2, A4)

**Status: POST HOC, EXPLORATORY.** Run under the plan
`provenance/exploratory/knowledge_layer_attribution_v1.yaml` (plan page:
[KNOWLEDGE_LAYER_ATTRIBUTION_PLAN.md](KNOWLEDGE_LAYER_ATTRIBUTION_PLAN.md)).
- **Plan:** committed and pushed as `892c80d3` at 2026-11-20T04:41:33Z, remote confirmed at
  04:41:36Z.
- **Registered run:** at `892c80d3`, started 04:41:52Z; all results complete by 04:41:57Z.
- **Amendments:** AM1–AM11 (`provenance/exploratory/knowledge_layer_attribution_v1_amendments.yaml`),
  all decided *after* the first results were seen: AM1–AM8 in response to three reviews of #1685,
  AM9 on an owner scope decision (#1707), AM10 after the bench operator described the plated
  medium (#2280), AM11 recording which of AM10's two start points the operator's answer of
  2026-12-22 selects (#2030). None changes a registered rule, assignment or label.
- **Amended runs** (`outputs/exploratory/knowledge_layer_attribution_20261119_amended/` at
  `f2b3bbda`, `..._amended2/` at `53ccab65`, and `..._amended3/` at `6c94792c`, the run of
  record for the amendments; it records the amendments file as of AM8, since AM9 changes no output): each reproduces every registered value exactly (A1 registered
  columns, A2 tables and A4 labels; the A4 `sensitivity_agreement` text changed format under
  AM5, with the same counts) and adds the amendments' outputs beside them. `_amended2` differs
  from `_amended` only in the added-statements table (AM7); `_amended3` differs from
  `_amended2` only in the two AM8 columns of `A2_captured.tsv`.
- **Run for AM10** (`..._amended4/` at `88364b14`, started 2026-12-18T03:01:56Z): its seven
  files of the earlier runs equal `_amended3`'s byte for byte, and it adds three `*_AM10` files
  for the start points AM10 records. See
  ["A1 from the plated start points (AM10)"](#a1-from-the-plated-start-points-am10).
- **What it changes:** no frozen input, output, pin, reported number or claim status, and nothing
  in the DBTL0 manifest or the reasoning trace.

## Bottom line

- **A1, direction.** Within the Round-2 screen, every model and response predicts *lower* growth
  at MP_plus's six-factor levels than at MP-like levels. On E1 (M3), f(MP) = 6.79 and
  f(MP_plus) = 3.62 OD·h.
  - The difference is carried by phosphate (Shapley −1.64, 95% CI −1.94 to −1.35) and ammonium
    sulfate (−1.45, −2.01 to −0.91).
  - Succinate, PQQ, cobalt and methanol each contribute little, with intervals that include 0.
- **A1, scope.** This is not a decomposition of the 48-well +161.2%, which goes the other way.
  - The six varied factors predict a −47% change (E1), opposite in sign to the observed +161%.
    The ratio is −0.29 and is qualitative only.
  - Possible reasons for the different sign, none of which this analysis can choose between
    (AM6):
    - ingredient differences the screen cannot attribute: the unrecorded plated MP, calcium,
      the rare earths, Nd dose and counter-ions (the operator has since answered on the
      plated MP and on calcium; see "Bench answers received after this analysis");
    - model error at MP, which lies just outside the design;
    - factor effects that differ between the formats: static 96-well at 590 nm against shaken
      48-well at 600 nm.
- **A1 from the plated start points (AM10, post hoc, added 2026-12-18).** The registered MP
  point assumed 150 mM methanol; the operator answered 50 mM. Rerun from that point, the E1
  (M3) total is −3.53 with phosphate at the recipe's 3.33 mM, close to the registered −3.17,
  and the three directional labels are unchanged. With phosphate at 30, the value of the
  operator's table, the total is −0.92 and phosphate's term turns positive. **The operator
  answered 3.33 mM on 2026-12-22 and withdrew the 30 as a typo, so the first of the two is the
  plated point** (AM11). The registered results above stand; see
  ["A1 from the plated start points (AM10)"](#a1-from-the-plated-start-points-am10).
- **A2.** The historical six are exactly the six factors Round 2 varied, so on every Round-2
  importance measure they carry the whole six-factor total *by construction* (AM6).
  - On the two measures whose six values partition the total (the quadratic references), Det-MD-A's
    assessed factors carry 85–87% of it; Det-MD-B's carry 62–65% by chemical identity and
    80–84% with ammonium grouped (AM8).
  - The other measures (E1 unique fraction, partial η², Sobol total-effect indices) do not
    partition, so they give no share (AM6, AM8). The ranges first reported from them
    (Det-MD-A 60–87%, Det-MD-B 17–65% and 57–84%) are superseded.
  - Their unvaried ingredients are not assessed. The comparison therefore cannot say whether
    Det-MD's sets would have done better or worse; it says only how much of the screen's
    measured importance their varied ingredients cover.
  - Succinate, proposed only by the historical selection, ranks 3rd of 6 on E1 and 2nd–3rd on
    every other measure. PQQ ranks 5th–6th on every measure.
- **A4, registered scorecard.** The 9 Round-0 priors fixed before results hold 8 distinct claims
  (P2 and P3 state one claim). 3 claims are scorable:
  - succinate increases biomass: NOT SUPPORTED;
  - PQQ is essential (P2, P3 — one claim stated twice): NOT SUPPORTED by the registered
    dose-response test. Post hoc (AM3), the claim concerns PQQ at 0, which no design tested,
    so it is better read as NOT TESTABLE;
  - cobalt matters: NOT SUPPORTED.

  The other 5 are NOT TESTABLE, because their ingredient was never varied or the claim was of
  no effect. No primary result was CONTRADICTED. Among the sensitivity responses, the one M3
  response that disagrees in each of P1 and P2/P3 is CONTRADICTED, not merely unsupported:
  succinate at the 600 nm peak (M3 interval −0.009 to −0.003) and PQQ at the 740 nm AUC
  (−0.323 to −0.024). Every GP response agrees with the primary label.
- **A4, added after results (AM2, AM7; not blind).** The first review found two pre-data LHS
  design records (2026-01-12) that the registered extraction missed. They claim that phosphate
  *above 20 mM* harms growth and call 20 mM safe; the tested move (3.33 → 25 mM) does not isolate
  that threshold, so the claim is NOT TESTABLE. An earlier amendment (AM2) had scored it
  directional and SUPPORTED after phosphate's result was known; the second review showed the
  sources do not support that rule, and AM7 withdrew it. Their other statements are NOT
  TESTABLE, or repeat P5 (NOT SUPPORTED).

## Inputs and checks

- **Inputs:** every input matched the sha256 the plan records (`run_metadata.json`).
- **Code:** the registered run was at `892c80d3` and the amended runs at `f2b3bbda`, `53ccab65`,
  `6c94792c` and, for AM10, `88364b14`, each with a clean tracked tree. Since AM4 the runner also refuses tracked
  inputs that differ from `892c80d3`; since AM8 it refuses with a reason when that commit is not
  in the repository history (#1708).
- **Canary:** Step 0 reran the existing ANOVA runner into `.temp/` only. H_int gave F(15, 42) =
  4.8349, p = 2.62e-05 and bootstrap p = 0.0005, equal to the 2026-10-07 result to its stored
  ten significant digits.
- **Design minima:** the plan's design minima for succinate (0.903783908 mM) and PQQ
  (6.78e-05 mM) equal the table's. The runner applies the same check to the primary point of
  each AM10 start point.
- **Output hashes:** `provenance/exploratory/knowledge_layer_attribution_20261119_outputs.sha256`;
  outputs in `outputs/exploratory/knowledge_layer_attribution_20261119/` and its `_amended`,
  `_amended2`, `_amended3` and `_amended4` siblings (gitignored).

## Model and scope

| Item | Choice |
| --- | --- |
| Primary response | E1, 590 nm AUC above own first read, 0–47.67 h; cell means; plate fixed effect |
| Sensitivity responses | 740 nm peak, 740 nm AUC, 600 nm peak; condition means; no plate |
| Models | M3 of the exploratory ANOVA (primary), MQ, M1; GP with the named-response Sobol configuration |
| Points | MP_plus: Phosphate 25, NH4 50, Co 0.001, Succinate 15, Methanol 125, PQQ 0.001 mM. MP (MGA table, labelled assumption): 3.33, 8, 0.002, design min, 150, design min |
| Decomposition | exact Shapley over 64 subsets; one-at-a-time from MP and from MP_plus |
| Intervals | wild bootstrap, B = 9999, seed 20261007: raw residuals (registered) and HC2 residuals (AM1, the ANOVA's amended scheme); GP: 4000 posterior draws, seed 20261119 (excludes measurement noise) |

## Results

### A1, E1, M3, primary (succinate and PQQ at the design minimum)

| Factor | Shapley (MP → MP_plus) | 95% CI | One at a time from MP | From MP_plus |
| --- | ---: | --- | ---: | ---: |
| Phosphate | −1.644 | −1.940, −1.353 | −2.030 | −1.258 |
| (NH4)2SO4 | −1.454 | −2.007, −0.909 | −1.886 | −1.023 |
| CoCl2 | 0.001 | −0.011, 0.012 | −0.003 | 0.004 |
| Succinate | 0.051 | −0.097, 0.205 | −0.067 | 0.169 |
| Methanol | 0.044 | −0.038, 0.125 | 0.092 | −0.004 |
| PQQ | −0.169 | −0.358, 0.019 | −0.145 | −0.193 |
| **Total** | **−3.171** | | | |

### A1, total change MP → MP_plus by response and model (primary variant)

| Response | M3 | GP | Predicted % change (M3) |
| --- | ---: | ---: | ---: |
| E1 (590 nm AUC) | −3.171 | −3.148 | −46.7% |
| 740 nm peak | −0.061 | −0.058 | −24.0% |
| 740 nm AUC | −2.532 | −2.354 | −50.2% |
| 600 nm peak | −0.068 | −0.052 | −34.0% |

- **Zero-level extrapolation** (succinate and PQQ at 0): the E1 M3 total is −3.189, so moving the
  two factors to zero changes the totals by less than 0.02. The succinate Shapley value becomes
  0.056 and PQQ's −0.185.
- **Phosphate and ammonium** have negative Shapley values with intervals excluding 0 in every
  response, model (M3, MQ, M1, GP) and variant, except phosphate at 600 nm under the GP.
- **PQQ's** raw interval lies below 0 under MQ for E1, and under M3 and MQ for 740 nm AUC (M3:
  −0.323, −0.024). It includes 0 in every other response and model, and is never above 0. Under
  HC2 (AM1) only the 740 nm AUC MQ interval stays below 0 (−0.490, −0.004); E1 M3 becomes
  (−0.425, 0.085).
- **Succinate's** interval lies below 0 under M1 for E1, and under M3, MQ and M1 for the 600 nm
  peak. It includes 0 in every other response and model, and is never above 0.
- **Totals:** every model, response and variant gives a negative total.
- **600 nm peak table (AM5):** its design minima for succinate (0.903784 mM) and PQQ
  (6.8e-05 mM) lie a rounding step above the MP point, so that response extrapolates very
  slightly further.
- **Distance of MP from the design.** The Mahalanobis distance is 3.49 (3.51 at zero level),
  against the designs' median of 2.38 and maximum of 3.46. MP lies just outside the design cloud.
  - M3 leverage: 0.678, against the designs' maximum of 0.765.
  - M1 leverage: 0.167, against the designs' maximum of 0.220.

### A2, importance captured, as a share of the six-factor total

The historical set equals the six varied factors, so its share is 1.000 by construction (AM6).
A share is reported only for a measure whose six values sum to 1 (AM8,
`share_of_six_AM8` in `A2_captured.tsv`): the two quadratic references. The six-factor totals of
the other measures are 1.07 (E1 unique fraction), 2.99 (partial η²) and 1.24–1.92 (Sobol
total-effect indices), because those measures count interactions more than once.

| Set (layers, from A0) | Quadratic abs740 | Quadratic Δ590 |
| --- | ---: | ---: |
| Det-MD-A (symbolic knowledge layer; no LLM) | 0.854 | 0.869 |
| Det-MD-B, chemical identity | 0.651 | 0.619 |
| Det-MD-B, ammonium grouped | 0.796 | 0.840 |

- **Superseded (AM8):** the shares first reported for the E1 unique fraction and the four Sobol
  columns (Det-MD-A 0.601–0.828, Det-MD-B 0.174–0.569 by chemical identity and 0.567–0.792
  grouped) stay in the registered `share_of_six` column and are not results. Each measure's
  captured importance, without a share, is in the `captured` column.

- **Not assessed:** glucose and NaCl (Det-MD-A); NH4Cl, Na2S·9H2O, NaCl and NaHCO3 (Det-MD-B,
  chemical identity; NH4Cl is mapped to ammonium when grouped). The screen cannot say whether
  they would have mattered.
- **The two L0–L3 Sobol references** repeat the Sobol 740 nm peak and 600 nm peak columns; they
  are in `A2_captured.tsv`.
- **Succinate:** E1 unique fraction 0.150 (rank 3), partial η² 0.592 (3); Sobol ST 0.207 (3),
  0.220 (3), 0.473 (2) and 0.380 (2); quadratic references 0.114 (3) and 0.106 (3).
- **PQQ:** E1 unique fraction 0.034 (rank 6), partial η² 0.246 (6); Sobol ST 0.057 (6),
  0.058 (6), 0.022 (5) and 0.238 (5); quadratic references 0.032 (6) and 0.025 (6).

### A4, Round-0 scorecard (priors)

| Id | Statement (topic) | Rule | Evidence | Label | Sensitivity agreement |
| --- | --- | --- | --- | --- | --- |
| P1 | Succinate increases biomass (v1, 2026-01-24) | directional, + | Shapley 0.051 (−0.097, 0.205); HC2 (−0.148, 0.257) | NOT SUPPORTED | M3 2/3, GP 4/4 |
| P2 | PQQ essential (v2, 2026-01-24) | directional, + | Shapley −0.169 (−0.358, 0.019); HC2 (−0.425, 0.085) | NOT SUPPORTED; AM3 post hoc: NOT TESTABLE | M3 2/3, GP 4/4 |
| P3 | PQQ essential, removal prevented (v4, 2026-01-26) | directional, + | as P2 | NOT SUPPORTED; AM3 post hoc: NOT TESTABLE | M3 2/3, GP 4/4 |
| P4 | PQQ endogenous; 0.5 µM likely sufficient (v2) | no-effect claim | no equivalence margin | NOT TESTABLE | — |
| P5 | Cobalt for B12-dependent methylotrophy (LHS v4, 2026-01-21) | importance | H_tot Holm p 0.094 | NOT SUPPORTED | not available |
| P6 | Growth XoxF- and lanthanide-dependent | — | Nd and Ca not varied | NOT TESTABLE | — |
| P7 | No Ca2+ sources | — | Ca not varied | NOT TESTABLE | — |
| P8 | Add cobalamin (v4) | — | B12 not varied | NOT TESTABLE | — |
| P9 | Malate, formate, riboflavin, α-ketoglutarate, taurine | — | not varied | NOT TESTABLE | — |

- **Extrapolation:** P1–P3 carry `extrapolation_limited`, because MP holds no succinate or PQQ.
- **Added after results (AM2, AM7, `A4_added_after_results.tsv` in `..._amended2/` and, byte
  for byte, `..._amended3/`; not blind):**

  | Id | Statement (LHS records, 2026-01-12) | Label |
  | --- | --- | --- |
  | X1, X2 | Phosphate above 20 mM harms growth; 20 mM safe (one claim in two records) | NOT TESTABLE (threshold not isolated; AM7 withdrew an earlier SUPPORTED) |
  | X3 | Endogenous PQQ sufficient; above 1 µM inhibitory | NOT TESTABLE |
  | X4 | CoCl2 for B12 biosynthesis (repeats P5) | NOT SUPPORTED |
  | X5 | Succinate zero is fine | NOT TESTABLE |

- **Dated between the two Round-1 dates:** MP_plus v5–v9 (2026-02-02/03) are recorded later
  under the registered gate and would be priors under the conservative date. They are listed by
  file in the added-statements record and are not scored. They include PQQ recommendations
  (v7: 0.1–1.0 µM, HIGH priority), and PQQ was varied, so under the conservative date they
  would carry PQQ priors that were not extracted (AM7).
- **Recorded later:** L1–L4, the FACTS sheet (first committed 2026-05-16) and the DBTL0 builder's
  "boosted N/P" wording (2026-08). These are listed and not scored.
- **Out of scope:** N1–N3, the Nd-depletion predictions.
- **Layer of the statements:** the MP_plus v1 sources (P1, P7, P9) come from
  `act:r0_mp_plus_design`, which A0 records as an LLM generation over curated inputs (neural
  agentic and symbolic knowledge layers). The LHS records (P5, P6, X1–X5) and the v2/v4 records
  carry no activity record that names their layers.
- **Version chain:** no MP_plus record states the six-factor recipe.
  - Succinate 15 mM, methanol 125 mM and PQQ 1 µM appear in the LHS control rows of 2026-01-21.
  - Phosphate 25 mM, ammonium sulfate 50 mM and CoCl2 1 µM first appear in the v10 design of
    2026-01-28.
  - The registered extraction found no pre-data statement of a nitrogen or phosphate direction.
    The review found a threshold statement (X1/X2: harm above 20 mM, 20 mM safe), which the
    screen's move does not test.

### A0

The component-to-layer and arm-to-layer tables, each cell with its evidence, are in
`provenance/exploratory/knowledge_layer_attribution_20261119_A0_layer_map.md`.
- **Det-MD:** uses no LLM.
- **L0–L3:** all four are LLM arms.
- **The historical six-factor choice:** `act:r1_range_selection` is recorded as human judgement,
  and no record shows which layers produced it.
- **Boundary case:** the DeepWalk embeddings are reported as facts, for the owner to classify.
  AM9 removed a second case, whose subject belongs to the follow-up paper (#1670, #1707).

## What it cannot show

- **A1:**
  - the effect of any ingredient the screen did not vary;
  - which MP was plated (MP here is an assumption; the operator has since answered part of
    it, see "Bench answers received after this analysis");
  - a quantitative link to the 48-well run, which differs in format and read wavelength;
  - effects at MP's zero succinate and PQQ, which are extrapolated.
- **A2:** whether Det-MD's unvaried ingredients would have mattered. Importance is that of the
  Round-2 screen's ranges only.
- **A4:**
  - which layer produced the LHS and v2/v4 statements;
  - a blind score for the statements added after results (AM2, AM7);
  - the MP_plus v5–v9 PQQ statements, which were listed but not extracted;
  - the absence of an effect, since no equivalence margin was set;
  - anything about Nd depletion.
- **A0:** a layer for the historical six-factor choice; the records do not show one.

## Bench answers received after this analysis

*Added 2026-12-17 (#2073). Nothing above is changed: the registered values, runs and labels
stay as registered.*

The MP point of A1 and the MP column of the recipe record are a labelled assumption, taken
from the MGA MP table because the plated recipe was not on record. The operator has since
answered part of it by email ([§0h of the resolved bench questions](../EXPERIMENTALIST_QS_RESOLVED.md)).

| Ingredient | Assumed here | Operator's answer |
|---|---|---|
| Methanol | 150 mM | 50 mM (2026-12-04), and the only carbon source (2026-12-16) |
| CaCl₂ | 20 µM | none (2026-12-11) |
| CoCl₂ | 0.002 mM | "as published" (2026-12-11), read as 0.002 mM |
| Phosphate | 3.33 mM | 3.33 mM (2026-12-22); a table sent on 2026-12-16 gave 30, withdrawn as a typo by that answer |

- **Methanol** is one of the six factors, so the assumed 150 mM enters the A1 results for the
  MP point. The direction of the move also depends on it: from the assumed 150 mM the MP to
  MP_plus move lowers methanol to 125 mM, which is what the plan's directional rule states;
  from the answered 50 mM the move raises it.
- **Phosphate** is also one of the six factors, and the largest term of the A1 table above.
  Its assumed 3.33 mM is the published recipe's level, and the operator answered that level for
  the plated wells on 2026-12-22, so the assumption and the answer agree. The value of 30 that
  the table of 2026-12-16 gave would have put the MP point above MP_plus's 25 mM and reversed
  this term; it was withdrawn as a typo in that email (§0h, the reply of 2026-12-22, item 7).
- **CaCl₂** is not a factor of the A1 model. It is a row of the recipe record's list of
  differences the screen cannot attribute, and the Bottom line names calcium among the possible
  reasons for the 48-well result's sign. On the operator's answers neither arm of the 48-well
  plate held CaCl₂: the published-MP wells had none (2026-12-11, answer 7), and MP_plus was made
  on the round-2 screen base, which has none (2026-12-11, answer 6). So calcium is not a
  recorded difference between them.
- **The MP_plus side.** The recipe record says round 2's base concentrations other than Nd are
  not recorded. The operator has since answered that PIPES, MgCl₂ and the trace metals of the
  round-2 screen media were at the published recipe's concentrations, with no CaCl₂ and no
  CoCl₂ in the trace-metal stock (§0g, answer 3; §0h, 2026-12-10). They are on record by
  reference to the recipe. Erratum E12 of
  [the design-lineage errata](../DESIGN_LINEAGE_ERRATA.md) tabulates the levels of the recipe
  file the operator sent.
- A run from the operator's values was made on 2026-12-18 under AM10 (#2280), on the owner's
  approval; see the next section. When this section was added no such run existed.
- Whether the rest of the plated MP followed the published recipe was answered on 2026-12-22:
  it was the same as the published recipe (§0h, the reply of 2026-12-22, item 2). With the
  phosphate answer of the same day, every assumed value in the table above is now either the
  operator's own answer or a level the operator applied by reference to the recipe.

The recipe record (`provenance/exploratory/knowledge_layer_attribution_v1_recipes.yaml`) and the
plan file are committed records of the registered analysis and are left as written.

## A1 from the plated start points (AM10)

*Added 2026-12-18 (#2280). POST HOC, EXPLORATORY, and decided after the registered results were
seen. Nothing above is changed: the registered point, values, scorecard and labels stay as
registered, and the same run reproduces them byte for byte.*

The registered MP point is a labelled assumption with methanol at 150 mM. The operator has since
answered that the published-MP wells of the 48-well plate held 50 mM methanol as the only carbon
source (see the section above). MP_plus has 125 mM, so the plated move raises methanol where the
registered move lowers it. The owner approved a run from the plated point on 2026-12-12, to
follow the operator's answer on the carbon source, and confirmed it on 2026-12-18.

AM10 records two start points in the amendments file. Each runs to the registered MP_plus point
with the registered models, responses, seeds and interval schemes.

| Start point | Phosphate | Methanol | Basis |
|---|---|---|---|
| `mp_primary` (registered) | 3.33 mM | 150 mM | the labelled assumption (MGA MP table) |
| `mp_plated` | 3.33 mM | 50 mM | the operator's methanol and, since 2026-12-22, the operator's phosphate: **the plated point** (AM11) |
| `mp_plated_phosphate30` | 30 mM | 50 mM | as `mp_plated`, with the phosphate value of the operator's table of 2026-12-16; **superseded** — that value was withdrawn as a typo on 2026-12-22, and this point is kept as the record of what was run |

- The other four factors are as registered in all three: ammonium sulfate 8 mM, CoCl₂ 0.002 mM,
  and succinate and PQQ at the design minimum (primary) or at 0 (zero-level extrapolation). The
  operator's answers agree with them: CoCl₂ as published, methanol the only carbon source, and
  in the table of 2026-12-16 ammonium sulfate at 8 mM and no PQQ.
- Both phosphate levels were run so that the answer to item 7 would select one of the two start
  points without another run. **It was answered on 2026-12-22: 3.33 mM, the table's 30 a typo, and
  the rest of the medium as the published recipe. So `mp_plated` is the plated point** (AM11 of the
  amendments file, which records the selection and adds no start point). What follows for the
  comparison is under "What stays as it was" below.
- **Run:** `outputs/exploratory/knowledge_layer_attribution_20261119_amended4/` at `88364b14`,
  with a clean tracked tree; hashes in the output-hash record. New files: `A1_AM10.json`,
  `A1_decomposition_AM10.tsv` and `A4_directional_AM10.tsv`.
- **Runner after the run.** Four reviews of this change (#2282 to #2285) added refusals to
  the runner and changed no computation. It now refuses a start point that leaves a factor of
  a scored directional statement at its MP_plus level, a level that is not a finite,
  non-negative real number, and a start-point record of the wrong shape; an empty statement
  list gives an empty table. At `466b6526` the runner writes the same ten result files
  byte for byte (checked in a scratch directory), so the run stands.
- The tables below are printed from that directory by
  `scripts/adhoc/render_kl_am10_tables_20261218.py`. Intervals are the registered raw-residual
  scheme unless marked HC2 (AM1). "Cells" counts the 32 combinations of four responses, four
  models and two variants.

### `mp_plated`: methanol 50 mM, phosphate 3.33 mM

E1, M3, primary: f(start) = 7.146 (6.652, 7.632), f(MP_plus) = 3.615.

| Factor | Shapley (start → MP_plus) | 95% CI | HC2 95% CI (AM1) | One at a time from start | From MP_plus |
| --- | ---: | --- | --- | ---: | ---: |
| Phosphate | −1.702 | −2.021, −1.391 | −2.156, −1.263 | −2.145 | −1.258 |
| (NH4)2SO4 | −1.594 | −2.194, −1.001 | −2.405, −0.796 | −2.166 | −1.023 |
| CoCl2 | 0.002 | −0.010, 0.014 | −0.014, 0.018 | −0.001 | 0.004 |
| Succinate | 0.043 | −0.115, 0.207 | −0.169, 0.262 | −0.083 | 0.169 |
| Methanol | −0.124 | −0.401, 0.162 | −0.509, 0.270 | −0.267 | 0.020 |
| PQQ | −0.156 | −0.353, 0.038 | −0.424, 0.107 | −0.119 | −0.193 |
| **Total** | **−3.531** | −3.991, −3.059 | −4.195, −2.849 | | |

| Response | M3 | MQ | M1 | GP | Predicted % change (M3) |
| --- | ---: | ---: | ---: | ---: | ---: |
| E1 (590 nm AUC) | −3.531 | −1.870 | −1.672 | −3.421 | −49.4% |
| 740 nm peak | −0.069 | −0.036 | −0.029 | −0.063 | −26.3% |
| 740 nm AUC | −2.685 | −1.394 | −1.244 | −2.546 | −51.7% |
| 600 nm peak | −0.071 | −0.058 | −0.053 | −0.049 | −35.1% |

| Factor | Interval below 0 | Includes 0 | Above 0 | Cells |
| --- | ---: | ---: | ---: | ---: |
| Phosphate | 30 | 2 | 0 | 32 |
| (NH4)2SO4 | 32 | 0 | 0 | 32 |
| CoCl2 | 4 | 28 | 0 | 32 |
| Succinate | 8 | 24 | 0 | 32 |
| Methanol | 4 | 28 | 0 | 32 |
| PQQ | 6 | 26 | 0 | 32 |

- **Total.** The E1 (M3) total is −3.531, against the registered −3.171. The predicted change
  is −49.4% (registered −46.7%), still opposite in sign to the observed +161.2%; the ratio is
  −0.31 and is qualitative only. Every total is negative with an interval below 0, in all 32
  cells.
- **Phosphate and ammonium sulfate** carry the difference, as in the registered run.
- **Methanol.** Its Shapley value changes from 0.044 (−0.038, 0.125) to −0.124
  (−0.401, 0.162). The interval includes 0 and is wider, because the move is now 75 mM
  instead of 25 mM. Its interval lies below 0 in 4 of 32 cells, all at the 600 nm peak (MQ and
  M1); in the registered run it lies above 0 in 4.
- **Zero level.** The E1 (M3) total is −3.548 (−4.005, −3.080), and PQQ's Shapley value there
  is −0.171 (−0.385, 0.039).
- **Distance from the design.** This point lies further outside the design cloud than the
  registered one (3.49; M3 leverage 0.678), so its predictions extrapolate more.
  - Mahalanobis distance 3.90 (3.93 at zero level); designs: median 2.38, maximum 3.46.
  - M3 leverage 1.167 (designs' maximum 0.765); M1 leverage 0.202 (designs' maximum 0.220).

### `mp_plated_phosphate30`: methanol 50 mM, phosphate 30 mM (superseded 2026-12-22)

E1, M3, primary: f(start) = 4.536 (4.075, 4.998), f(MP_plus) = 3.615.

| Factor | Shapley (start → MP_plus) | 95% CI | HC2 95% CI (AM1) | One at a time from start | From MP_plus |
| --- | ---: | --- | --- | ---: | ---: |
| Phosphate | 0.362 | 0.301, 0.425 | 0.276, 0.449 | 0.464 | 0.259 |
| (NH4)2SO4 | −1.127 | −1.668, −0.587 | −1.858, −0.404 | −1.232 | −1.023 |
| CoCl2 | 0.002 | −0.010, 0.014 | −0.014, 0.018 | 0.000 | 0.004 |
| Succinate | 0.112 | −0.034, 0.263 | −0.082, 0.314 | 0.055 | 0.169 |
| Methanol | −0.070 | −0.324, 0.192 | −0.422, 0.291 | −0.161 | 0.020 |
| PQQ | −0.199 | −0.380, −0.020 | −0.443, 0.042 | −0.205 | −0.193 |
| **Total** | **−0.921** | −1.344, −0.499 | −1.505, −0.331 | | |

| Response | M3 | MQ | M1 | GP | Predicted % change (M3) |
| --- | ---: | ---: | ---: | ---: | ---: |
| E1 (590 nm AUC) | −0.921 | −0.611 | −0.532 | −1.203 | −20.3% |
| 740 nm peak | −0.011 | −0.001 | −0.002 | −0.022 | −5.3% |
| 740 nm AUC | −0.735 | −0.477 | −0.360 | −0.857 | −22.6% |
| 600 nm peak | −0.056 | −0.041 | −0.037 | −0.038 | −29.8% |

| Factor | Interval below 0 | Includes 0 | Above 0 | Cells |
| --- | ---: | ---: | ---: | ---: |
| Phosphate | 0 | 0 | 32 | 32 |
| (NH4)2SO4 | 28 | 4 | 0 | 32 |
| CoCl2 | 4 | 28 | 0 | 32 |
| Succinate | 8 | 22 | 2 | 32 |
| Methanol | 4 | 28 | 0 | 32 |
| PQQ | 8 | 24 | 0 | 32 |

- **Phosphate changes sign.** From 30 mM the move to MP_plus's 25 mM lowers phosphate, and
  its Shapley value is positive, with an interval above 0 in all 32 cells.
- **Ammonium sulfate** is then the only large term. Its interval includes 0 in 4 cells, the GP
  at the 740 nm peak and the 740 nm AUC.
- **Total.** The E1 (M3) total is −0.921 and the predicted change −20.3% (ratio −0.13,
  qualitative only). Every total is still negative, but its interval includes 0 in 12 of 32
  cells: all eight at the 740 nm peak, and the GP for E1 and for the 740 nm AUC.
- **PQQ.** Its E1 (M3) interval lies below 0 on the registered scheme and includes 0 under HC2.
- **Zero level.** The E1 (M3) total is −0.936 (−1.360, −0.509).
- **Distance from the design.**
  - Mahalanobis distance 3.45 (3.48 at zero level); designs: median 2.38, maximum 3.46.
  - M3 leverage 0.821 (designs' maximum 0.765); M1 leverage 0.152 (designs' maximum 0.220).

### Directional statements at the two start points

The plan's directional rule reads the start point twice: for the Shapley interval and for the
direction of the factor's move. The table sets each label beside the registered one. It does
not replace the registered scorecard.

| Start point | Statements | Id | Factor | Move (start → MP_plus, mM) | Expected sign (registered) | Shapley | 95% CI | Label | HC2 95% CI | HC2 label (AM1) | Registered label | Sensitivity agreement |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- |
| mp_plated | registered scorecard | P1 | Succinate | 0.903784 → 15 | +1 (+1) | 0.043 | −0.115, 0.207 | NOT SUPPORTED | −0.169, 0.262 | NOT SUPPORTED | NOT SUPPORTED | M3 2/3, GP 4/4 |
| mp_plated | registered scorecard | P2 | PQQ | 6.78e-05 → 0.001 | +1 (+1) | −0.156 | −0.353, 0.038 | NOT SUPPORTED | −0.424, 0.107 | NOT SUPPORTED | NOT SUPPORTED | M3 2/3, GP 4/4 |
| mp_plated | registered scorecard | P3 | PQQ | 6.78e-05 → 0.001 | +1 (+1) | −0.156 | −0.353, 0.038 | NOT SUPPORTED | −0.424, 0.107 | NOT SUPPORTED | NOT SUPPORTED | M3 2/3, GP 4/4 |
| mp_plated_phosphate30 | registered scorecard | P1 | Succinate | 0.903784 → 15 | +1 (+1) | 0.112 | −0.034, 0.263 | NOT SUPPORTED | −0.082, 0.314 | NOT SUPPORTED | NOT SUPPORTED | M3 1/3, GP 4/4 |
| mp_plated_phosphate30 | registered scorecard | P2 | PQQ | 6.78e-05 → 0.001 | +1 (+1) | −0.199 | −0.380, −0.020 | CONTRADICTED | −0.443, 0.042 | NOT SUPPORTED | NOT SUPPORTED | M3 1/3, GP 0/4 |
| mp_plated_phosphate30 | registered scorecard | P3 | PQQ | 6.78e-05 → 0.001 | +1 (+1) | −0.199 | −0.380, −0.020 | CONTRADICTED | −0.443, 0.042 | NOT SUPPORTED | NOT SUPPORTED | M3 1/3, GP 0/4 |

- **Rows.** Every row comes from the registered scorecard. No statement added after results
  (AM2) is directional, so none is labelled here.
- **No expected sign changes.** The three directional statements scored as priors concern
  succinate (P1) and PQQ (P2, P3), whose moves have the same direction from every start point.
  No scored statement concerns methanol or phosphate, the two factors whose direction of move
  differs.
- **`mp_plated`:** all three labels equal the registered ones, with the same sensitivity
  agreement.
- **`mp_plated_phosphate30`:** P1's label is unchanged; its M3 agreement falls to 1 of 3,
  because succinate's interval at the 740 nm peak lies above 0 there (0.0006, 0.0094). For P2
  and P3 the interval of the registered scheme lies below 0, so the plan's rule gives
  CONTRADICTED where the registered label is NOT SUPPORTED. That label is not robust: HC2
  gives NOT SUPPORTED, one of the three M3 sensitivity responses agrees (the 740 nm AUC) and
  no GP fit does.
- **AM3** applies at every start point: read post hoc, P2 and P3 claim that PQQ is required,
  which no design tested, so they are better read as NOT TESTABLE.

### What stays as it was

- **Which start point is the plated one** was settled on 2026-12-22: `mp_plated`, whose numbers
  are above. The rest of the plated medium followed the published recipe, answered the same day
  (§0h, the reply of 2026-12-22, items 7 and 2). `mp_plated_phosphate30` is superseded and is kept
  as the record of what was run; its labels are not the plated point's. Nothing was rerun, and no
  registered value changed: the selection is a choice between results that already existed.
- **The 48-well comparison** stays qualitative and opposite in sign from both start points.
  This is still not a decomposition of the 48-well difference.
- **A2, the importance statements (P5, X4) and the statements that are not testable** do not
  read the MP point, and are as registered.
- **The plan, the recipes record and the registered scorecard** are left as written.

## How to reproduce

```
uv run python scripts/run_knowledge_layer_attribution.py --data-root <checkout holding data/ and outputs/> --output-dir <new directory>
```

The runner refuses a changed plan or input, uncommitted tracked changes, or an existing output
directory. With the same library versions the tables reproduce; GP restarts are seeded. It
also runs every start point an amendment records under `start_points` (AM10) and writes those
results to the `*_AM10` files; to print the AM10 tables of this page:

```
uv run python scripts/adhoc/render_kl_am10_tables_20261218.py <the run's output directory>
```

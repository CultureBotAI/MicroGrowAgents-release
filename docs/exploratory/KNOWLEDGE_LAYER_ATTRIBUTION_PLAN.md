# Knowledge-layer attribution: plan (WP8, post hoc and exploratory)

**Status:** plan, committed and pushed before any new prediction, decomposition, importance
table or scorecard label was computed. The plan of record is
`provenance/exploratory/knowledge_layer_attribution_v1.yaml`;
this page only explains it. Amendments, if any, go in
`provenance/exploratory/knowledge_layer_attribution_v1_amendments.yaml`.

Owner decision D5 (2026-11-19): quantify what the Round-0 (DBTL0) symbolic knowledge layer
contributed, using existing data only. No new experiment, no random-design comparison. Every
result is labelled post hoc and exploratory. Nothing changes a frozen input, output, pin,
reported number or claim status, and nothing is added to the DBTL0 manifest or the reasoning
trace.

## Layers (owner's terms, used as labels)

| Layer | What it holds |
| --- | --- |
| Symbolic knowledge layer | KG-Microbe, MediaDive, ChEBI and other ontologies, FACTS sheets, curated literature evidence, ingredient-property tables, genome annotations |
| Neural agentic layer | Language-model agents and their tool use |
| Model layer | Sobol, MaxPro, curve fitting, ANOVA, GP/RF/GBM surrogates, ART, ModelSEED-type analyses |

The ART ensemble's MLP regressor and the DeepWalk graph embeddings are reported as facts and
left to the owner to classify.

## The four analyses

- **A0, layer map.** Records only. Which layers each contributing component and each comparison
  arm used, with evidence per cell.
- **A1, within-screen attribution.** The six Round-2 factors are moved from MP-like to MP_plus
  levels under the exploratory ANOVA's M3 model (MQ, M1 and a GP as sensitivities). The
  difference is split with exact Shapley values over all 64 subsets, plus one-at-a-time changes
  from each end. Succinate and PQQ are 0 in MP and outside the design: the primary run uses the
  design minimum, and the zero level is a labelled extrapolation. The MP recipe is the MGA table,
  as a labelled assumption, because the plated MP is not recorded (see the recipe record).
  Ingredient differences outside the six factors are listed by name, never folded into a
  residual. The result is not a decomposition of the 48-well difference; it is compared with it
  only as a qualitative ratio.
- **A2, factor selection scored against importance.** The historical six, Det-MD-A and Det-MD-B
  are scored on existing importance records (E1 per-factor unique fraction and partial eta
  squared; Sobol ST by named response; the L0–L3 references). Ingredients the screen never varied
  are "not assessed": never zero.
- **A4, Round-0 scorecard.** Testable statements from the design records, each with a dated
  source, are labelled SUPPORTED, NOT SUPPORTED, CONTRADICTED or NOT TESTABLE under rules fixed
  in the plan. Each statement's rule, factor, predicted sign and date gate are fixed in the
  statements file committed with the plan. Statements recorded after the data, or dated only by
  file modification time, are listed but not scored. Nd-depletion statements are listed as out of
  scope.

## What the plan cannot do

It cannot attribute anything that was not varied in Round 2 (calcium, the rare earths other than
Nd, phosphate counter-ions, the base medium), it cannot say which MP was plated in the 48-well
run, and it cannot turn the format difference between the screen (static 96-well, 590 nm) and the
follow-up (shaken 48-well, 600 nm) into a quantitative comparison.

*Note of 2026-12-17 (#2073).* This page describes the plan as registered, when the plated MP was
not on record. The operator has since answered part of that by email. The results page lists the
answers beside the assumption used, under
["Bench answers received after this analysis"](KNOWLEDGE_LAYER_ATTRIBUTION_20261119.md#bench-answers-received-after-this-analysis).
The plan file and its recipe record are left as written.

*Note of 2026-12-18 (#2280).* Amendment AM10 adds two start points for A1 that carry the
operator's 50 mM methanol, one with phosphate at the recipe's 3.33 mM and one at the
then-unconfirmed 30 of the operator's table (withdrawn as a typo by the operator's answer of
2026-12-22, which selects the first: AM11). Their results are reported beside the registered ones
under ["A1 from the plated start points (AM10)"](KNOWLEDGE_LAYER_ATTRIBUTION_20261119.md#a1-from-the-plated-start-points-am10).
The registered points, rules and labels are unchanged.

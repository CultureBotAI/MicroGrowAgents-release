# Retained replay references

`benchmark_results_590.tsv` supplies the archived comparison required by the
`held-out-benchmark-590-uncertainty` command in the
[reproduction index](../../../REPRODUCIBILITY.md). It is a byte-for-byte copy of
the retained `outputs/table_s2_benchmark_590/benchmark_results.tsv`, not a newly
calculated baseline.

- Size: 217 bytes.
- SHA256: `5b747f7b81dbd55b392a89a0fd9254838afe9c6dc46353090413c58b4fe18ad0`.
- Existing replay evidence: the `held-out-benchmark-590-uncertainty` record in
  [the producer replay receipt](../producer_replays_2026-10-05.json).
- Distribution follow-up: [issue #1152](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1152).

Pass this tracked file explicitly with `--archived`. Write replay outputs to a
new directory; retain this reference unchanged when a replay disagrees. The
original output and the global frozen/input manifests keep their existing bytes.

`sensitivity_sobol_absolute.csv` supplies the fixed sensitivity input for the
`dbtl-summary` command in the [reproduction index](../../../REPRODUCIBILITY.md).
It is an unchanged copy of the original analysis output named by
`figures.sobol_pqq_st_round2` in
[the existing figure baseline](../../../docs/pinned_figures_baseline.json).
The reference is 405 bytes with its original line endings and
SHA256 `38f4b87857c4c9df6681755549ee491db1fd5d8975896d345c63c8fb4ee3e944`.

Pass this file explicitly with `--sobol-file`; the producer's default still reads
the original analysis-output path. This distributes an existing table without
fitting a new sensitivity model, changing the response definition, or altering
the global frozen/input manifests. The retained response choice is documented in
[the named-response audit, section 6](../../../docs/SOBOL_NAMED_RESPONSE.md);
the acquisition follow-up is [issue #1161](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1161).

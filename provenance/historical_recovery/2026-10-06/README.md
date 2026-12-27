# Technical attribution follow-up

This read-only audit extends the September 13 historical recovery record. It
does not run an annotation, train an embedding, regenerate a scientific output,
open the production database, or alter a frozen pin. Raw native transcripts
remain private; the JSON receipts retain technical events, source hashes and
bounded comparisons.

| Scope | Additional evidence | Remaining limit |
|---|---|---|
| AM1 annotation/import | [Native execution and retained metadata](am1_annotation_execution.json) connect the February RefSeq import, subsequent Bakta annotation/import, and lanthanide-table generator calls. | No contemporaneous full-file input/output hashes; this does not establish January cofactor production or a downstream display dependency. |
| v13 contribution | [Paired tool outcomes](v13_tool_attribution.json) distinguish successful neighbor queries and SQL reads from empty/failed routes, and compare twelve retained files with recorded writes/edits. | The original embedding index and database byte identities remain unverified; successful writing does not validate every recommendation assertion. |
| Upstream embeddings | [Configuration and reported execution](embedding_upstream_evidence.json) add February native configuration receipts and April user-pasted process/output observations. | No complete training-graph byte binding or named frozen MGA consumer for the April source. |
| Round-1 optimization | [Native activity receipts](round1_optimization_activity.json) show an earlier growth-table read and growth/Nd pipeline invocations. | The earlier growth values differ from the frozen table; original February Nd CSV bytes remain unrecovered in the searched sources. |

## AM1 states and query scope

The February 7 UTC session first imported 12,904 RefSeq features, including
6,479 uppercase `CDS` records, for `SAMN02604258`. It then ran Bakta 1.12.0 with
database 6.0 light and replaced that import with 6,602 features, including
6,484 lowercase `cds` records. The retained Bakta log and JSON agree on the
version and run; all five nucleotide sequences match the retained source FASTA
in the present read-only comparison. These are separate annotation states,
not an inference of tool identity from a row count.

The same session changed the full/core lanthanide generators from
`SAMN31331780` to `SAMN02604258`. After empty queries, it changed the
`LanthanideGenesAgent` and curated-generator predicates to
`LOWER(feature_type) = 'cds'` and executed the generators successfully.
Those recorded source versions match Git revisions identified in the receipt.
This does not fix or retire the separate exact-uppercase predicates in
`GenomeFunctionAgent` tracked by [#1043](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1043).
The accepted snapshot inventory remains owned by
[GENOME_FUNCTION.md](../../../docs/GENOME_FUNCTION.md#data-source).

The January 15-row cofactor output remains a distinct lineage. Neither the
February import nor a January SQL diagnostic establishes its original producer
invocation, mapping-file versions or use by a named frozen result.

## v13 outcomes and attribution correction

The native parent transcript was already identified in the
[September receipt](../2026-09-13.json). The additional audit joins tool calls
to their results. It records successful direct
`AnalogyReasoningAgent.embedding_index.find_similar` queries and a successful
`SQLAgent` query returning 24 `kg_nodes` rows. The reported 208,811 count belongs
to the loaded embedding index; it is not a database node count. These events
do not identify the raw archive from which that database was loaded.
The joined child session also records four successful agent-level
`run("similar")` calls for PQQ, cobalt, ammonium and methanol.

The parent query prints similarity `0.951` for `CHEBI:42191` (EDTA) against
`CHEBI:30730` (EDTA ferrate). The retained additional-ingredient summary instead
labels this as EDTA similarity to citrate. Its recorded write matches the
retained bytes. Preserve that original and disclose the attribution mismatch;
do not use the score as evidence for the citrate-to-EDTA pair. Other observed
pairs are recorded by their query and neighbor IDs in the receipt.
The additive erratum is tracked by
[#1198](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1198).

The GapMind call returned a placeholder with zero pathways. The literature
call returned zero results after a rate-limit response. Neither is a successful
AM1-specific biochemical analysis. The recovered successful embedding and SQL
calls establish contributions, not an exhaustive claim that no other route
contributed. Current-run numerical acceptance remains governed by the unchanged
[adoption record](../../reproduction/current_run_adoption_2026-10-06.json).

## Upstream embedding limits

For the February source, native edits and commit `636ae9a` select graph label
`20260120`, followed by a user message naming the exact February output. For
April, the recovered history includes a running v2 Python process and later
listings of the exact April output filename. Those are contemporaneous
user-reported observations, not a native training completion receipt or input
and output hashes. The already established April graph-run label remains
`20260423_nometatraits`.

A local archive with that label has graph-member modification times after the
April training date. CommunityMech's later adoption record also has a
source-insensitive cache ambiguity. Neither establishes original training
bytes or an April-to-frozen-MGA result edge. The February source, July
reconstructed index and April source remain separate pinned artifacts; their
current hashes are owned by the existing
[identity record](../../reproduction/embedding_identity_2026-10-06.json).

## Earlier growth run and later Nd activity

A February 15 native read captures a six-row growth Sobol table, followed by
successful v14 generator invocations using the growth optimization directory.
Its twelve index values differ from the separately frozen February 23 growth
table. The captured tool-result hash identifies displayed text, not an original
filesystem checksum. Shared output paths do not make those earlier v14 writes
identical to the later retained recommendations.

On February 23 the native pipeline runs growth, then Nd inputs. Both wrapper
results report successful absolute optimization and v14 generation, followed by
separate relative-mode failures/skips. Those messages corroborate the activities
but do not recover the original Nd Sobol CSV or prove the bytes of every nested
input. The [Round-1 artifact identity table](../../../docs/ROUND1_ND_SURROGATE_REFIT.md#artifact-identities)
continues to distinguish the historical Nd table, August regeneration, later
surrogate diagnostic and separate frozen growth table. None is replaced here.

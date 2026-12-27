# Historical activity recovery audit

Audit date: 2026-09-13 UTC. Tracking: [#727](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/727).

Local archives recover more historical evidence than the v1 registration records.
The statement that the three reconstructed activities' prompts and historical
traces were unavailable is too broad. This audit records the correction; it does
not alter the original registration, prompts, comparison targets, or trial statuses.
The [evidence receipt](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/66cfb9705a9d7a88ab58d2edd5e6c10307cf4eb8/provenance/historical_recovery/2026-09-13.json) identifies
source files, individual record hashes, timestamps, native child joins, and output
comparisons. Raw sessions and extracted content remain local.

The [October technical attribution follow-up](https://github.com/CultureBotAI/MicroGrowAgents-dev/blob/58482ff59ff73d481793275f37061da50a53cf88/provenance/historical_recovery/2026-10-06/README.md)
adds paired v13 tool outcomes, AM1 annotation/import execution and upstream
embedding process observations. It uses the already cataloged February backup;
it does not change this audit's original registration or comparison targets.

## Per-activity findings

| Activity | Recovered evidence | Remaining reconstruction work |
|---|---|---|
| `r0_mp_plus_design` | January 24 user request, exact archived prompt as read by the child, delegation and delivered completion, and native model identity. The recommendation write matches the retained output byte for byte. | The full ingredient-table read failed its size limit; the subsequent 100-line read matches the current table's first 100 lines. This verifies those observations, not the complete January file or every prior context input. Reconstruct the actual observation sequence before claiming identical inputs. |
| `r1_v13_agentic` | February 18 execution request, complete prompt read, alternate-ingredient child delegation/completion, model identity, and a recommendation write matching the retained YAML. | The executed prompt differs from the pre-run Git version frozen for #727: it contains an additional LinkML validation workflow. Preserve both versions and use a disclosed amendment for any replacement. The regenerated embedding and subsequently processed experimental inputs still require historical byte/version checks. |
| `r1_interpretation` | February 13 request, original report creation with successful tool result, evidence-appendix request/write, model identity, and later interpretation-skill execution. #847 separates the recovered originals from the retained templates and records the native model/date. | The recovered LLM report has 474 lines; the retained comparison file has 83 and a different hash. The exact template-producing invocation and full historical analytical input versions remain unresolved. The February 23 label-error premise was refuted: current plates match their dated archives. This establishes plate identity, not the versions of every analysis output. |
| `r2_interpretation` | May user history preserves analysis requests and subsequent abiotic/t2 update instructions, with timestamps and session IDs. | The corresponding assistant/tool transcripts have not been located in the searched sources. A continuation request points to a 55-line paste through content hash `a8926d412e5fe407`, without inline content; its payload has not been located. Establish the prompt chain, original responses, and input versions across the updates. |
| `r2_v16_recommendation` | May user instructions to update the design, fix an ingredient, produce the full v16 recommendation, adjust PQQ, and the actual recorded selection of option B. | The user-history entry for B does not itself preserve the assistant's offered alternatives. Link those alternatives and each retained output to the original response/tool trace; distinguish initial and revised v16 decisions and their input dates. Full native May traces and model attribution have not yet been recovered. |

The January and February records above directly identify
`claude-sonnet-4-5-20250929`. This observation applies to those native messages;
it does not establish the model used in the May activities or recover hidden
provider state. A recovered task instruction is not automatically a complete
record of every instruction, file version, tool response, or prior turn seen by
the original model.

The [#847](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/847) repair gives
the original model report and appendix separate entities under
`data/provenance/historical_recovery/r1_interpretation_20260213/`. The tracked
`provenance/historical_recovery/r1_interpretation_artifacts.json` catalog pins
their extracted hashes, both user requests, and the captured v11 recommendation
read; raw content remains local. That read's text matches the retained file
after one final newline is added. It establishes the model's observation, not
exact historical file-byte identity or the complete prior context.
The retained templates keep their paths and hashes under a separate computational
activity with no invented invocation date. The original frozen #727 target is
unchanged. Remaining input and template-timing work is recorded in
`gap:r1_interpretation_input_versions`.

The earlier audit's condition-label caveat was too broad. The operator's
rejection of the generated protocol and `claim:r1_pre_correction_invalid`
(REFUTED) already settled that premise. Rechecking all three current plate TSVs
against their February 23 archives found exact byte equality, recorded in
`provenance/historical_recovery/r1_plate_archive_identity.json`. A February 13
report must not be invalidated solely because it precedes that decision.

## Historical organization and prospective conditions

The historical multi-agent organization is partly recoverable. The January
producer is child `aca4c3b`, joined to its parent's delegation and completion.
The v13 execution includes child `a971253`, likewise joined, for the delegated
alternate-ingredient analysis. The earlier preparation in those sessions also
contains Explore tasks. Count preparation and execution separately; Python
classes with “Agent” in their names are not evidence of additional LLM children.

These traces do not establish that the registered fixed evidence/genome/audit
three-specialist treatment was the historical organization. That L3 treatment
remains a prospective configuration. The controlled #728 ablations and #729
injected faults are new comparison conditions by design. Recovering historical
prompts cannot supply historical responses to conditions that were never run.
The #730 plate comparison also requires a new bench run.

## Evidence checks and search limits

The audit included hidden and ignored files: repository artifacts and Git
history, native project transcripts in the active/work/backup profiles, global
user histories, file-history snapshots, paste caches, archive member listings,
and accessible home/tmp filename searches. Both the nested repository and its
parent project directory were checked. The native index contains 892 session
files; the extra parent-directory records extend into January, not May.

There is a coverage gap in the native transcripts found for the nested project:
the backup ends on February 26, while the active and work profiles' retained
records begin on August 7 and August 11 respectively. Global user history spans
May but does not preserve the corresponding assistant/tool payloads. This
explains the present May evidence gap; it does not establish that another
archive cannot recover those payloads.

The February backup archive contains 753 nested-project members, all present in
the unpacked backup. The audit verified two native parent/child joins, two exact
output matches, the distinct round-1 report hashes, and the v13 prompt mismatch.
The metadata receipt pins 31 selected records. A successful report-write tool
result and later successful skill run support the round-1 event sequence; the
audit does not assert an exact write timestamp for every later template version.

The home/tmp filename search encountered 147 permission-denied paths. Negative
findings mean **not located in accessible searched sources**, including ignored
files; they do not mean never recorded, permanently lost, or absent everywhere
on this laptop. File-history hits for v16 include later analysis/provenance
documents, which do not substitute for a contemporaneous assistant response.

## Consequences for the next registration

Keep the original frozen reconstruction labels as historical records of what
was actually run. A new register must cite this audit, use the recovered material
where verified, state remaining substitutions individually, and disclose that
the corrections follow partial execution of the original study. Do not relabel
earlier reconstructed-prompt trials as recovered-prompt trials.

The owner has specified Codex for subsequent model work. A Codex execution is a
new provider/model cohort even when it uses recovered historical instructions.
Its model identities, trace adapter, tool controls, budgets, prompt versions,
comparison targets, and handling of prior attempts need a frozen amendment
before affected experimental calls. See the current
[execution state](AGENTIC_EXECUTION_NOTES.md#current-execution-state).

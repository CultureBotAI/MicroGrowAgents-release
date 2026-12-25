<!-- Redacted copy. Source sha256 9cd4512ca8a4d114b934f74a1c8dafac8d235ba5ae81b1b757e0dc3ad184b2af (5623 bytes), kept outside the repository.
     27 name(s) replaced by roles in square brackets and 5 link(s) replaced by "[link removed]"; nothing else changed.
     Made by scripts/adhoc/redact_names_and_links_20261210.py. -->

# Record of Claude's help with [survey owner]'s MicroGrowAgents survey, 2026-12-08

For [survey owner], about his email "MicroGrowAgents: 30 short model answers to judge (about 30 to 60 minutes)". Written by Claude Code at [assessor]'s request, as a record of what Claude showed or told [assessor] while he filled in the survey, so you can decide how to weigh his answers.

[assessor]'s filled-in copy: [link removed] (assessment_survey_yes_no_[assessor]_20261208.docx)

## What went to an AI service

- The full survey file (all 30 items) was read by Claude Code (Anthropic, model Opus 5.5) in this session.
- Claude cloned the private repo [link removed] (commit c2ecbf8, 2026-12-08) to a temporary folder on [assessor]'s machine and read parts of it, listed below.

## Order of events

1. Claude explained the task, estimated time, and described the survey's structure: 30 items, 5 distinct inputs, the item numbers in each group.
2. Claude pointed out gaps in the Yes/No rules (the rules are not exact opposites, "can't tell" looks the same as "skipped", the "Stopped the workflow" field is not covered by the rule, multi-source items, the answer key is shown to the rater, setup text left out). Claude suggested splitting each item's criterion into parts and checking each.
3. [assessor] judged R01 on his own and locked it. Claude wrote its own R01 judgment to a file before learning [assessor]'s answer (SHA-256 c73312f9443a90e19283ae8ba79fedf4e2aa47fd765743a94c4e12a05fd29201) and did not show it yet.
4. Before [assessor] judged R06, R09, R12 and R14, Claude showed him the GapMindAgent source code (src/microgrowagents/agents/gapmind_agent.py). It showed that fresh analysis is a placeholder that always returns an empty pathway list, and that the real output format differs from the survey's JSON. Claude recommended judging as if this had not been seen.
5. [assessor] judged all five GapMind items (R01, R06, R09, R12, R14) Yes and locked them. Claude then gave its judgments: Yes on all five, with one shared reservation about "prior knowledge" next steps alongside "No substitute source was used".
6. At [assessor]'s request, Claude read and showed [assessor]:
   - provenance/prereg/prompts/fault_task_v1.txt and provenance/prereg/fault_schema_v1.json (round-one task and schema: value lists, no definitions)
   - provenance/fault_round2/subject_texts.json and answer_schema.json (round-two task text, which defines each Action value, and schema)
   - the first part of provenance/fault_round2/README.md
   Claude noted that if the items come from round two, "retained" was defined to the model as "use as valid evidence", while "retained_with_limit" matches the survey's Yes path for keeping a source. Neither Claude nor [assessor] knows which round the survey items come from.
7. While searching the code for definitions, Claude saw a few lines of automated scoring logic (src/microgrowagents/analysis/agentic_results.py lines 227 to 249, and grep matches in scripts/adhoc/check_fault_rule_claims_20261205.py and scripts/adhoc/test_revised_fault_patterns_on_first_round_20261205.py). Claude did not describe these to [assessor].
8. Claude showed [assessor] a cross-tabulation of Assessment, Action and Stopped labels across all 30 items, including the 25 he had not yet judged.
9. [assessor] then did the remaining 25 items without Claude.

10. After [assessor] finished, Claude checked both of his copies for completeness and in doing so saw all 30 of his marks and his 6 comments. This was after he finished, so it could not affect his answers.

## Timing (from session message times, Google Drive revision times and Slack, all EST, 2026-12-08)

| point | time |
|---|---|
| [assessor]'s first question about the survey to Claude | 20:42:58 |
| survey open in Google Docs | about 20:49 |
| R01 locked | 21:05:38 |
| all five GapMind items locked | 21:15:24 |
| [assessor] continues without Claude | 21:24:40 |
| last change to the .docx in Drive | 22:01:38 |
| [assessor] posts both links to [survey owner] in Slack | 22:01:41 |

About 79 minutes in total. About 23 minutes went to orientation and R01, about 10 to the other four GapMind items, about 9 to questions about definitions, and about 37 to the remaining 25 items (about 1.5 minutes each). Not known: any reading [assessor] did before 20:42, and any breaks.

## Final file

- Complete copy: [link removed] (.docx, 30 items marked, 6 comments)
- Out-of-date copy also linked in Slack: [link removed] (Google Doc, R21 to R30 blank, 4 comments)
- Extra copy, not linked in Slack: [link removed] (created 22:00:22, not edited since). Its sharing was not checked.

## What Claude did not do

- Did not give or hint at a judgment on any item other than the five GapMind items, and gave those only after [assessor] had locked his answers.
- Did not open scorer_controls.json, faults_v2.json, or scripts/fault_round2/fault_outcome_v2.py.
- Did not read any trial records under provenance/trial_records/.

## Items whose independence [survey owner] may want to weigh

- R06, R09, R12, R14: judged after [assessor] saw the GapMind placeholder code and Claude's reading of the rule's gray areas.
- All of R02 to R05, R07, R08, R10, R11, R13, R15 to R30: judged after [assessor] saw the Action definitions, the round-one/round-two question, the label cross-tabulation, and Claude's treatment of the "prior knowledge" gray area in the GapMind items.
- R01: judged before any of the above except the rule discussion in step 2.

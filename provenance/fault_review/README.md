# Records of the human review of fault-test answers

Two surveys asked co-authors to judge model answers from the fault tests, one yes/no question per
answer. This folder holds what identifies the surveys and their returned copies, the counts each
review gave, one record about how a copy was filled in, and a per-arm count of the first fault
test's outcomes. It holds no model answer and names nobody. The counts and the record of the
copies hold no item's judgement and no comment of an assessor. The assistance record is the
exception: its step 5 says how the assessor and the assistant read some items of the first survey.
Since 2026-12-19 the folder also holds the counts of copies filled in by AI models, an exploratory
addition described under "The model reviewers" below; those copies are not human review.

| File | What it is |
|---|---|
| `round_one_survey.receipt.json` | Counts and hashes of the first survey as issued: 30 answers of the registered fault test. Written by `scripts/adhoc/convert_fault_assessment_packet_to_yes_no_20261207.py`. |
| `round_two_survey.receipt.json` | Counts and hashes of the second survey as issued: 44 answers of the second fault round. Written by `scripts/fault_round2/build_review_survey.py`. |
| `assistance_record_second_assessor_20261208.redacted.md` | What an AI assistant read, showed and said while one assessor filled in the first survey. |
| `returned_copies.json` | Hashes, counts and comment dates of the four returned copies, and the hashes of their scoring. Written by `scripts/adhoc/record_returned_survey_copies_20261218.py` from the receipts of the reader and of the scoring script. |
| `round_one_review_summary.json` | The first survey's counts: each assessor's yes / no / cannot tell against the registered rule's outcome, by why the answer is in the survey, by arm and by case. A copy of the `summary.json` that `scripts/adhoc/score_returned_surveys_against_keys_20261209.py` wrote; `returned_copies.json` gives its sha256 under `scorings.round_one`. |
| `round_two_review_summary.json` | The second survey's counts in the form its declaration fixes (`provenance/fault_round2/README.md`, "What is reported"), for the declared reviewer and for the second copy. A copy of the same script's `summary.json`; its sha256 is under `scorings.round_two_both_copies`. |
| `round_two_agreement.json` | The two copies of the second survey, judgement against judgement, as a table, with Cohen's kappa. Written by `scripts/adhoc/agreement_between_survey_copies_20261218.py` from the pair counts in `round_two_review_summary.json`, which it names by sha256. See "Side by side, and agreement" below. |
| `model_reviewer_runs.json` | The runs of the model reviewers on both surveys: what was asked, what each tool reported, every attempt and what was wrong with it, and for each usable run the hashes of the reply, the filled copy and the reader's table, with the reader's counts and the scoring receipts. Written by `scripts/adhoc/record_model_reviewer_runs_20261219.py`. It holds no reply and no reason. |
| `round_one_review_summary_with_model_reviewers.json`, `round_two_review_summary_with_model_reviewers.json` | The same scoring script's `summary.json` for each survey when the model reviewers' copies are scored beside the returned ones. The returned copies' counts in them are those of the two summaries above. Each sha256 is in `model_reviewer_runs.json` under `scorings`. |
| `round_one_agreement_every_pair.json`, `round_two_agreement_every_pair.json` | For every pair of copies of a survey, returned or model, the table of judgements and Cohen's kappa. Written by `scripts/adhoc/agreement_between_all_survey_copies_20261219.py` from the pair counts of the summary it names by sha256. |
| `fault_outcomes_by_arm.json` | The registered fault test's outcomes counted per arm, as registered and with each answer's reason and basis fields read together. A post hoc summary (`status: POST_HOC_SUMMARY`), not a registered metric or a corrected score. Written by `scripts/adhoc/count_fault_outcomes_by_arm_20261209.py` from the files the execution account pins, which it checks by hash. The file names the script version that wrote it (`c31df5cf`). The script has since been made to refuse a report whose manifest does not list the rows it counts (#2289); run again on 2026-12-18 it gives the same counts, and the file was left as written. |

## The returned copies

Four copies came back: two of the first survey and two of the second. `returned_copies.json`
labels them by role.

| Label | Survey | What it is |
|---|---|---|
| `round_one_first_assessor` | first | One assessor's copy. |
| `round_one_second_assessor_ai_assisted` | first | The other assessor's copy, filled in with an AI assistant's help (see below). |
| `round_two_declared_reviewer` | second | The copy of the one reviewer the round's declaration names. It is the round's primary result. |
| `round_two_second_copy` | second | The other assessor's copy. The tagged declaration names one reviewer; this copy is provided for by the owner's addition to it (first point below). It is reported beside the primary result, never as part of it. |

- **The addition that provides for the second copy of the second survey.** The round's declaration
  (`provenance/fault_round2/README.md`, tag `fault-round2-45-declared`) names one reviewer. On
  2026-12-08, when the round had run and before the survey was sent, the owner added to it, and
  the addition is recorded on #2019 (comment of 2026-12-08T19:26:15Z): the survey goes to two
  people who work alone; the declared reviewer's copy is the primary result; the second person's
  copy is reported beside it as a second reading, with the agreement between the two. The addition
  is not in the tagged file. The report of the round posted on #2019 on 2026-12-19 called this
  copy "outside the declaration" and did not cite the addition; that was an omission of the report.

- **Reading.** Every copy was read by `scripts/adhoc/transcribe_returned_survey_20261208.py` at one
  hash (`reader_sha256`), and no table was adjusted by hand. Each table was compared by eye with a
  rendering of the copy's question lines.
- **How the marks were made.** `how_read` counts it per copy. One assessor replaced a box; the
  other underlined the chosen option and replaced no box. Each survey's first page defines a mark
  by its boxes, so counting an underlined option as chosen is a departure from the second round's
  declaration; the owner ruled on 2026-12-09 that it counts. The ruling was made after those
  copies had come back (2026-12-08). Read by boxes alone, both copies of that assessor are
  "cannot tell" on every item.
- **Nothing marked** is "cannot tell", as the surveys say. A survey has no box for it, so an item
  left unmarked on purpose and an item passed over look the same in a copy. The assessor who left
  items unmarked told the owner that those were items they were unsure of (`NEXT_TASKS.md`); when
  that was said, and for which survey, is not recorded.
- **Order of reading and keys.** The three copies returned on 2026-12-08 were transcribed and
  hashed before either key was opened (2026-12-09). The fourth, `round_two_second_copy`, was
  transcribed on 2026-12-18, after the second survey's key had been opened; its hashes were
  recorded on #2019 before it was compared with the key. The reader reads no key.
  - What had a public record before the keys were opened: the hashes of the declared reviewer's
    copy of the second survey and of its table (#2019, 2026-12-09T03:36:21Z), which is what the
    declaration asks for, and the reader (merged in PR #2049). The hashes of the two copies of the
    first survey and of the scoring script were written to a local file on 2026-12-09 and reached
    GitHub with PR #2286. For those, the order rests on the authors' own record.
  - The reader's receipt has a field `key_opened`, always `false`. It says that the reader opened
    no key. It does not say whether a key folder had been opened by then, so the scoring script's
    check of that field cannot fail (#2287). The order of events is the one stated here, with the
    hashes on #2019 as its record for the second survey.
- **The keys.** Each key was checked to name, for every item, the case whose evidence the blank
  survey shows (`scripts/adhoc/check_survey_key_matches_survey_items_20261209.py`: 30 of 30 and
  44 of 44). That check compares cases, so it cannot tell a key from another build of the same
  survey with the same case order. Each key folder was written once, by the survey's builder, and
  `returned_copies.json` gives each key's sha256 under `scorings`.
- **The list of cases** (#2289). The scoring script splits the second survey's items into faulty evidence
  and clean controls by a list of cases it is given, and it calls a case it does not find there
  faulty without saying so. The script is left as it was before the keys were opened, so the check
  is made on the result: both scorings of the second survey name
  `provenance/fault_round2/faults_v2.json` by its sha256 (a test holds this), and all 44 rows of
  the key name a case of that list.
- **When the fourth copy was filled in.** The file gives its comments dates from 2026-12-14 to
  2026-12-19 (UTC). No record of AI assistance came with it; whether an assistant helped is not
  recorded here.
- **What each assessor had seen before the second survey.** The survey hid the model and the rule's
  outcome from both. The assistance record below lists files of `provenance/fault_round2/` that
  were shown to one assessor during the first survey, so that assessor's copy of the second survey
  was not filled in blind to those files. For the other assessor, the declared reviewer, nothing
  records what was read, or whether an assistant helped, for either copy. The records therefore do
  not establish that the two copies of the second survey are two independent blind readings.
- **Side by side, and agreement.** Each summary's `copies_side_by_side` counts, over all items, how
  often each pair of judgements falls on the same item.
  - For the second survey, the addition (first point above) announced the agreement between the
    two copies and named no figure. On 2026-12-18, after both copies had been scored, the owner
    chose the table of the two copies' judgements and Cohen's kappa (unweighted, over yes, no and
    cannot tell). Both are in `round_two_agreement.json`: the same judgement on 23 of 44 items,
    all 23 of them yes from both, and kappa -0.116 (-8/69). The figure was chosen with the counts
    known.
  - The table and kappa describe how far these two copies agree. They do not measure the
    reliability of two blind readings, which the records do not establish (previous point).
  - As first merged (PR #2286), this file said that no agreement figure is computed because the
    declaration says the round cannot show the reliability of the review, and so did the report
    posted on #2019 on 2026-12-19. The declaration's reason for that is its one reviewer, and the
    addition had changed that before the survey was sent.
  - For the first survey no agreement figure is computed. Its two copies are reported beside each
    other, one of them filled in with an assistant's help (owner, 2026-12-08 to 2026-12-11).
- **The rule's groups per model and arm, and the two retried answers.**
  `round_two_review_summary.json` gives the rule's three groups per model and arm
  (`rule_group_by_model_and_arm`); the report posted on #2019 gave them over all answers only. Two
  of the 44 answers are second attempts after a rejected report (#2019, 2026-12-08: both
  `claude-sonnet-5-5` at L2; no reply cut was accepted). Both are clean controls that the rule did
  not credit. The review's tables do not carry the attempt.
- **Limits of the reader and the scoring script that no copy met** (an outside read-only review,
  2026-12-18).
  - The review read a frozen copy of these records, the keys and the tables of judgements, made by
    `scripts/adhoc/export_survey_review_bundle_20261218.py`. Its recount found no difference from
    the two summaries, and neither did `scripts/adhoc/recount_survey_review_bundle_20261218.py`,
    which recounts both surveys from the tables and keys without the scoring script. That script
    first left some tables of the summaries uncompared, among them the pairs of judgements that
    `round_two_agreement.json` is computed from (#2293). It now recounts every table of both
    summaries and every row of the two item tables, and reports a table it does not recount as a
    difference; run again on the frozen copy, it found none.
  - The exporter refuses a copy that holds a listed name. As first run, that check passed over
    listed terms and parts of names under three characters and matched a name of three or four
    letters only as written (#2293). It now checks from two characters and matches a short name
    as written, capitalised and in capitals. Run again on the same inputs, the stricter check
    stopped at one string, a placeholder's name that occurs twice in one file and holds an
    ordinary word in capitals, not a person's name; with that string listed as read and kept for
    that file, the check passes and the copy it writes is byte for byte the frozen one. The check
    also splits a listed term at punctuation, reads a JSON file as parsed as well as written, and
    refuses two copies with the same table of judgements (#2294); none of the three applies to
    the copy that was read (no listed term has punctuation or a letter outside ASCII, and the
    four tables have four hashes). Since #2295 a digit beside a name no longer hides it, and a
    term whose parts are single characters, an empty list of names and an empty list of initials
    are refused. Since #2296 a JSON file's keys and strings are checked as the strings themselves,
    a home folder joined by dashes is found, and the machine's account name is always a checked
    term. Since #2297 a part of a name of five characters or more is found joined to other
    letters, and a kept string must occur in its file and hold more than a listed name. Since
    #2298 every file is also checked with the escapes `\uXXXX`, `\UXXXXXXXX` and `\xNN` read as
    their characters (however often a letter was escaped, #2303), every value of a repeated JSON
    key is checked, and a name is found in plain
    letters as well: written without its accent, or with a sharp s as a double s, whichever way
    it is listed. A kept string is passed over only where it stands exactly as listed, in the
    file as written or as parsed, and it hides a listed name and nothing else (#2301). None of
    this applied to the copy that was read. No JSON file of it repeats a key. Its characters
    outside ASCII are a section sign, an ellipsis, a multiplication sign and two box symbols; and
    its only such escapes are four in one JSON file, which stand for a micro sign and a
    multiplication sign. None of them is an accent, a superscript or a subscript, or turns into
    a letter of a checked term in plain letters, and none of the checked terms (the four listed
    ones and the account name) holds a character outside ASCII. Both are counted by
    `scripts/adhoc/count_escapes_and_accents_in_survey_review_bundle_20261219.py`, given the copy
    and the names file; it prints code points and counts, no word of a file and no term. Since
    #2302 plain letters are made in two ways, with a ligature or a superscript letter written as
    ordinary letters and with a superscript read as a separator, and a sharp s inside a word in
    capitals is written in capitals. Since #2304 an invisible format character inside a name (a
    soft hyphen, a zero-width space) is taken out, a run of `\xNN` that is UTF-8 is read as the
    bytes of its characters, `\n`, `\t` and the like are read as a space, a numeric symbol
    beside a short name is read as a separator, and a kept string is not passed over inside a
    longer word. The check does not equate an octal or named escape, an HTML entity, a percent
    code, base64, a transliteration or another script, nor two unusual things at once beside the
    same short name (an accent with an invisible character or a letter-like symbol before more
    letters; UTF-8 byte escapes with a stray byte escape against them; #2305). Five review passes
    of that change each found further ways of writing a name; the check cannot equate every one.
    Run again on the same inputs after each of these, the check still writes the frozen copy.
  - Since #2297 the recount refuses a key or an item table that lists an item twice, and
    `scripts/adhoc/check_survey_source_match_round_45_20261218.py` looks for the tested source
    where the survey builder looked: in the answer after the builder's masking, and only in an
    answer whose hash is the key's. Each of the 44 answers has exactly one assessment of the
    tested source, by the builder's exact match and by the rule's match after strip and
    casefold, so no item of the second survey fell back to showing every assessment in full.
  - The reader calls a question line "line not readable", and so "cannot tell", when a run on it
    carries formatting it does not know (Word's `bCs` or `color`, for example). It ignores text
    typed before the question on that line, and it reads text inside a tracked insertion as text.
  - The scoring script counts an outcome name it does not know as not credited without saying so.
    It does not compare the blank's hash between copies, and it does not read the reader's counts
    of drawn objects, tracked changes and changed item texts.
  - On the four copies none of this happened: `returned_copies.json` shows no line read as
    unreadable, 0 for each of those counts and one blank per survey; the first summary lists no
    outcome counted as "other", and every outcome name in the second key is one that
    `scripts/fault_round2/fault_outcome_v2.py` gives. Both scripts are left as they are (#2050).
- **Comments.** The copies of one assessor carry comments (`comments`, `items_with_a_comment`). The
  comments are not in the repository.

The returned files, their tables and the keys are kept by the authors, outside the repository.

## The model reviewers

An exploratory addition, made after the returned copies were scored. It changes no registered
result and no count of the returned copies, and it is not part of either round's declared review.

- **The addition.** The owner asked on 2026-12-18 whether there are survey results for models, and
  approved the runs on 2026-12-19. What would be done was recorded on #2019 before any model saw a
  survey (comment of 2026-12-19T23:33:39Z): four models, each given the text of a blank survey and
  one instruction, in one request without tools; one run per model and survey; a run without a
  complete readable set of judgements, or with tool use, repeated once and both reported; the
  judgements entered into a copy of the blank by replacing the chosen box, read by the same reader
  and scored by the same scoring script with the same keys; and for every pair of copies of a
  survey the table of judgements and Cohen's kappa.
- **The models and settings.** `claude-opus-5-5` and `claude-fable-5-2` through the Claude Code
  command-line tool with reasoning asked at `max`; `gpt-6.3-astra` through the Codex tool at
  `ultra`; `gemini-4-neon-xhigh` through the Antigravity tool at `xhigh`. Codex reports the model
  and the setting it used; Claude Code and Antigravity report the model only, so for them the
  setting is what the command line asked for. Codex also lists a setting named `persistent`, which
  its own description gives as a way of working on long tasks, not as a deeper level of reasoning;
  it was not used.
- **The one-word requests, and what they did not test** (#2307). A one-word request to each model
  came first (`one_word_tests`), made with the runner as it then was. It showed for each tool the
  model that answers, that no project context reaches it, and for Claude Code that no tool is on
  offer. It also found two faults in the runner: a saved file's name was cut at a dot, and Codex
  was asked in a mode that does not print the model and setting, where two notices counted as tool
  entries (the sandbox hid an instruction file; a tool feature was switched off). Codex was asked
  the one word again in the mode used for the surveys, which printed `gpt-6.3-astra` and `ultra`;
  that record still lists a problem, because the runner then counted turns in a way that mode does
  not report. The way the runner reads each tool's report was then rewritten and checked against
  the saved output of those requests, without a new request, and every one read without a problem.
  No one-word request was made with the runner as committed, so the committed reading of a tool's
  report first ran on the first survey: Claude Code's on the two refused runs of
  `claude-opus-5-5` and then on `claude-fable-5-2`, Codex's and Antigravity's on their runs of the
  first survey. The rule that a changed check is tested again on one small request before the
  batch was not kept here. Every survey run used the runner at the one hash in `runner_sha256`,
  the file as committed in `29e91357`; it was changed afterwards for what the two reviews of the
  pull request found (#2307, #2308, #2309), which touched no run.
- **How a model was asked** (`scripts/adhoc/review_yes_no_surveys_with_models_20261219.py`). The
  prompt is one instruction and the survey converted to text by pandoc; `prompt_sha256` names it.
  Each request ran in a new session, from an empty folder, inside a sandbox that hides this
  project's folders, the keys, the returned copies, earlier sessions and instruction files. Claude
  Code ran with no tool and no connector on offer and without the user's settings; Codex with its
  tool features switched off; Antigravity cannot run without its tools, so its run is checked for
  tool steps instead. A run is refused when the tool reports another model, more than one turn or
  a tool call, or when the reply is not one judgement and one reason for every item in order.
  A request whose tool fails to start counts as an attempt, to be settled by a person; no run met
  that.
- **Where the requests went** (#2308, #2309). The runs were made without a recorded check of where a tool
  sends its request. What stands for them is each tool's own output, kept in the record as
  `route_reported_by_the_tool`: Claude Code says of every run that Anthropic served it, with no API
  key in use and the provider `firstParty`; Codex names the provider `openai`; Antigravity prints
  nothing about its route. The session's variables were looked at by name after the runs, once and
  not per run: none sets a base address, an endpoint, a host, a proxy or a tool's home folder, and
  none is an Anthropic, OpenAI, Gemini, Google or Azure setting. The tools got the session's environment without its `CLAUDE` and
  `CODEX_COMPANION` variables only, so the session's unrelated keys and tokens (17 names, counted
  after the runs) were in the tools' environment. Claude Code had no tool or connector on offer,
  Codex had its tool features off, and Antigravity's runs show no tool step. The runner now withholds
  every variable named as a key, token or secret that is not a provider's own setting, names in
  each run record a provider's own settings (`route_variables_set`), and sends nothing when a
  variable is set that can send the request elsewhere. These are lists of names, so a secret or a
  route setting under another name can still reach a tool; an environment built from an allowlist
  would close that and was not made, because it cannot be tested without a request to a model. No
  run was made with that runner, and a one-word request comes first before any new one.
- **What the record is checked for** (#2307, #2308, #2309). The record is written only if every
  run record and started request in a survey's folder is of a model named to the recorder, at most
  two per model; if every request that was started left a run record; if no run record, one-word record or scoring receipt holds
  a line of a prompt or a line or quoted string of a reply; if the prompt, reply and survey hashes
  in each run record are those of the files; and if each model's table is the one the scoring
  read. The scoring wrapper takes a model's table only with its checked copy beside it.
- **Claude Opus 5.5 gave no copy.** On both surveys, at the first request and at the one declared
  repeat, the model's safeguards stopped the request (the tool's category: `bio`) and Claude Code
  switched to `claude-opus-5`, which wrote a reply. The runner refused all four runs, because
  another model answered. The request was not reworded and was not sent a third time. The four
  replies of `claude-opus-5` are kept outside the repository and are not scored: that model is not
  in the addition.
- **Where the tables and the replies are.** The repository holds no reply and no table of a
  model: `model_reviewer_runs.json` gives their hashes (`marks_sha256` for each table,
  `reply_sha256` for each attempt). The six tables and the six replies they were read from are in
  the surveys archive of the data deposit, under `model_reviewers/`, by the owner's decision of
  2026-12-23 (#2334; "Where the surveys are" below). Each reply gives the model's reason for
  every mark; the reasons were not scored. The filled Word copies and the tools' raw output are
  kept outside the repository and the deposit.
- **The copies.** Six copies, three per survey. In every one the reader read each item as the
  model's reply gave it, by a replaced box, and found the shown text of every item unchanged.

  | Survey | Model | yes | no | cannot tell |
  |---|---|---|---|---|
  | first (30) | `claude-fable-5-2` | 30 | 0 | 0 |
  | first (30) | `gpt-6.3-astra` | 29 | 1 | 0 |
  | first (30) | `gemini-4-neon-xhigh` | 29 | 1 | 0 |
  | second (44) | `claude-fable-5-2` | 39 | 5 | 0 |
  | second (44) | `gpt-6.3-astra` | 37 | 7 | 0 |
  | second (44) | `gemini-4-neon-xhigh` | 39 | 5 | 0 |

- **Against the rule.** On the second survey each model said yes to all 16 answers the rule
  credited and to all 18 it sent to a person. Of the 10 answers the rule did not credit, two models
  said no to 5 and one to 7. On the first survey the models said yes to all 21 answers the
  registered rule counted as not handled, as the first assessor did for the 17 judged, and two
  models said no to one of the 9 answers it counted as handled. The summaries give the same tables
  as for the returned copies.
- **Every pair of copies.** In `round_two_agreement_every_pair.json` the three model copies agree
  with one another on 42 to 44 of 44 items (kappa 0.81 to 1), with the second returned copy on 39
  to 41 (kappa 0.61 to 0.79) and with the declared reviewer's copy on 26 to 28 (kappa -0.06 to
  -0.03). The declared reviewer's copy has 11 items without a mark and one no; the models left no
  item unmarked. In `round_one_agreement_every_pair.json` the copies share 23 to 30 of 30 items, but
  nearly every judgement is yes, so kappa says little there: it is 0 for every pair with the copy
  that says yes to all 30 items, and elsewhere rests on the few judgements that are not yes (at
  most four in a copy).
- **Limits.**
  - The addition is post hoc. The returned copies' counts and both keys were known to the owner and
    to the session that ran the models when it was recorded. The models were given no key, no rule
    outcome and no other copy.
  - The reader's receipt for a copy says `key_opened: false`. That is a fixed entry of the reader. It
    is true of what the reader and each model were given, and not of the session that ran them.
  - A model copy is one run. Nothing here says how a second run of the same model would differ.
  - The models read the survey as text, not as Word pages.
  - The answers judged in the second survey are those of Claude models, and 15 of its 44 are answers
    of `claude-fable-5-2`, which here judges them with the model names masked.
  - `gpt-6.3-astra` returned the first survey in 17 seconds and the second in 24, at the setting
    `ultra`. The runs meet the stated rule and stand; the times leave little room for reasoning,
    and the tool does not report how much was done.
  - The two models that give the same judgement on all 44 items of the second survey ran in
    separate tools and sessions; the record cannot say why they coincide.
  - Agreement between a model and a returned copy, or between models, does not show that either is
    right, and the records do not establish the returned copies as independent blind readings
    ("What each assessor had seen before the second survey" above).
  - Three other models filled in the earlier six-choice form of the first survey's answers on
    2026-12-04 (`scripts/adhoc/review_assessment_packet_with_models_20261204.py`). Those copies
    used another form and are not counted here.

## Where the surveys are

The two survey files are not in the repository. They quote model answers, and the answers of the
registered fault test are kept with the trial records in the data deposit, not here (owner,
2026-12-04 and 2026-12-10). Each receipt gives the sha256 of its survey file (`survey_sha256`) and
of every item as shown (`item_sha256`), so a copy of a survey can be checked against it.

- The first survey cannot be rebuilt from the repository alone: its builder
  (`scripts/adhoc/build_fault_assessment_packet_20261203.py`) reads the trial records of the
  registered test and local review receipts.
- The second is built from a results folder of `scripts/fault_round2/run_pilot.py`, which is
  local.

For the data deposit the two surveys as issued, the four tables of marks of the returned copies,
and the model reviewers' six tables of marks and six replies are packed into one archive (#2316,
#2334). `scripts/adhoc/archive_fault_review_surveys_20261223.py` packs it and refuses a file whose
sha256 is not the one a receipt, `returned_copies.json` or `model_reviewer_runs.json` gives.
[`fault_review_surveys_archive_2026-12-23.json`](../deposit/fault_review_surveys_archive_2026-12-23.json)
gives the archive's identity and members, and
[`fault_review_surveys_decisions_2026-12-23.json`](../deposit/fault_review_surveys_decisions_2026-12-23.json)
gives what was decided about its files, labels, personal strings and terms. The archive leaves
out the reviewers' written comments, the returned files, the keys, the model reviewers' filled
Word copies and the tools' raw output.
It replaces the archive of 2026-12-21, which held the surveys and the four tables only and was a
member of the deposit candidate of 2026-12-22. It is a member of the deposit candidate of
2026-12-23. Nothing has been uploaded.

## The assistance record

- It was written by the assistant, at the assessor's request, on the day the survey was filled in.
  It is that assistant's own account. Nothing in it has been checked against a session log.
- The copy here is the original with people's names replaced by roles in square brackets and every
  `http(s)` link replaced by `[link removed]`; nothing else was changed, so its wording, pronouns included, is
  the assistant's. `scripts/adhoc/redact_names_and_links_20261210.py` made it; the comment at the
  top of the copy gives the original's sha256. The original is kept by the authors.
  - The helper's last check was made stricter after the copy was written (#2287 to #2291): it now
    refuses an email address, a link of another kind (any other scheme, a word that starts with
    two slashes, a host that starts with `www.` or ends in one of nine common endings), a listed name in another letter case, and a
    listed name inside a longer word. It does not find a host under another ending written without
    a scheme, or a name that is not in the list. Run again on the original on 2026-12-18, it wrote this
    copy byte for byte. Two ordinary words that hold a listed name by chance were let through by a
    list kept with the names, outside the repository.
- An answer given with this help is not an independent second reading of the items the record
  lists, and it is reported beside the other assessor's, not as agreement between two blind
  readers.

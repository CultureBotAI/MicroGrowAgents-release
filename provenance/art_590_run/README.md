# Files of ART's 590 nm run

Five files of ART's 590 nm run (November 2026). The bench operator (`agent:expert_naseem`), who ran it, released them on 2026-11-30 ([#1787](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1787)). They are unchanged copies. `sources.json` gives each file's origin, size and SHA-256.

| File | What it is |
| --- | --- |
| `config_used.json` | The run's configuration. The run's state record fingerprints the canonical JSON of the configuration it loaded, and this file gives the same fingerprint. |
| `state.json` | The run's own record of its stages, their start and finish times, and the fingerprints of its inputs. |
| `excluded_wells.csv` | The four wells of design MPOB_001, left out of training and scoring. |
| `environment_freeze.txt` | A package list read on 2026-11-28, after the run, from the ART Docker image that the person who ran it identifies as the run's. The run did not record the image's id, and it imported ART itself from a mounted copy of ART's repository. |
| `DECISION_RECORD.md` | The decisions behind the run, written by the person who ran it and sent on 2026-11-30. |

**Terms.** CC BY 4.0, as the person who ran it stated on 2026-11-30 ([the terms record](../deposit/operator_terms_2026-11-30.json)). Credit them with these files. The attribution text they prefer is not yet recorded ([#1411](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1411)).

**Left out.** The run used ART at commit `ac26b2a` with one uncommitted local change. That change contains lines of ART's source code, so it is left out at their request, and the terms record gives their description of it. These are not held here either (`gap:r2_art_590_run_not_held`):
- the trained model;
- the run's decision log, its scripts and its other outputs;
- its software environment, of which only the package list above is held;
- its other inputs, such as the search bounds;
- ART's code.

**Fingerprints of files that are not held.** `state.json` records the SHA-256 of the run's search-bounds file, and the first 16 hex digits of the SHA-256 of the local change to ART. Neither file is held here. The owner decided on 2026-11-30 that `state.json` ships as it is, with both fingerprints ([#1849](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1849)): they identify the files but reveal none of their content.

**Reading the files.** The files use the operator's round names. DBTL1 is Round 2 in this repository; DBTL3 is the operator's label for this run (`dbtl3_590`), not a round of this repository. Where they mention the 740 nm run, they mean ART's earlier run on the same plates, which this release leaves out ([#1805](https://github.com/CultureBotAI/MicroGrowAgents-dev/issues/1805)).

**Checked here.** `scripts/adhoc/check_art590_decision_record_20261130.py` reads the figures and settings the decision record states. It compares them with the tracked tables, the run's configuration and state record, and the Round-2 raw reads. The gap record summarizes the result.

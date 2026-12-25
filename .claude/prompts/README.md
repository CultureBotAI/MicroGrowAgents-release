# Claude Code Prompts

This directory holds the generation prompts used with MicroGrowAgents' Claude Code skills and agents. The review prompts described below are no longer tracked; `docs/RELEASE_CONTENT_POLICY_AUDIT.md` lists them and says how to restore them.

## Two kinds of prompt, with opposite design rules

**GENERATION prompts** (`GENERATE_*`, `SUGGEST_*`, `FILE_ORGANIZATION_*`) tell the model
what to produce. Being long and specific is correct for these: the enumerated requirements
ARE the specification, and vagueness produces the wrong artifact.

**REVIEW prompts** (`VALIDATE_*`, `REVIEW_*`) ask the model to find what is wrong. Here the
same specificity is a defect, and this was measured rather than assumed on 2026-07-29:

> PR #95 was reviewed twice with prompts enumerating 14–17 questions and naming the exact
> numbers to verify. Both passes found real, confirmed errors. A third pass on the same
> branch with a ~50-line prompt naming nothing found **five more**, of a different and more
> structural character — a headline statistic computed over a column the author had excluded
> by name, a provenance sidecar contradicting the data beside it, a tracked file written
> outside the replay's restore boundary. The directive prompts had largely returned
> verification of the list they were handed.

Worse, `VALIDATE_FRONTIER_CORRECTION.md` had restated the team's claim to its reviewer
including an "F = 0.70 / 0.76" statistic that was later **retracted** — so it was supplying a
withdrawn number as established background.

**The rule for review prompts:** state what to review, the operational constraints, and any
CONTEXT that is hard to reconstruct from the artifact (how a file is generated, which of two
plates a label refers to, that the document deliberately quotes its own superseded values).
Never supply DIRECTION — enumerated questions, numbers to check, "look hardest at X", or a
restatement of the claim under review.

All five `VALIDATE_*` prompts and the reusable `REVIEW_BRANCH.md` were rewritten to that rule
and now run 65–81 lines. `REVIEW_PR88.md` and `REVIEW_PR95.md` record what was asked at the
time; `REVIEW_BRANCH.md` is the one for new work. None of these review prompts is tracked. A
fresh clone needs them restored (`docs/RELEASE_CONTENT_POLICY_AUDIT.md`) before the
`scripts/review_*_codex.sh` runners can work; without them, a runner stops with an error.

Runner constraint: `scripts/review_*_codex.sh` send everything from the first `^<role>` line
onward, so that tag must remain the first XML tag in the file, and `{{EXTRA_FOCUS}}` must
appear inside the body rather than only in the human-facing header.

## Available Prompts

### GENERATE_ORGANISM_MEDIA_TABLES.md
**Purpose:** Generate organism-specific media formulation TSV tables

**Target:** Methylorubrum extorquens AM-1 with MP medium as base

**Output:** 5 publication-ready TSV tables
1. Organism-specific ingredient properties
2. Medium variations for experimental goals
3. Cofactor requirements
4. Alternative ingredients
5. Growth condition predictions

**Resources Used:**
- 17 agents (MediaFormulationAgent, GenomeFunctionAgent, KGReasoningAgent, etc.)
- 11 skills + 1 workflow (recommend-media)
- KG-Microbe (1.5M nodes; 5.17M edges loaded, snapshot ~6.3M — #435)
- Genome annotations (57 genomes, 250k annotations)
- Literature evidence (166 files, 158 DOIs)

**Estimated Runtime:** 5-10 minutes
**Expected Output Size:** ~100-200 KB (5 TSV files + documentation)

## Usage

Each prompt file contains:
- **Context:** Background and objectives
- **Resources:** Available agents, skills, and data sources
- **Implementation Steps:** Detailed step-by-step instructions
- **Expected Outputs:** Table specifications and quality metrics
- **Success Criteria:** Validation checkpoints
- **Usage Examples:** Code snippets and commands

## How to Use

1. Read the prompt file to understand the workflow
2. Follow the implementation steps sequentially
3. Use the provided code examples as templates
4. Validate outputs against success criteria
5. Export results using the specified formats

## Adding New Prompts

When creating new prompts, include:
- Clear objective and context
- Complete resource inventory (agents, skills, data)
- Step-by-step implementation guide
- Expected output specifications
- Quality metrics and validation criteria
- Working code examples
- Version and date metadata

## See Also

- `.claude/skills/` - Claude Code skill definitions
- `src/microgrowagents/agents/` - Agent implementations
- `src/microgrowagents/skills/` - Skill implementations
- `data/exports/` - Example TSV export outputs
- `CLAUDE.md` - Project-wide Claude Code instructions

---

**Version:** 1.0.0
**Last Updated:** 2026-01-11

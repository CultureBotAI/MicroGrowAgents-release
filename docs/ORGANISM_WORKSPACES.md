# Isolated organism and project workspaces

Managed organism/program directories extend
the [frozen case workflow](ORGANISM_PROJECT_FORMAT.md). Registering a program creates
storage and identity records before a medium is selected; it does not establish
scientific readiness.

## Create storage outside legacy campaigns

Run these commands from a source checkout. Replace protected paths with the
actual legacy roots; each `--protect` is an exclusion, not an import. Use a new workspace
path outside the source checkout, as here. This is a fresh-installation example with
placeholder organism and program names.

```bash
uv run microgrowagents init-workspace --out ../organism-workspaces \
  --protect /absolute/path/to/am1/data \
  --protect /absolute/path/to/am1/outputs \
  --protect /absolute/path/to/am1/.claude/provenance
uv run microgrowagents init-program ../organism-workspaces \
  --organism-id example_organism_x1 \
  --name 'Example organism' --strain X1 --program first-program
uv run microgrowagents validate-workspace ../organism-workspaces
```

Workspace roots cannot overlap protected directories in either direction, including
resolved path aliases. They cannot be nested. Organism, program and case keys use
lowercase letters, digits, underscores and hyphens to avoid case-insensitive filesystem
collisions. Existing directories and conflicting organism registrations fail.

Each program owns `incoming/`, `evidence/`, `models/`, `results/`, `cache/`, `provenance/`
and `cases/`. Additional programs get new directories under the organism's `projects/`;
additional organisms get siblings under `organisms/`.

## Freeze a managed case

After review, place independently copied scientific inputs inside the program's
`incoming/`, `evidence/` or `models/` directory. The organism profile's `id`, `name` and
`strain` must match registration. Conditions and bounds retain the strict
[case input contract](ORGANISM_PROJECT_FORMAT.md); registration adds no defaults.

```bash
MGA_PROGRAM=../organism-workspaces/organisms/example_organism_x1/projects/first-program
uv run microgrowagents init-project \
  --workspace ../organism-workspaces --program first-program --case-id baseline-v1 \
  --organism "$MGA_PROGRAM/incoming/reviewed/organism.yaml" \
  --medium "$MGA_PROGRAM/incoming/reviewed/medium.yaml" \
  --response "$MGA_PROGRAM/incoming/reviewed/response.yaml"
uv run microgrowagents validate-project "$MGA_PROGRAM/cases/baseline-v1"
```

Optional evidence, annotation/model and corpus flags remain available. Supplied source
paths must belong to this program's intake/evidence/model area; dependency files and
evidence attachments are checked and copied by existing importers. Direct AM1 input or
output paths are rejected. A deliberate copy and source-scope review are required
before reusing a scientific artifact.

`--workspace`, `--program` and `--case-id` are required together and cannot be combined
with `--out`. The Python `create_project` API detects managed destinations and enforces
layout, identity and input locality too; spelling the managed destination as `--out`
does not bypass the checks.

The frozen `project.json` records workspace UUID, organism, program and case identities.
Loading checks this binding against the actual directory. Moving a case between programs,
detaching it from its workspace, or changing identity fails before scientific state is
accessed. Moving an entire workspace is supported if exclusions remain valid. Copying
an entire workspace is a backup, not a new identity.

## Run and check

Existing `recommend`, `design`, `project-fba` and `analyze-project` commands take a case
directory. Their database, cache, outputs and provenance stay inside that case. Received
response CSVs must also be inside its program's intake/evidence/model area; their exact
bytes are copied into the new analysis. Source applicability still requires review;
a directory name cannot establish it.

`validate-workspace` checks protected-root separation and rejects symlinks, hard links
and special files throughout the managed tree. Managed case access repeats these checks.
Use `validate-project` for frozen hashes, database rows and scientific readiness;
workspace validation does not replace that check.

Do not use linked databases/results or shared scientific caches. Do not run legacy
commands that default to repository-global data, outputs or provenance. These guards
cover managed APIs, not arbitrary code or concurrent manual filesystem changes. The
workspace lives outside the source checkout and is never committed here (see the
organism-content boundary in `AGENTS.md`): maintain an independent backup without using it
as a second active workspace or sharing mutable files.

## Software checks

`tests/test_organism_workspace.py` exercises two organisms, multiple programs, repeated
run names, actual designs, protected-root overlap, traversal, identity mismatch,
input/response locality, link rejection and moved/detached cases. Its AM1 sentinel
remains unchanged. Synthetic fixtures do not validate any organism's cultivation parameters.

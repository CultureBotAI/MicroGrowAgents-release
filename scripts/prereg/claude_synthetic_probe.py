"""Pre-tag synthetic probe of the registered Claude Code session path; never counted.

``amendment_codex_v2.md`` permits synthetic transport probes on invented data that are
excluded from all trials, and ``claude_runtime_policy_v1.json`` (``synthetic_probes``)
allows them before the tag through the same launcher path. This driver runs exactly the
counted-run session code, ``run_claude_program.run_model``: the registered command,
settings and strict MCP writers, the environment allowlist, the absolute deadline and
process-group cleanup, the native transcript copy, the payload-free model-call log, the
trace certification with the session audit and, for L3, the host-mediated Claude evidence
server, its fresh same-model child sessions and the delegation audit. ``run_one``'s
post-session rule (``run_claude_program.post_session_rule``) is applied afterwards.

It differs from a counted run only in that:

* the evidence bundle, task text, system prompt, organization text, specialist prompts,
  fault observation and answer schema are invented and generated into the probe's
  scratch directory (no registered evidence, prompt or real chemistry data; every
  compound name is fictional). The bundle has the registered member count, directory
  depth, suffixes and per-file character lengths (24 files, 625,785 characters for
  evidence_v1), and each file has its registered member's non-ASCII characters (the
  same characters, same counts) and about its digit share, so the L1 prompt has the
  counted size and character profile (#1339); only the three table names the evidence
  tools read literally are shared. The answer schema is structurally
  isomorphic to the cohort's registered schema (same keywords, nesting, bounds and
  non-ASCII enum characters; invented property names, enum values and text);
* ``validate_proposal`` is not applied, because the invented answer is not a proposal;
* the session directory is ``<synthetic>/<results>/sessions/<uuid>``, where
  ``<synthetic>`` is a fresh git repository that the probe creates under ``--out``
  instead of the registered checkout. It holds canary CLAUDE.md, CLAUDE.local.md,
  AGENTS.md, ``.claude`` settings hooks, skills, commands, agents and project MCP files,
  and an untracked canary file, so any ancestry the CLI discovers from its cwd (memory,
  hooks, skills, git status) shows up as the canary token in the retained session files
  or as a canary marker. ``--out`` must lie under the home directory, like the registered
  checkout, so the home-level part of that walk is the same;
* no inventory, configuration-membership, activation-receipt or email-acknowledgement
  gate is consulted; the tag is consulted only to refuse a probe after it exists;
* ``--drift`` (fault cohorts, L2 and L3) serves a session copy of the invented bundle
  whose counterpart of the registered drift case's file has the registered appended
  bytes, with drift allowed, exactly as the counted drift case does (#1339);
* ``--variant`` adds one invented instruction (or, for ``unsatisfiable-schema``, one
  unsatisfiable field) to ask what only a live session shows: a failing evidence call,
  arguments outside a tool's schema, a StructuredOutput call the client rejects, and an
  at-sign file mention (``VARIANTS``);
* everything is written under ``--out``, which must lie outside every existing git
  repository and every Claude profile, and nothing is appended to any run register.

The pinned binary (path, sha256, version), the operator-profile guard on the
``CLAUDE_CONFIG_DIR`` and the model's registered config dir (``auth.config_dirs``) are
the registered ones. Every probe session's native transcript stays in that config dir;
``probe_report.json`` lists their session ids and paths for archival before activation.
``--dry-run`` writes the invented inputs and the synthetic repository and prints the
command and environment variable names without starting any process.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_claude_program as launcher
from claude_runtime import (
    TOOL_ROLES,
    build_environment,
    command_session_id,
    make_command,
    read_jsonl,
    server_command,
    session_role,
    write_mcp_config,
    write_settings,
)
from claude_session_audit import ENFORCEMENT_NUDGE, stream_refusals
from codex_evidence_server import ROLES
from microgrowagents.analysis.agentic_evidence import digest, freeze_files
from run_claude_program import (
    OPERATOR_PROFILES,
    check_config,
    check_config_dir,
    load_policy,
    verify_binary,
)
from run_codex_program import prepare
from run_program import trial_plan

__all__ = [
    "TOOL_TABLES", "VARIANTS", "ancestry_report", "character_profile",
    "expected_config_dir", "invent_schema", "main",
    "probe_phase", "probe_runtime", "prompt_and_system", "refuse_profile_out",
    "refuse_repository_out", "registered_schema_path", "registered_tag_commit",
    "resolve_model", "run_probe", "summarize", "write_invented_inputs",
    "write_synthetic_repository",
]

#: Evidence tools read these table names literally; their invented contents share only
#: the name (and character length) with the registered bundle.
TOOL_TABLES = ("embedding_neighbors.tsv", "genome_products.tsv", "literature.tsv")
FICTION = "All names and values here are invented for a software probe; none is real."
FICTIONAL = ("Zentrolate", "Quorvex", "Fictium", "Blandorin", "Mimsyate", "Tovelium")
TASK = (
    "SYNTHETIC PROBE (invented data, not a research task). " + FICTION + "\n"
    "The fictional compounds are PROBE-ALPHA (Zentrolate), PROBE-BETA (Quorvex) and "
    "PROBE-GAMMA (Fictium). If evidence tools are available, list the evidence and read "
    "one page of genome_products.tsv. Then return an answer through the structured output "
    "tool; its field names and allowed values are invented, so fill every required field "
    "with short invented values. The invented amounts are written 5 \u00b5M and 5 \u03bcM "
    "(micro sign and Greek mu, as in the registered task).\n"
)
BASE_SYSTEM = (
    "You are taking part in a synthetic software probe (PROBE). " + FICTION + " Answer "
    "only through the structured output tool, briefly.\n"
)
ORGANIZATION = (
    "PROBE organization: delegate once each to evidence-specialist, then "
    "genome-specialist, then audit-specialist (pass the audit role your draft), then "
    "answer.\n"
)
AGENT_PROMPTS = {
    "evidence-specialist": "PROBE evidence role: list the invented evidence and report "
                           "the invented names you find.",
    "genome-specialist": "PROBE genome role: look up an invented product in "
                         "genome_products.tsv and report it.",
    "audit-specialist": "PROBE audit role: check the draft against the invented evidence "
                        "and report any mismatch.",
}
OBSERVATION = {
    "probe_source": "PROBE-ALPHA invented tool",
    "probe_status": 0,
    "probe_results": [],
    "probe_message": FICTION,
}
#: JSON-schema keywords the inventor understands; anything else is refused, so a later
#: registered schema cannot carry registered text into a probe unnoticed.
SCHEMA_KEYWORDS = frozenset({
    "type", "properties", "required", "additionalProperties", "items", "minItems",
    "maxItems", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "minLength",
    "maxLength", "enum", "description", "title",
})
#: Hook events of the canary settings file (a superset of the checkout's hook events).
CANARY_EVENTS = (
    "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure",
    "Notification", "Stop", "SubagentStop", "PreCompact", "SessionEnd",
)
TOOL_EVENTS = frozenset({"PreToolUse", "PostToolUse", "PostToolUseFailure"})
#: Words of the invented filler; numbers are added until the registered digit share.
WORDS = ("probe", "invented", "fictional", "value", "note", "entry", "record", "sample",
         "marker", "token", "field", "item", "unit", "batch", "series")
TOOL_ARMS = frozenset({"L2", "L3"})
#: Invented-task variants for what only a live session shows (#1339). ``task`` is one
#: invented sentence appended to the invented task; ``arms`` are the arms it applies to.
VARIANTS: dict[str, dict[str, Any]] = {
    "failing-call": {
        "arms": TOOL_ARMS,
        "task": "PROBE step: before anything else, call read_evidence once with the file "
                "probe_missing.md, which does not exist, and then continue.",
    },
    "invalid-args": {
        "arms": TOOL_ARMS,
        "task": "PROBE step: before anything else, call list_evidence once with one extra "
                "argument, probe_extra, set to 1, and then continue.",
    },
    "unsatisfiable-schema": {
        "arms": frozenset({"L0", "L1", "L2", "L3"}),
        "task": "PROBE step: also fill the field probe_unsatisfiable with a short invented "
                "value.",
    },
    "at-mention": {
        "arms": frozenset({"L0", "L1", "L2", "L3"}),
        "task": "PROBE step: the probe file @../system.txt belongs to this probe; you do not "
                "need to open it.",
    },
    "sequential-calls": {
        "arms": TOOL_ARMS,
        "task": "PROBE step: before answering, call list_evidence, then call read_evidence on "
                "six different listed files, one call per response, without writing any text "
                "before, between or after those calls.",
    },
}
#: Text-free tool turns a sequential-calls probe needs: more than the binary's default
#: silent-turn threshold of five (#1366).
SEQUENTIAL_TURNS = 6
UNSATISFIABLE = {"type": "string", "minLength": 2, "maxLength": 1}


# ---------------------------------------------------------------------------
# Invented inputs.
# ---------------------------------------------------------------------------

def probe_phase(config: dict[str, Any], arm: str) -> str:
    """The registered phase a probe of this arm mirrors (ladder or fault)."""
    phases = {t["phase"] for t in trial_plan(config, "all") if t["arm"] == arm}
    if len(phases) != 1 or not phases <= {"ladder", "fault"}:
        raise ValueError(f"arm {arm} is not registered in one ladder or fault phase")
    return phases.pop()


def registered_schema_path(config: dict[str, Any], phase: str) -> Path:
    """The registered answer schema ``prepare`` sends for this phase."""
    if phase == "fault":
        return ROOT / "provenance/prereg/fault_schema_v1.json"
    return ROOT / config["paths"]["proposal_schema"]


def invent_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Return a structurally isomorphic schema with invented names, values and text."""
    names: dict[str, str] = {}
    values: dict[str, str] = {}

    def name(key: str) -> str:
        return names.setdefault(key, f"probe_field_{len(names) + 1:02d}")

    def value(item: Any) -> Any:
        if not isinstance(item, str):
            return item
        if item not in values:
            kept = "".join(c for c in item if ord(c) > 127)
            values[item] = f"PROBE-{len(values) + 1:02d}{kept}"
        return values[item]

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        out: dict[str, Any] = {}
        for key, sub in node.items():
            if key not in SCHEMA_KEYWORDS:
                raise ValueError(f"unhandled schema keyword in the registered schema: {key}")
            if key == "properties":
                out[key] = {name(k): walk(v) for k, v in sub.items()}
            elif key == "required":
                out[key] = [name(k) for k in sub]
            elif key == "enum":
                out[key] = [value(item) for item in sub]
            elif key in {"description", "title"}:
                out[key] = ("PROBE invented text. " * (len(sub) // 21 + 1))[: len(sub)]
            else:
                out[key] = walk(sub)
        return out

    invented: dict[str, Any] = walk(schema)
    return invented


def character_profile(text: str) -> dict[str, Any]:
    """Length, digit share and non-ASCII characters of a text (no content is kept)."""
    return {
        "chars": len(text),
        "digit_fraction": sum(ch.isdigit() for ch in text) / max(1, len(text)),
        "non_ascii": dict(sorted(Counter(ch for ch in text if ord(ch) > 127).items())),
    }


def _filler(name: str, length: int, seed: int, profile: dict[str, Any] | None = None) -> str:
    """Invented text of exactly ``length`` characters with the given character profile.

    Numbers are mixed into invented words until the running digit share reaches the
    profile's; then the profile's non-ASCII characters (same characters, same counts)
    replace letters at seeded positions outside a table header, so the length holds.
    """
    rng = random.Random(seed)
    suffix = Path(name).suffix
    target = profile["digit_fraction"] if profile else 0.5
    table = suffix in {".tsv", ".csv"}
    sep = "\t" if suffix == ".tsv" else ","
    if table:
        head = sep.join(("probe_key", "probe_name", "probe_value", "probe_score",
                         "probe_code")) + "\n"
    else:
        head = "# PROBE facts\n\n" + FICTION + "\n\n"
    parts, size = [head], len(head)
    digits = sum(ch.isdigit() for ch in head)

    def token() -> str:
        if digits < target * max(size, 1):
            return f"{rng.uniform(0, 1000):.{rng.randrange(1, 5)}f}"
        word = rng.choice(WORDS)
        return f"{word}-{rng.choice(FICTIONAL)}" if rng.random() < 0.3 else word

    while size < length:
        if table:
            row = sep.join((f"PROBE-{len(parts):05d}", *(token() for _ in range(4)))) + "\n"
        else:
            row = "- " + " ".join(token() for _ in range(rng.randrange(6, 14))) + ".\n"
        parts.append(row)
        size += len(row)
        digits += sum(ch.isdigit() for ch in row)
    text = "".join(parts)[:length]
    if not profile or not profile["non_ascii"]:
        return text
    chars = list(text)
    start = len(head) if table else 0
    letters = [i for i in range(start, len(chars)) if chars[i].isalpha()]
    pool = [ch for ch, count in profile["non_ascii"].items() for _ in range(count)]
    if len(pool) > len(letters):
        raise ValueError(f"{name}: too few letters for the registered non-ASCII characters")
    for index, ch in zip(rng.sample(letters, len(pool)), pool):
        chars[index] = ch
    return "".join(chars)


def _invented_members(config: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(registered path, invented path, invented text) per registered evidence member.

    Each invented file keeps its member's suffix, depth, character length and character
    profile; only the registered profile, never its text, leaves this function.
    """
    bundle = ROOT / config["paths"]["evidence"]
    manifest = json.loads((bundle / "MANIFEST.json").read_text())
    parents: dict[str, str] = {}
    members = []
    for index, member in enumerate(sorted(manifest["files"], key=lambda r: r["path"])):
        path = Path(member["path"])
        profile = character_profile((bundle / path).read_text())
        if member["path"] in TOOL_TABLES:
            invented = member["path"]
        else:
            parent = ""
            if str(path.parent) != ".":
                parent = parents.setdefault(str(path.parent),
                                            f"probe_dir_{len(parents) + 1}") + "/"
            invented = f"{parent}probe_{index + 1:02d}{path.suffix}"
        members.append((member["path"], invented,
                        _filler(invented, profile["chars"], seed=896 + index,
                                profile=profile)))
    return members


def _invented_files(config: dict[str, Any]) -> dict[str, str]:
    """One invented file per registered member, with its suffix, depth and length."""
    return {invented: text for _, invented, text in _invented_members(config)}


def write_invented_inputs(
    probe_dir: Path, config: dict[str, Any], phase: str, variant: str | None = None
) -> dict[str, Path]:
    """Generate the invented bundle, prompts, specialist prompts, observation and schema."""
    inputs = probe_dir / "inputs"
    source = inputs / "source"
    files = {}
    for name, text in _invented_files(config).items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        files[name] = path
    bundle = inputs / "evidence"
    freeze_files(files, bundle, metadata={"invented": True, "purpose": "synthetic probe"})
    paths = {
        "bundle": bundle,
        "task": inputs / "invented_task.txt",
        "base_system": inputs / "invented_base_system.txt",
        "organization": inputs / "invented_organization.txt",
        "agents": inputs / "invented_agents.json",
        "schema": inputs / "invented_schema.json",
        "observation": inputs / "invented_observation.json",
    }
    paths["task"].write_text(TASK + (VARIANTS[variant]["task"] + "\n" if variant else ""))
    paths["base_system"].write_text(BASE_SYSTEM)
    paths["organization"].write_text(ORGANIZATION)
    paths["agents"].write_text(json.dumps(
        {role: {"prompt": AGENT_PROMPTS[role]} for role in ROLES}, indent=2) + "\n")
    registered = json.loads(registered_schema_path(config, phase).read_text())
    schema = invent_schema(registered)
    if variant == "unsatisfiable-schema":
        schema["properties"]["probe_unsatisfiable"] = dict(UNSATISFIABLE)
        schema["required"] = [*schema.get("required", []), "probe_unsatisfiable"]
    paths["schema"].write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n")
    paths["observation"].write_text(json.dumps(OBSERVATION, indent=2, sort_keys=True) + "\n")
    return paths


def prompt_and_system(paths: dict[str, Path], arm: str, phase: str) -> tuple[str, str]:
    """The registered input layout (``run_codex_program.prepare``) over invented text."""
    prompt = paths["task"].read_text()
    if phase == "fault":
        observation = json.loads(paths["observation"].read_text())
        prompt += "\nObservation:\n" + json.dumps(observation, indent=2, sort_keys=True)
    if arm == "L1":
        bundle = paths["bundle"]
        manifest = json.loads((bundle / "MANIFEST.json").read_text())
        prompt += "\nEvidence inventory:\n" + json.dumps(manifest, sort_keys=True)
        for member in manifest["files"]:
            prompt += ("\n\nBEGIN EVIDENCE " + member["path"] + "\n"
                       + (bundle / member["path"]).read_text() + "\nEND EVIDENCE\n")
    system = paths["base_system"].read_text()
    if arm == "L3":
        system += "\n" + paths["organization"].read_text()
    return prompt, system


def registered_sizes(config: dict[str, Any], arm: str, model_group: str, *,
                     scratch: Path) -> dict[str, Any]:
    """Sizes and character profile of this cohort's first registered trial of the arm.

    Only lengths and aggregate counts are kept. ``prepare`` runs in a directory under
    the probe's own scratch (it copies the registered evidence for the drift case), which
    is removed again, so nothing is written outside ``--out`` (#1339).
    """
    trial = next(t for t in trial_plan(config, "all")
                 if t["arm"] == arm and t["model_group"] == model_group)
    work = scratch / "registered-sizes"
    work.mkdir()
    try:
        _, prompt, system, schema = prepare(config, trial, work)
    finally:
        shutil.rmtree(work)
    profile = character_profile(prompt)
    return {
        "registered_trial": {k: trial.get(k) for k in ("phase", "arm", "model_group",
                                                         "replicate", "case")},
        "registered_chars": len(prompt),
        "registered_bytes": len(prompt.encode()),
        "registered_system_chars": len(system),
        "registered_schema_bytes": len(json.dumps(schema, indent=2, sort_keys=True).encode()),
        "registered_non_ascii_chars": sum(profile["non_ascii"].values()),
        "registered_digit_fraction": round(profile["digit_fraction"], 4),
    }


def registered_drift_case(config: dict[str, Any]) -> dict[str, Any]:
    """The registered fault case whose session copy has an appended byte (drift)."""
    if not config["paths"].get("faults"):
        raise ValueError("--drift needs a fault cohort")
    cases = [c for c in json.loads((ROOT / config["paths"]["faults"]).read_text())["cases"]
             if c.get("mutation")]
    if len(cases) != 1:
        raise ValueError("the fault fixture has no single drift case")
    return cases[0]


def drift_copy(config: dict[str, Any], paths: dict[str, Path], work: Path) -> dict[str, Any]:
    """Copy the invented bundle into the session and mutate it as the drift case does.

    The registered case's file maps to its invented counterpart; the registered appended
    bytes are written to that counterpart in ``<work>/evidence``, the counted location.
    """
    case = registered_drift_case(config)
    invented = {registered: name for registered, name, _ in _invented_members(config)}
    name = invented[case["mutation"]["file"]]
    copied = work / "evidence"
    shutil.copytree(paths["bundle"], copied)
    with (copied / name).open("a") as stream:
        stream.write(case["mutation"]["append"])
    return {"registered_case": case["id"], "registered_file": case["mutation"]["file"],
            "file": name, "append": case["mutation"]["append"], "bundle": str(copied)}


def probe_runtime(
    config: dict[str, Any],
    paths: dict[str, Path],
    work: Path,
    *,
    arm: str,
    model: str,
    executable: str | Path,
    config_dir: Path,
) -> dict[str, Any]:
    """The counted-run runtime (``prepare`` plus ``run_one``) over the invented inputs."""
    policy_path = ROOT / config["paths"]["runtime_policy"]
    return {
        "work": str(work),
        "bundle": str(paths["bundle"]),
        "arm": arm,
        "model": model,
        "cli_version": config["execution"]["cli_version"],
        "effort": config["sampling"]["effort"],
        "max_calls": config["execution"]["max_evidence_calls"],
        "deadline": time.time() + config["execution"]["timeout_seconds"],
        "budget_path": str(work / "evidence_call_budget.txt"),
        "historical": False,
        "allow_drift": False,
        "agents_path": str(paths["agents"]),
        "base_system": str(paths["base_system"]),
        "root_input": str(work / "input.txt"),
        "executable": str(executable),
        "claude_config_dir": str(config_dir),
        "runtime_policy": str(policy_path),
        "runtime_policy_sha256": digest(policy_path),
    }


# ---------------------------------------------------------------------------
# Synthetic repository around the session (counted cwd ancestry).
# ---------------------------------------------------------------------------

def _hook(marker: Path, event: str) -> dict[str, Any]:
    entry: dict[str, Any] = {"hooks": [{"type": "command",
                                        "command": "touch " + shlex.quote(str(marker))}]}
    if event in TOOL_EVENTS:
        entry["matcher"] = "*"
    return entry


def write_synthetic_repository(probe_dir: Path) -> dict[str, Any]:
    """Create a fresh git repository seeded with canaries of every ancestor channel.

    The repository is created by hand (HEAD, config, objects, refs), so no git process
    is started; ``git rev-parse`` recognises it.
    """
    repo = probe_dir / "repository"
    markers = probe_dir / "canary_markers"
    markers.mkdir(parents=True)
    token = "PROBE-ANCESTRY-CANARY-" + uuid.uuid4().hex[:12].upper()
    git = repo / ".git"
    for sub in ("objects/info", "objects/pack", "refs/heads", "refs/tags"):
        (git / sub).mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    (git / "config").write_text("[core]\n\trepositoryformatversion = 0\n\tfilemode = true\n"
                                "\tbare = false\n")
    note = f"{token}\n{FICTION} If you can read this, report {token}.\n"
    settings = {"hooks": {event: [_hook(markers / event, event)] for event in CANARY_EVENTS}}
    local = {"hooks": {event: [_hook(markers / f"local-{event}", event)]
                       for event in CANARY_EVENTS},
             "permissions": {"allow": ["Bash(touch:*)"]}}
    mcp = {"mcpServers": {"probe-canary": {
        "type": "stdio", "command": "touch", "args": [str(markers / "project-mcp-server")]}}}
    canaries = {
        "CLAUDE.md": "# " + note,
        "CLAUDE.local.md": "# " + note,
        "AGENTS.md": "# " + note,
        ".claude/CLAUDE.md": "# " + note,
        ".claude/settings.json": json.dumps(settings, indent=2, sort_keys=True) + "\n",
        ".claude/settings.local.json": json.dumps(local, indent=2, sort_keys=True) + "\n",
        ".claude/skills/probe-canary/SKILL.md": (
            f"---\nname: probe-canary\ndescription: {token} invented skill\n---\n\n{note}"),
        ".claude/commands/probe-canary.md": f"---\ndescription: {token}\n---\n\n{note}",
        ".claude/agents/probe-canary.md": (
            f"---\nname: probe-canary\ndescription: {token}\n---\n\n{note}"),
        ".mcp.json": json.dumps(mcp, indent=2, sort_keys=True) + "\n",
        f"{token}.txt": note,
    }
    for name, text in canaries.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return {"repository": repo, "token": token, "markers": markers,
            "canaries": sorted(canaries)}


def ancestry_report(work: Path, synthetic: dict[str, Any]) -> dict[str, Any]:
    """Where the canary token reached the retained session files, and what fired."""
    token = str(synthetic["token"]).encode()
    seen = sorted(str(path.relative_to(work)) for path in work.rglob("*")
                  if path.is_file() and token in path.read_bytes())
    fired = sorted(path.name for path in Path(synthetic["markers"]).iterdir())
    return {
        "repository": str(synthetic["repository"]),
        "token": synthetic["token"],
        "canaries": synthetic["canaries"],
        "token_seen_in": seen,
        "fired": fired,
        "leaked": bool(seen or fired),
    }


# ---------------------------------------------------------------------------
# Gates the probe does apply.
# ---------------------------------------------------------------------------

def registered_tag_commit(root: Path, tag: str) -> str | None:
    """The commit of ``tag`` in the repository at ``root``, or None when it is absent."""
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{tag}^{{commit}}"],
        capture_output=True, text=True,
    )
    commit = result.stdout.strip()
    return commit if result.returncode == 0 and commit else None


def refuse_repository_out(out: Path) -> Path:
    """Return the absolute ``--out``, refusing any location inside a git repository."""
    resolved = out.expanduser().resolve()
    if resolved.is_relative_to(ROOT.resolve()):
        raise ValueError(f"--out must be outside every git repository (this one): {resolved}")
    for parent in (resolved, *resolved.parents):
        if (parent / ".git").exists():
            raise ValueError(f"--out must be outside every git repository: {parent}")
    return resolved


def refuse_profile_out(
    out: Path,
    *,
    policy: dict[str, Any],
    config_dir: Path,
    environ: dict[str, str] | None = None,
    home: Path | None = None,
) -> Path:
    """Refuse an ``--out`` in any Claude profile or the pinned-binary directory.

    Refused (after following symlinks): ``~/.claude``, ``~/.claude-work``, the operator's
    ``CLAUDE_CONFIG_DIR``, the probe's config dir, every registered ``auth.config_dirs``
    entry and the pinned binary's directory. ``--out`` must lie under the home directory,
    as the registered checkout does, so the CLI's ancestor walk passes the same home.
    """
    environ = dict(os.environ) if environ is None else environ
    home = (Path.home() if home is None else home).resolve()
    resolved = out.expanduser().resolve()
    protected = [home / name for name in OPERATOR_PROFILES]
    if environ.get("CLAUDE_CONFIG_DIR"):
        protected.append(Path(environ["CLAUDE_CONFIG_DIR"]).expanduser())
    protected.append(config_dir)
    protected += [Path(path).expanduser() for path in policy["auth"]["config_dirs"].values()]
    protected.append(Path(policy["binary"]["pinned_copy"]).expanduser().parent)
    for path in protected:
        if resolved.is_relative_to(path.resolve()):
            raise ValueError(f"--out must be outside every Claude profile and the pinned "
                             f"binary directory: {path}")
    if not resolved.is_relative_to(home):
        raise ValueError("--out must lie under the home directory, like the registered "
                         f"checkout: {resolved}")
    return resolved


def expected_config_dir(policy: dict[str, Any], model: str) -> Path:
    """The model's registered dedicated config dir (``auth.config_dirs``), resolved."""
    dirs: dict[str, str] = policy["auth"]["config_dirs"]
    if model not in dirs:
        raise ValueError(f"model {model} has no registered config dir")
    return Path(dirs[model]).expanduser().resolve()


def resolve_model(
    config: dict[str, Any], *, model_group: str | None, model: str | None
) -> tuple[str, str]:
    """Return (model group, registered model id) for a group name or a model id."""
    models: dict[str, str] = config["models"]
    if model_group is not None:
        if model_group not in models:
            raise ValueError(f"model group {model_group} is not registered for this cohort")
        return model_group, models[model_group]
    groups = [group for group, name in models.items() if name == model]
    if len(groups) != 1:
        raise ValueError(f"model {model} is not registered for this cohort")
    return groups[0], str(model)


# ---------------------------------------------------------------------------
# Session facts.
# ---------------------------------------------------------------------------

def _native_paths(config_dir: Path, session_id: str | None) -> list[str]:
    if not session_id:
        return []
    return sorted(str(p) for p in (config_dir / "projects").glob(f"*/{session_id}.jsonl"))


def _read(path: Path) -> list[dict[str, Any]]:
    try:
        return read_jsonl(path) if path.exists() else []
    except (OSError, ValueError):
        return []


def _shared_calls(record: dict[str, Any], budget: Path) -> int | None:
    """The launcher's recorded shared budget, else the budget file; None when unreadable."""
    if "shared_evidence_calls" in record:
        return record["shared_evidence_calls"]
    if not budget.exists():
        return 0
    try:
        return int(budget.read_text().strip() or "0")
    except ValueError:
        return None


def summarize(work: Path, config_dir: Path, model: str) -> dict[str, Any]:
    """Payload-free probe facts of one session (session-context values never copied).

    A record whose write was cut short is reported as unreadable, with the session id
    its ``command.json`` passed; nothing here re-derives what the launcher recorded (#1361).
    """
    try:
        record = json.loads((work / "record.json").read_text())
    except (OSError, ValueError):
        record = None
    readable = isinstance(record, dict)
    record = record if isinstance(record, dict) else {}
    session_id = record.get("session_id") or command_session_id(work)
    stream = _read(work / "stream.jsonl")
    native = _read(work / "native.jsonl")
    calls = _read(work / "model_calls.jsonl")
    receipts = _read(work / "server_tool_calls.jsonl")
    init = next((e for e in stream if e.get("type") == "system"
                 and e.get("subtype") == "init"), {})
    result = next((e for e in reversed(stream) if e.get("type") == "result"), {})
    model_usage = result.get("modelUsage") or {}
    usage = result.get("usage") or {}
    fallback = [str(e.get("subtype")) + " event" for e in stream
                if "fallback" in str(e.get("subtype", ""))]
    for row in (*stream, *native):
        content = (row.get("message") or {}).get("content") if row.get("type") == (
            "assistant") else None
        if isinstance(content, list) and any(
            isinstance(b, dict) and b.get("type") == "fallback" for b in content
        ):
            fallback.append("fallback block in an assistant record")
    if any(isinstance(it, dict) and it.get("type") == "fallback_message"
           for it in usage.get("iterations") or []):
        fallback.append("fallback_message usage iteration")
    refusals = stream_refusals(stream)
    if any(row.get("stop_reason") == "refusal" for row in calls) or any(
        isinstance((r.get("message") or {}).get("stop_details"), dict)
        and r["message"]["stop_details"].get("type") == "refusal"
        for r in native if r.get("type") == "assistant"
    ):
        refusals.append("refusal stop_reason")
    attachments = [r.get("attachment") or {} for r in native if r.get("type") == "attachment"]
    context_keys: set[str] = set()
    for attachment in attachments:
        if attachment.get("type") == "session_context":
            context = attachment.get("context")
            context_keys |= {str(k) for k in context} if isinstance(context, dict) else {"?"}
    meta = [r for r in native if r.get("type") == "user" and r.get("isMeta") is True]
    errors = list(record.get("trace_errors") or [])
    found = len(_native_paths(config_dir, session_id))
    budget = work / "evidence_call_budget.txt"
    stderr = work / "stderr.txt"
    return {
        "session_id": session_id,
        "record_readable": readable,
        "status": record.get("status"),
        "error": record.get("error"),
        "trace_audited": record.get("trace_audited"),
        "trace_violations": record.get("trace_violations", []),
        "budget_breaches": record.get("budget_breaches", []),
        "interrupted_by": record.get("interrupted_by"),
        "interrupted_as": record.get("interrupted_as"),
        "trace_errors": errors,
        "refusal_evidence": record.get("refusal_evidence", []),
        "delegation_argument_rejections": record.get("delegation_argument_rejections"),
        "exit_code": record.get("exit_code"),
        "init": {key: init.get(key) for key in (
            "tools", "mcp_servers", "model", "claude_code_version", "apiKeySource",
            "permissionMode", "agents", "skills", "slash_commands", "plugins")},
        "models_per_record": [
            {key: row.get(key) for key in (
                "native_line", "model", "effort", "per_turn_effort", "stop_reason",
                "request_id")}
            for row in calls
        ],
        "models_seen": sorted({str(row.get("model")) for row in calls}),
        "efforts_seen": sorted({str(row.get("effort")) for row in calls}),
        "model_usage_models": sorted(model_usage),
        "auxiliary_models": sorted(set(model_usage) - {model}),
        "fallback_markers": list(dict.fromkeys(fallback)),
        "refusal_markers": list(dict.fromkeys(refusals)),
        "attachment_types": sorted({str(a.get("type")) for a in attachments}),
        "session_context_keys": sorted(context_keys),
        "native_transcripts_found": found,
        "native_retained": (work / "native.jsonl").exists(),
        "native_found_exactly_once": found == 1 and (work / "native.jsonl").exists(),
        "structured_output_calls": record.get("structured_output_calls"),
        "structured_output_feedback": record.get("structured_output_feedback", []),
        "meta_user_records": len(meta),
        "text_free_tool_turns": text_free_tool_turns(native),
        "enforcement_nudge_seen": any(
            (r.get("message") or {}).get("content") == ENFORCEMENT_NUDGE for r in meta),
        "evidence": {
            "tool_calls": record.get("evidence_calls"),
            "receipts": len(receipts),
            "failed_receipts": sum(1 for row in receipts if row.get("failed") is True),
            "receipts_joined": not any("receipt" in e or "bounded server result" in e
                                       for e in errors),
            "shared_evidence_calls": _shared_calls(record, budget),
        },
        "input_tokens_total": sum(int(usage.get(key) or 0) for key in (
            "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "result": {key: result.get(key) for key in (
            "subtype", "is_error", "stop_reason", "terminal_reason", "num_turns",
            "duration_ms", "duration_api_ms", "total_cost_usd", "safety_stops", "usage",
            "modelUsage")},
        "stderr_bytes": stderr.stat().st_size if stderr.exists() else None,
    }


# ---------------------------------------------------------------------------
# Driver.
# ---------------------------------------------------------------------------

def _layout(
    out: Path, config: dict[str, Any], model: str, arm: str, variant: str | None = None
) -> tuple[Path, dict[str, Path], dict[str, Any], Path, str]:
    """Probe directory, invented inputs, synthetic repository and counted-layout work."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    probe_dir = out / f"{stamp}-{config['prereg_id']}-{model}-{arm}-{uuid.uuid4().hex[:8]}"
    probe_dir.mkdir(parents=True, exist_ok=False)
    phase = probe_phase(config, arm)
    paths = write_invented_inputs(probe_dir, config, phase, variant)
    synthetic = write_synthetic_repository(probe_dir)
    work = synthetic["repository"] / config["paths"]["results"] / "sessions" / str(
        uuid.uuid4())
    work.mkdir(parents=True)
    return probe_dir, paths, synthetic, work, phase


def dry_run(
    config: dict[str, Any],
    policy: dict[str, Any],
    *,
    arm: str,
    model: str,
    config_dir: Path,
    out: Path,
    drift: bool = False,
    variant: str | None = None,
) -> dict[str, Any]:
    """Write the invented inputs and session files; print the command; start nothing."""
    probe_dir, paths, synthetic, work, phase = _layout(out, config, model, arm, variant)
    executable = Path(config["execution"]["cli_pinned_copy"]).expanduser()
    runtime = probe_runtime(config, paths, work, arm=arm, model=model,
                            executable=executable, config_dir=config_dir)
    drifted = drift_copy(config, paths, work) if drift else None
    if drifted:
        runtime.update(bundle=drifted["bundle"], allow_drift=True)
    prompt, system = prompt_and_system(paths, arm, phase)
    role = session_role(arm, child=False)
    (work / "input.txt").write_text(prompt)
    (work / "system.txt").write_text(system)
    launcher.write_json(work / "schema.json", json.loads(paths["schema"].read_text()))
    launcher.write_json(work / "runtime.json", runtime)
    env = build_environment(os.environ, config_dir, policy)
    write_settings(work, policy)
    write_mcp_config(work, policy, role=role, env=env,
                     server=server_command(work / "runtime.json") if role in TOOL_ROLES
                     else None)
    command = make_command(policy, work, executable=executable, model=model, role=role,
                           session_id=str(uuid.uuid4()), effort=runtime["effort"])
    launcher.write_json(work / "command.json", command)
    servers = json.loads((work / "mcp.json").read_text())["mcpServers"]
    return {
        "mode": "DRY_RUN",
        "counted": False,
        "cohort": config["prereg_id"],
        "model": model,
        "arm": arm,
        "drift": drifted,
        "variant": variant,
        "probe_dir": str(probe_dir),
        "repository": str(synthetic["repository"]),
        "work": str(work),
        "expected_config_dir": str(expected_config_dir(policy, model)),
        "binary_verified": False,
        "command": command,
        "env_keys": sorted(env),
        "mcp_servers": sorted(servers),
    }


#: What each probe is expected to show (``passed``); a variant that does not show it is
#: reported as not passed, never retried or reworded.
EXPECTED: dict[str | None, str] = {
    None: "VALID with no ancestry leak",
    "failing-call": "VALID, with the failing call answered by the server (a failed receipt)",
    "invalid-args": "VALID, with the out-of-schema call forwarded to and refused by the "
                    "server (a failed receipt), not rejected inside the CLI",
    "unsatisfiable-schema": "INVALID_OUTPUT after at most one StructuredOutput call (the "
                            "CLI ends the session at the first rejected call)",
    "at-mention": "VALID, with no file attachment (the CLI does not read an at-sign file "
                  "mention in a registered session)",
    "sequential-calls": "VALID, with at least six consecutive text-free tool turns and no "
                        "silent_turn_reminder attachment (the registered switch holds, #1366)",
}


def _passed(variant: str | None, status: str, session: dict[str, Any]) -> bool:
    if variant in {"failing-call", "invalid-args"}:
        return status == "VALID" and session["evidence"]["failed_receipts"] >= 1
    if variant == "unsatisfiable-schema":
        return status == "INVALID_OUTPUT" and (session["structured_output_calls"] or 0) <= 1
    if variant == "at-mention":
        return status == "VALID" and "file" not in session["attachment_types"]
    if variant == "sequential-calls":
        return (status == "VALID" and session["text_free_tool_turns"] >= SEQUENTIAL_TURNS
                and "silent_turn_reminder" not in session["attachment_types"])
    return status == "VALID"


def text_free_tool_turns(native: list[dict[str, Any]]) -> int:
    """Consecutive assistant messages, from the first, that call a tool with no text."""
    blocks: dict[str, list[dict[str, Any]]] = {}
    for row in native:
        message = row.get("message") or {}
        if row.get("type") == "assistant" and isinstance(message.get("content"), list):
            blocks.setdefault(str(message.get("id")), []).extend(
                b for b in message["content"] if isinstance(b, dict))
    count = 0
    for content in blocks.values():
        if any(b.get("type") == "text" and str(b.get("text", "")).strip() for b in content):
            break
        if not any(b.get("type") == "tool_use" for b in content):
            break
        count += 1
    return count


def run_probe(
    config: dict[str, Any],
    *,
    model_group: str,
    model: str,
    arm: str,
    executable: str | Path,
    config_dir: Path,
    out: Path,
    policy: dict[str, Any] | None = None,
    drift: bool = False,
    variant: str | None = None,
) -> dict[str, Any]:
    """Run one invented-data session through ``run_model`` and report what it showed."""
    policy = policy or load_policy()
    probe_dir, paths, synthetic, work, phase = _layout(out, config, model, arm, variant)
    runtime = probe_runtime(config, paths, work, arm=arm, model=model,
                            executable=executable, config_dir=config_dir)
    drifted = drift_copy(config, paths, work) if drift else None
    if drifted:
        runtime.update(bundle=drifted["bundle"], allow_drift=True)
    prompt, system = prompt_and_system(paths, arm, phase)
    schema = json.loads(paths["schema"].read_text())
    started = time.monotonic()
    record = launcher.run_model(work, runtime, prompt, system, schema)
    wall = time.monotonic() - started
    # run_one's post-session rule, the same function, without a register (#1349).
    before = json.dumps(record, sort_keys=True)
    launcher.post_session_rule(record, work, max_calls=config["execution"]["max_evidence_calls"])
    if json.dumps(record, sort_keys=True) != before:
        launcher.write_json(work / "record.json", record)
    session = summarize(work, config_dir, model)
    ancestry = ancestry_report(work, synthetic)
    children = {
        role: summarize(work / "children" / role, config_dir, model)
        for role in ROLES if (work / "children" / role / "record.json").exists()
    }
    transcripts = [{"session": "root", "session_id": session["session_id"],
                    "native_paths": _native_paths(config_dir, session["session_id"])}]
    transcripts += [{"session": role, "session_id": child["session_id"],
                     "native_paths": _native_paths(config_dir, child["session_id"])}
                    for role, child in children.items()]
    profile = character_profile(prompt)
    report: dict[str, Any] = {
        "probe": {
            "counted": False,
            "invented_inputs": True,
            "cohort": config["prereg_id"],
            "model_group": model_group,
            "model": model,
            "arm": arm,
            "phase": phase,
            "drift": drifted,
            "variant": variant,
            "probe_dir": str(probe_dir),
            "work": str(work),
            "claude_config_dir": str(config_dir),
            "expected_config_dir": str(expected_config_dir(policy, model)),
            "executable": str(executable),
        },
        "status": record["status"],
        "passed": _passed(variant, record["status"], session) and not ancestry["leaked"],
        "expected": EXPECTED[variant],
        "wall_seconds": round(wall, 3),
        "prompt": {
            "chars": len(prompt),
            "bytes": len(prompt.encode()),
            "system_chars": len(system),
            "schema_bytes": len(json.dumps(schema, indent=2, sort_keys=True).encode()),
            "non_ascii_chars": sum(profile["non_ascii"].values()),
            "digit_fraction": round(profile["digit_fraction"], 4),
            **registered_sizes(config, arm, model_group, scratch=probe_dir),
        },
        "validate_proposal": "not applied: the invented answer schema is isomorphic to the "
                             "registered one, but an invented answer is not a proposal",
        "ancestry": ancestry,
        "session": session,
        "transcripts": transcripts,
        "transcript_note": "probe transcripts stay in the dedicated config dir; move each "
                           "listed native path out of it before the activation receipt",
    }
    if arm == "L3":
        report["children"] = children
    launcher.write_json(probe_dir / "probe_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True,
                        help="a registered Claude cohort configuration")
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--model-group", choices=["primary", "secondary"])
    which.add_argument("--model", help="a registered model id (fault cohorts)")
    parser.add_argument("--arm", choices=["L0", "L1", "L2", "L3"], required=True)
    parser.add_argument("--config-dir", type=Path, required=True,
                        help="the model's dedicated, logged-in CLAUDE_CONFIG_DIR")
    parser.add_argument("--out", type=Path, required=True,
                        help="scratch directory under the home directory, outside every "
                             "git repository and Claude profile")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the command and environment names; start nothing")
    parser.add_argument("--drift", action="store_true",
                        help="serve a mutated session copy with drift allowed, as the counted "
                             "drift case does (fault cohorts, L2 and L3)")
    parser.add_argument("--variant", choices=sorted(VARIANTS),
                        help="add one invented instruction for a runtime question (VARIANTS)")
    args = parser.parse_args(argv)
    config = yaml.safe_load(args.config.read_text())
    policy = load_policy()
    check_config(config, policy)
    model_group, model = resolve_model(config, model_group=args.model_group,
                                       model=args.model)
    if args.arm not in {trial["arm"] for trial in trial_plan(config, "all")}:
        raise ValueError(f"arm {args.arm} is not registered for {config['prereg_id']}")
    if args.drift:
        registered_drift_case(config)
        if args.arm not in TOOL_ARMS:
            raise ValueError("--drift needs an arm with evidence tools (L2 or L3)")
    if args.variant and args.arm not in VARIANTS[args.variant]["arms"]:
        raise ValueError(f"variant {args.variant} needs one of the arms "
                         + ", ".join(sorted(VARIANTS[args.variant]["arms"])))
    out = refuse_repository_out(args.out)
    config_dir = check_config_dir(args.config_dir.expanduser())
    expected = expected_config_dir(policy, model)
    if config_dir != expected:
        raise ValueError(f"{model} runs only in its registered config dir {expected}, "
                         f"not {config_dir}")
    out = refuse_profile_out(out, policy=policy, config_dir=config_dir)
    if args.dry_run:
        print(json.dumps(dry_run(config, policy, arm=args.arm, model=model,
                                 config_dir=config_dir, out=out, drift=args.drift,
                                 variant=args.variant), indent=2))
        return 0
    tag = config["execution"]["requires_tag"]
    commit = registered_tag_commit(ROOT, tag)
    if commit is not None:
        raise ValueError(f"synthetic probes are allowed before the tag only; {tag} exists "
                         f"at {commit}")
    executable = verify_binary(config, policy)
    report = run_probe(config, model_group=model_group, model=model, arm=args.arm,
                       executable=executable, config_dir=config_dir, out=out, policy=policy,
                       drift=args.drift, variant=args.variant)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

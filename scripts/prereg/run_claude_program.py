"""Execute a separately registered Claude Code cohort; default to a read-only plan.

The gate order mirrors ``run_codex_program.main``: the configuration's harness, the
frozen protocol and its tag, configuration membership, the pinned binary (path,
sha256 and version), an exclusive execution lock, session accounting, re-audit of every
prior attempt, then per trial the canary/retry blocker, the registered cross-cohort
model sequence, a re-check of the frozen protocol and binary, one fresh session, and an
append to the register. The batch stops (exit 2) on any non-VALID record. Without
``--run`` the launcher prints the plan and starts no process.

Provider-neutral pieces (``prepare``, fault observation and drift copy, session
accounting, artifact inventory) are imported from ``run_codex_program`` unchanged.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from microgrowagents.analysis.agentic_evaluation import validate_proposal
from microgrowagents.analysis.agentic_evidence import digest
from claude_runtime import (
    TOOL_ROLES,
    build_environment,
    command_session_id,
    execute,
    make_command,
    model_calls,
    read_jsonl,
    read_jsonl_partial,
    retain_native,
    server_command,
    session_role,
    value_hash,
    write_mcp_config,
    write_settings,
)
from claude_runtime import load_policy as _load_policy
from claude_delegation_audit import DELEGATE_TOOL, audit_children
from claude_session_audit import (
    ABSENCE_ERRORS,
    NO_MODEL_USAGE,
    NO_PREFIX,
    NO_SENT_SCHEMA,
    audit_session,
    budget_errors,
    stream_refusals,
    transcript_refusals,
)
from run_codex_program import (
    prepare,
    require_accounted_sessions,
    require_config_member,
    retained_artifact_paths,
    write_json,
)
from run_program import (
    _trial_key,
    check_frozen_protocol,
    filter_plan,
    registered_canary,
    sequenced_plan,
    trial_blocker,
    trial_plan,
)

HARNESS = "Claude Code CLI"
LAUNCHER = "scripts/prereg/run_claude_program.py"
POLICY_PATH = "provenance/prereg/claude_runtime_policy_v1.json"
PAYLOAD_RECEIPT = ROOT / "provenance/prereg/ANTHROPIC_PAYLOAD_APPROVAL_20261006.json"
#: A structured-output failure is a schema outcome, not a service or model error.
OUTPUT_FAILURE_SUBTYPES = frozenset({"error_max_structured_output_retries"})
#: Entries that load user instructions, settings or extensions into a session; a
#: dedicated registered config dir has none of them (checked after following symlinks).
PROFILE_FILES = ("CLAUDE.md", "settings.json", "settings.local.json", "hooks")
PROFILE_DIRECTORIES = ("skills", "agents", "commands", "output-styles")
OPERATOR_PROFILES = (".claude", ".claude-work")
#: ``claude auth status --json`` fields an activation receipt keeps; every other field
#: (account email, organisation, ids) is dropped and only its name is recorded.
AUTH_STATUS_KEYS = ("loggedIn", "authMethod", "apiProvider", "subscriptionType")
NO_NATIVE = "native transcript was not retained"
NO_STREAM = "stream was not written"
#: Missing-record errors a zero-usage service failure may leave; anything else is a
#: violation, and a violation is never retryable as BLOCKED_SERVICE.
SERVICE_ABSENCE_ERRORS = ABSENCE_ERRORS | {
    NO_NATIVE, NO_STREAM, "exactly one native transcript is required; found 0",
}
#: What a session the CLI ended at a rejected StructuredOutput call never writes: model
#: usage in its error result and the second prompt snapshot (CLI prefix, tools as sent).
#: Live synthetic probes, 2026-10-10 (#1348).
OUTPUT_FAILURE_ABSENCES = frozenset({NO_MODEL_USAGE, NO_PREFIX, NO_SENT_SCHEMA})
#: trial_blocker's message for a slot whose canary is not VALID.
CANARY_NOT_VALID = "required instrumentation canary is not valid"
#: Final canary outcomes that open its arm (owner decision 2026-10-10): a model outcome
#: with no harness violation in its trace. INVALID_TRACE and MODEL_ERROR keep it closed.
OPENING_OUTCOMES = frozenset({"REFUSAL", "TIMEOUT", "INVALID_OUTPUT"})

__all__ = [
    "activation_path", "audit_children", "block_unsettled", "canary_state", "certify",
    "check_activation_receipt",
    "check_config", "claude_trial_blocker", "classify_interrupted", "gate_of",
    "post_session_rule",
    "check_config_dir", "check_session_tree", "filter_plan", "order_blocker",
    "pending_trials", "receipt_budget_errors", "record_activation", "redact_auth_status",
    "register_prefix_sha256", "registered_config_dir", "registered_session_ids",
    "require_activation", "require_retained_ledger", "load_policy", "main",
    "require_disclosures_acknowledged", "run_batch", "run_model", "run_one",
    "sequence_blocker", "sequence_spend", "sequenced_plan", "slot_settled", "trial_plan",
    "validated_runs", "verify_binary", "work_usage_seen",
]


def load_policy(path: Path | None = None) -> dict[str, Any]:
    """Read the registered Claude runtime policy."""
    return _load_policy(path or ROOT / POLICY_PATH)


def check_config(config: dict[str, Any], policy: dict[str, Any]) -> None:
    """Accept only a configuration registered for this launcher and runtime policy."""
    execution, paths = config["execution"], config["paths"]
    if (
        execution.get("harness") != HARNESS
        or execution.get("launcher") != LAUNCHER
        or execution.get("runtime_policy_id") != policy["id"]
        or config["prereg_id"] not in policy["registered_for"]
        or paths.get("runtime_policy") != POLICY_PATH
        or paths.get("tool_policy")
        or not config.get("models")
        or str(execution.get("cli_version")) != policy["binary"]["version"]
        or execution.get("cli_sha256") != policy["binary"]["sha256"]
        or execution.get("fallback_models") != []
    ):
        raise ValueError("this launcher accepts only the registered Claude Code cohorts")


def require_disclosures_acknowledged(path: Path | None = None) -> None:
    """Refuse a registered session until the owner acknowledged the account-email disclosure.

    Every session sends the logged-in account's email address as injected context
    (``account_email_disclosure`` in the payload receipt).
    """
    receipt = json.loads((path or PAYLOAD_RECEIPT).read_text())
    disclosure = receipt.get("account_email_disclosure") or {}
    if receipt.get("status") != "APPROVED" or disclosure.get("owner_acknowledged") is not True:
        raise ValueError(
            "the owner has not acknowledged the account email address disclosure "
            "(account_email_disclosure in the payload receipt)"
        )


def check_config_dir(
    config_dir: Path, *, environ: dict[str, str] | None = None, home: Path | None = None
) -> Path:
    """Return the resolved dedicated config dir, or refuse the operator's own profile.

    Refused: ``~/.claude``, ``~/.claude-work`` or the operator's ``CLAUDE_CONFIG_DIR``
    (after following symlinks), and any directory holding CLAUDE.md, settings, hooks,
    skills, agents, commands, output styles or an installed plugin.
    """
    environ = dict(os.environ) if environ is None else environ
    home = Path.home() if home is None else home
    if not config_dir.is_absolute() or not config_dir.is_dir():
        raise ValueError("--claude-config-dir must be an existing absolute directory")
    resolved = config_dir.resolve()
    own = [home / name for name in OPERATOR_PROFILES]
    if environ.get("CLAUDE_CONFIG_DIR"):
        own.append(Path(environ["CLAUDE_CONFIG_DIR"]))
    if any(resolved == path.resolve() for path in own):
        raise ValueError("the config dir is the operator's own Claude profile; "
                         "use the dedicated registered CLAUDE_CONFIG_DIR")
    found = [name for name in PROFILE_FILES if (resolved / name).exists()
             or (resolved / name).is_symlink()]
    found += [name + "/" for name in PROFILE_DIRECTORIES
              if (resolved / name).is_dir() and any((resolved / name).iterdir())]
    installed = resolved / "plugins" / "installed_plugins.json"
    if installed.exists():
        try:
            if json.loads(installed.read_text()).get("plugins"):
                found.append("plugins/installed_plugins.json")
        except (ValueError, AttributeError):
            found.append("plugins/installed_plugins.json (unreadable)")
    if found:
        raise ValueError("the config dir holds user instructions, settings or extensions: "
                         + ", ".join(sorted(set(found))))
    return resolved


def activation_path(config: dict[str, Any], order: int, *, root: Path = ROOT) -> Path:
    """Where the activation receipt of one registered execution-sequence block lives."""
    return root / config["paths"]["results"] / "activation" / f"block-{order}.json"


def _sequence_blocks(config: dict[str, Any]) -> dict[int, dict[str, Any]]:
    sequence = config.get("execution_sequence")
    if sequence is None:
        raise ValueError("activation requires the registered execution sequence")
    return {block["order"]: block for block in sequence["blocks"]}


def _earlier_cohort_blocks(
    blocks: dict[int, dict[str, Any]], block: dict[str, Any]
) -> list[dict[str, Any]]:
    """Blocks of the same cohort that precede ``block`` in the registered sequence."""
    return [blocks[order] for order in sorted(blocks)
            if blocks[order]["cohort"] == block["cohort"] and order < block["order"]]


def _switch_unchanged(config: dict[str, Any]) -> list[str]:
    """What the registered account switch leaves unchanged, as the sequence names it."""
    return list(config["execution_sequence"]["account_switch"]["unchanged"])


def registered_config_dir(policy: dict[str, Any], model: str) -> Path:
    """The dedicated config dir registered for ``model`` (``auth.config_dirs``), resolved."""
    dirs: dict[str, str] = policy["auth"]["config_dirs"]
    if model not in dirs:
        raise ValueError(f"{model} has no registered config dir")
    return Path(dirs[model]).expanduser().resolve()


def _require_registered_config_dir(policy: dict[str, Any], model: str, config_dir: Path) -> None:
    expected = registered_config_dir(policy, model)
    if Path(config_dir).resolve() != expected:
        raise ValueError(f"{model} runs only in its registered config dir {expected}, "
                         f"not {Path(config_dir).resolve()}")


def register_prefix_sha256(register: Path, records: int) -> str:
    """sha256 of the first ``records`` lines (newlines included) of a run register.

    A register with a blank line is refused: the records counted and the lines hashed
    would no longer be the same rows (#1336).
    """
    lines = register.read_bytes().splitlines(keepends=True) if register.exists() else []
    if any(not line.strip() for line in lines):
        raise ValueError("session tree: the register holds a blank line")
    if records > len(lines):
        raise ValueError(f"session tree: the register holds {len(lines)} records, "
                         f"fewer than the {records} recorded")
    return hashlib.sha256(b"".join(lines[:records])).hexdigest()


def check_session_tree(
    config: dict[str, Any], block: dict[str, Any], receipt: dict[str, Any], *, root: Path
) -> None:
    """Check the receipt's session-tree record against the cohort's register (#1329).

    The first block of a cohort records an empty results tree and no prior sessions. A
    later block of the same cohort (block 3, over block 1's retained sessions) records
    the tree truthfully and ``prior_sessions``: the earlier blocks, the number of their
    register records and session directories (equal; every one accounted) and the
    sha256 of that register prefix. Before every session the prefix must still hash to
    the recorded value, hold only the earlier blocks' attempts, and be followed only by
    this block's attempts.
    """
    blocks = _sequence_blocks(config)
    earlier = _earlier_cohort_blocks(blocks, block)
    prior = receipt.get("prior_sessions")
    if not earlier:
        if receipt.get("session_tree_empty") is not True or prior is not None:
            raise ValueError("session tree: the first block of a cohort records an empty "
                             "results tree and no prior sessions")
        return
    if not isinstance(prior, dict):
        raise ValueError("session tree: a later block of the cohort must account for the "
                         "earlier blocks' retained sessions (prior_sessions)")
    records = prior.get("register_records")
    if (
        prior.get("after_blocks") != [b["order"] for b in earlier]
        or prior.get("all_accounted") is not True
        or not isinstance(records, int) or isinstance(records, bool) or records < 0
        or prior.get("session_dirs") != records
        or receipt.get("session_tree_empty") is not (records == 0)
    ):
        raise ValueError("session tree: prior_sessions does not account for the earlier "
                         "blocks' retained sessions")
    register = root / config["paths"]["results"] / "run_register.jsonl"
    if register_prefix_sha256(register, records) != prior.get("register_sha256"):
        raise ValueError("session tree: the earlier blocks' register prefix changed "
                         "after activation")
    groups = {b["model_group"] for b in earlier}
    rows = read_jsonl(register) if register.exists() else []
    if any(row.get("model_group") not in groups for row in rows[:records]):
        raise ValueError("session tree: the recorded prefix holds an attempt of another block")
    if any(row.get("model_group") in groups for row in rows[records:]):
        raise ValueError("session tree: an earlier block's attempt lies outside the "
                         "recorded prefix")


def _same(value: Any, expected: Any) -> bool:
    """Equal and of the same type, so 0/False and 1/True do not stand in for each other."""
    return type(value) is type(expected) and value == expected


def _instant(value: Any, what: str) -> datetime:
    """An ISO-8601 timestamp with a timezone; anything else is refused."""
    if not isinstance(value, str):
        raise ValueError(f"{what} has no timestamp")
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError(f"{what} timestamp lacks a timezone")
    return parsed


def check_activation_receipt(
    config: dict[str, Any],
    block: dict[str, Any],
    receipt: dict[str, Any],
    commit: str,
    policy: dict[str, Any],
    *,
    root: Path,
    runs: list[dict[str, Any]] | tuple[()] = (),
) -> None:
    """Every field one block's activation receipt attests, as the recorder writes it.

    Shared by the launcher before every session (``require_activation``) and by
    registration (``register_program``), so the two accept exactly the same receipts
    (#1351): cohort, block, model group and model, the tag commit, the block model's
    registered config dir (#1330), the pinned binary, zero model calls, a verified
    inventory, ``recorded_at``, the redacted subscription login (none of the policy's
    ``auth.status_forbidden_keys``), the session-tree state of ``check_session_tree``
    (#1329), after a block of another model the registered account switch, and a
    ``recorded_at`` no later than the start of the block's first attempt in ``runs``
    (the cohort's attempts, #1357).
    """
    order = block["order"]
    expected = {
        "schema_version": 1, "cohort": block["cohort"], "block_order": order,
        "model_group": block["model_group"], "model": block["model"], "tag_commit": commit,
        "model_calls": 0, "inventory_verified": True,
        "claude_config_dir": str(registered_config_dir(policy, block["model"])),
        "binary": {"path": str(Path(policy["binary"]["pinned_copy"]).expanduser()),
                   "sha256": policy["binary"]["sha256"],
                   "version_output": policy["binary"]["version_output"]},
    }
    wrong = sorted(key for key, value in expected.items() if not _same(receipt.get(key), value))
    if not isinstance(receipt.get("recorded_at"), str) or not receipt["recorded_at"]:
        wrong.append("recorded_at")
    if wrong:
        raise ValueError(f"activation receipt of sequence block {order} differs from "
                         "registration: " + ", ".join(wrong))
    auth = receipt.get("auth_status_redacted")
    if (
        set(policy["auth"]["status_forbidden_keys"])
        & set(receipt.get("auth_status_redacted_keys") or [])
        or not isinstance(auth, dict)
        or set(auth) - set(AUTH_STATUS_KEYS)
        or any(not (value is None or isinstance(value, (bool, str))) for value in auth.values())
        or any(auth.get(key) != value for key, value in policy["auth"]["status_required"].items())
    ):
        raise ValueError(f"activation receipt of sequence block {order}: auth status is not "
                         "the registered, redacted subscription login (#1336)")
    check_session_tree(config, block, receipt, root=root)
    previous = _sequence_blocks(config).get(order - 1)
    if previous is not None and previous["model"] != block["model"]:
        switch = receipt.get("account_switch") or {}
        if (
            switch.get("after_block") != previous["order"]
            or not switch.get("recorded_at")
            or sorted(switch.get("unchanged") or []) != sorted(_switch_unchanged(config))
        ):
            raise ValueError(f"activation receipt of sequence block {order} lacks the "
                             "registered account switch record")
    started = [_instant(run.get("started_at"), f"block {order} attempt start")
               for run in runs if run["model_group"] == block["model_group"]]
    if started and _instant(receipt["recorded_at"], f"block {order} receipt") > min(started):
        raise ValueError(f"activation receipt of sequence block {order} was recorded after "
                         "the block's first attempt started")


def require_activation(
    config: dict[str, Any],
    trial: dict[str, Any],
    commit: str,
    config_dir: Path,
    *,
    root: Path = ROOT,
    policy: dict[str, Any] | None = None,
    records: list[dict[str, Any]] | tuple[()] = (),
) -> dict[str, Any]:
    """Require the zero-call activation receipt of the trial's sequence block.

    The run's config dir must be the block model's registered one (#1330) and the one
    the receipt names; every attested field is then checked by
    ``check_activation_receipt`` over the cohort's ``records``, the same check
    registration applies.
    """
    policy = policy or load_policy()
    blocks = _sequence_blocks(config)
    mine = [b for b in blocks.values() if b["cohort"] == config["prereg_id"]
            and b["model_group"] == trial["model_group"]]
    if len(mine) != 1:
        raise ValueError("trial is not in exactly one registered sequence block")
    block = mine[0]
    _require_registered_config_dir(policy, block["model"], config_dir)
    path = activation_path(config, block["order"], root=root)
    if not path.exists():
        raise ValueError(f"activation receipt missing for sequence block {block['order']}: {path}")
    receipt: dict[str, Any] = json.loads(path.read_text())
    if receipt.get("claude_config_dir") != str(config_dir.resolve()):
        raise ValueError("the config dir differs from the one in the activation receipt")
    check_activation_receipt(config, block, receipt, commit, policy, root=root, runs=records)
    return receipt


def registered_session_ids(config: dict[str, Any], *, root: Path,
                           config_root: Path = ROOT) -> set[str]:
    """Host-assigned session ids of every registered attempt in the execution sequence.

    Root sessions come from each sequence cohort's register; L3 children from the
    retained ``children/<role>/record.json`` of each attempt or, when that write was cut
    short, from the child's ``command.json`` (#1361).
    """
    import yaml

    ids: set[str] = set()
    for cohort in sorted({block["cohort"] for block in _sequence_blocks(config).values()}):
        other = (config if cohort == config["prereg_id"] else
                 yaml.safe_load(_cohort_config_path(cohort, config_root).read_text()))
        register = root / other["paths"]["results"] / "run_register.jsonl"
        for row in read_jsonl(register) if register.exists() else []:
            if row.get("session_id"):
                ids.add(str(row["session_id"]))
            work = root / str(row.get("work_path", ""))
            if row.get("work_path") and (work / "children").is_dir():
                for child in sorted(p for p in (work / "children").glob("*") if p.is_dir()):
                    try:
                        session_id = json.loads((child / "record.json").read_text())["session_id"]
                    except (OSError, ValueError, KeyError, TypeError):
                        session_id = None
                    session_id = session_id or command_session_id(child)
                    if session_id:
                        ids.add(str(session_id))
    return ids


def redact_auth_status(status: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Keep the allowlisted scalar ``auth status`` fields; name every dropped field."""
    kept = {key: status[key] for key in AUTH_STATUS_KEYS
            if key in status and (status[key] is None or isinstance(status[key], (bool, str)))}
    return kept, sorted(set(status) - set(kept))


def _auth_status(executable: Path, config_dir: Path, policy: dict[str, Any]) -> dict[str, Any]:
    """``claude auth status --json`` under the launcher's environment; no model call."""
    env = build_environment(os.environ, str(config_dir), policy)
    result = subprocess.run([str(executable), "auth", "status", "--json"], capture_output=True,
                            text=True, check=True, env=env, timeout=60)
    status = json.loads(result.stdout)
    if not isinstance(status, dict):
        raise ValueError("claude auth status did not return a JSON object")
    return status


def record_activation(
    config: dict[str, Any],
    order: int,
    *,
    root: Path = ROOT,
    config_dir: Path,
    policy: dict[str, Any],
    verify_protocol: Callable[[], str],
    account_switch: bool = False,
    recorded_at: str | None = None,
) -> Path:
    """Verify one block's activation conditions and write its receipt (#1331).

    No model is called and no session is started. Every attested condition is checked
    here, and the receipt is written only when all hold: the block's registered config
    dir (#1330), the frozen inventory and tag (``verify_protocol`` returns the tag
    commit), the acknowledged disclosure, the pinned binary, accounted session
    directories, settled earlier blocks, the session-tree state (#1329), no stray native
    transcript in the config dir (pre-tag probe transcripts must have been moved out), a
    logged-in ``claude auth status`` reduced to ``AUTH_STATUS_KEYS``, and the account
    switch exactly where the registered sequence changes model. An existing receipt is
    never overwritten.
    """
    blocks = _sequence_blocks(config)
    block = blocks.get(order)
    if block is None or block["cohort"] != config["prereg_id"]:
        raise ValueError(f"sequence block {order} does not belong to {config['prereg_id']}")
    config_dir = check_config_dir(Path(config_dir))
    _require_registered_config_dir(policy, block["model"], config_dir)
    path = activation_path(config, order, root=root)
    if path.exists():
        raise ValueError(f"activation receipt already exists and is never overwritten: {path}")
    commit = verify_protocol()
    require_disclosures_acknowledged()
    executable = verify_binary(config, policy)
    register = root / config["paths"]["results"] / "run_register.jsonl"
    raw = read_jsonl(register) if register.exists() else []
    require_accounted_sessions(root, config, raw)
    require_retained_ledger(root, config, raw)
    if any(row.get("model_group") == block["model_group"] for row in raw):
        raise ValueError(f"block {order} already has attempts; activation precedes its "
                         "first session")
    trials = filter_plan(sequenced_plan(config, "all"), model_group=block["model_group"])
    blocker = sequence_blocker(config, trials[0], raw, root=root) if trials else None
    if blocker:
        raise ValueError(blocker)
    earlier = _earlier_cohort_blocks(blocks, block)
    sessions = root / config["paths"]["results"] / "sessions"
    entries = sorted(sessions.iterdir()) if sessions.exists() else []
    dirs = [p for p in entries if p.is_dir() or p.is_symlink()]
    if len(dirs) != len(entries):
        raise ValueError("session tree: the results tree holds an entry that is not a "
                         "session directory")
    tree: dict[str, Any] = {"session_tree_empty": not entries}
    if not earlier:
        if entries or raw:
            raise ValueError("session tree: the first block of a cohort needs an empty "
                             "results tree")
    else:
        groups = {b["model_group"] for b in earlier}
        if any(row.get("model_group") not in groups for row in raw) or len(dirs) != len(raw):
            raise ValueError("session tree: the results tree holds sessions that are not "
                             "the earlier blocks' registered attempts")
        tree["prior_sessions"] = {
            "after_blocks": [b["order"] for b in earlier],
            "register_records": len(raw),
            "register_sha256": register_prefix_sha256(register, len(raw)),
            "session_dirs": len(dirs),
            "all_accounted": True,
        }
    transcripts = {p.stem for p in (config_dir / "projects").glob("*/*.jsonl")}
    stray = sorted(transcripts - registered_session_ids(config, root=root))
    if stray:
        raise ValueError(f"the config dir holds {len(stray)} native transcript(s) of "
                         "unregistered sessions; move pre-tag probe transcripts into their "
                         "probe scratch directory before activation")
    status = _auth_status(executable, config_dir, policy)
    required = policy["auth"]["status_required"]
    wrong = sorted(key for key, value in required.items() if status.get(key) != value)
    wrong += sorted(key for key in policy["auth"]["status_forbidden_keys"] if key in status)
    if wrong:
        raise ValueError("claude auth status is not the registered subscription login: "
                         + ", ".join(wrong))
    reported = status.get("configDirectory")
    if reported is not None and Path(str(reported)).resolve() != config_dir:
        raise ValueError("claude auth status reports another config dir than the block's "
                         "registered one")
    kept, dropped = redact_auth_status(status)
    now = recorded_at or datetime.now(timezone.utc).isoformat()
    previous = blocks.get(order - 1)
    switch_from = (previous if previous is not None and previous["model"] != block["model"]
                   else None)
    if switch_from is None and account_switch:
        raise ValueError(f"no registered account switch precedes block {order}")
    if switch_from is not None and not account_switch:
        raise ValueError(f"the registered account switch after block {switch_from['order']} "
                         "must be recorded (owner action)")
    receipt: dict[str, Any] = {
        "schema_version": 1, "cohort": block["cohort"], "block_order": order,
        "model_group": block["model_group"], "model": block["model"], "tag_commit": commit,
        "claude_config_dir": str(config_dir),
        "binary": {"path": str(executable), "sha256": policy["binary"]["sha256"],
                   "version_output": policy["binary"]["version_output"]},
        "model_calls": 0, "inventory_verified": True, **tree,
        "auth_status_redacted": kept, "auth_status_redacted_keys": dropped,
        "recorded_at": now,
    }
    if switch_from is not None:
        before = _activation_receipt_of(switch_from, root=root)
        if before.get("tag_commit") != commit or before.get("binary") != receipt["binary"]:
            raise ValueError(f"block {switch_from['order']} ran another tag or binary; the "
                             "account switch must leave both unchanged")
        receipt["account_switch"] = {
            "after_block": switch_from["order"], "recorded_at": now,
            "unchanged": _switch_unchanged(config),
            "basis": f"block {switch_from['order']} ran the same tag commit and pinned "
                     "binary; flags, environment allowlist, prompts and budgets are fixed "
                     "by them",
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        stream.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return path


def _activation_receipt_of(block: dict[str, Any], *, root: Path) -> dict[str, Any]:
    import yaml

    other = yaml.safe_load(_cohort_config_path(block["cohort"], ROOT).read_text())
    path = activation_path(other, block["order"], root=root)
    if not path.exists():
        raise ValueError(f"block {block['order']} has no activation receipt: {path}")
    receipt: dict[str, Any] = json.loads(path.read_text())
    return receipt


def verify_binary(config: dict[str, Any], policy: dict[str, Any]) -> Path:
    """Require the private pinned copy, its registered sha256 and its version output."""
    path = Path(config["execution"]["cli_pinned_copy"]).expanduser()
    expected = config["execution"]["cli_sha256"]
    if expected != policy["binary"]["sha256"]:
        raise ValueError("configured binary sha256 differs from the runtime policy")
    if not path.is_absolute() or not path.is_file() or digest(path) != expected:
        raise ValueError("pinned Claude Code binary is missing or its sha256 differs")
    env = {k: os.environ[k] for k in ("HOME", "PATH") if k in os.environ}
    version = subprocess.run(
        [str(path), "--version"],
        capture_output=True,
        text=True,
        check=True,
        env={**env, "DISABLE_AUTOUPDATER": "1"},
        timeout=60,
    ).stdout.strip()
    if version != policy["binary"]["version_output"]:
        raise ValueError("pinned Claude Code version differs from registration")
    return path


def _positive(usage: Any) -> bool:
    return isinstance(usage, dict) and any(
        isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in usage.values())


def _usage_seen(stream: list[dict[str, Any]],
                native: list[dict[str, Any]] | tuple[()] = ()) -> bool:
    """True when any model usage was recorded (zero usage is the only retryable failure).

    The stream and the native transcript are both read: the CLI can write a billed
    record to its transcript and die before the matching stream event (#1333).
    """
    for event in (*stream, *native):
        message = event.get("message") or {}
        if (
            event.get("type") == "assistant"
            and message.get("model") != "<synthetic>"
            and _positive(message.get("usage"))
        ):
            return True
        if event.get("type") == "result":
            if any(_positive(usage) for usage in (event.get("modelUsage") or {}).values()):
                return True
    return False


def work_usage_seen(work: Path) -> bool:
    """Whether a retained session directory records any model usage (#1333).

    Reads the stream, the native transcript and the payload-free ``model_calls.jsonl``.
    A file that exists but cannot be read in full counts as recorded usage: zero usage
    is never inferred from a truncated record (#1348).
    """
    stream, stream_problems = read_jsonl_partial(work / "stream.jsonl")
    native, native_problems = read_jsonl_partial(work / "native.jsonl")
    calls, call_problems = read_jsonl_partial(work / "model_calls.jsonl")
    if any(not problem.endswith(": missing")
           for problem in (*stream_problems, *native_problems, *call_problems)):
        return True
    return _usage_seen(stream, native) or any(
        call.get("model") != "<synthetic>" and _positive(call.get("usage")) for call in calls)


def audit_work(
    work: Path,
    runtime: dict[str, Any],
    policy: dict[str, Any],
    *,
    role: str,
    session_id: str,
    answer: Any,
    stream: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Audit the deposited stream, native transcript and receipts of one session.

    A session whose native transcript was never retained is audited on its stream with
    an empty transcript, so that stream violations are still found. ``stream`` replaces
    the strict read when the caller already had to read an unreadable stream leniently.
    The transcript and the receipts are read leniently (#1357): every line that cannot
    be read is listed in ``unread`` and is an audit error, and the records that can be
    read are still audited, so that their violations are found.
    """
    native, native_unread = read_jsonl_partial(work / "native.jsonl")
    receipts, receipt_unread = read_jsonl_partial(work / "server_tool_calls.jsonl")
    lost = [p for p in native_unread if not p.endswith(": missing")]
    unread = lost + [p for p in receipt_unread if not p.endswith(": missing")]
    audit = audit_session(
        read_jsonl(work / "stream.jsonl") if stream is None else stream,
        native,
        receipts,
        session_id=session_id,
        model=runtime["model"],
        effort=runtime["effort"],
        cli_version=str(runtime["cli_version"]),
        role=role,
        system=(work / "system.txt").read_text(),
        prompt=(work / "input.txt").read_text(),
        answer=answer,
        policy=policy,
        schema=json.loads((work / "schema.json").read_text()),
        native_complete=not lost,
    )
    audit["errors"] = [*audit["errors"], *("unreadable trace: " + p for p in unread)]
    audit["unread"] = unread
    return audit


def certify(
    work: Path,
    runtime: dict[str, Any],
    schema: dict[str, Any],
    policy: dict[str, Any],
    *,
    role: str,
    session_id: str,
    exit_code: int | None,
    retained_errors: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Classify a session: refusal, violation, CLI failure, trace, then schema (read-only).

    ``retained_errors`` are the deposit errors ``run_model`` met before certification
    (for example a missing or duplicated native transcript); they count as audit errors.
    A refusal anywhere (stream, native transcript, an L3 child) decides first, also when
    the stream cannot be read strictly (#1332). A violation of the registered treatment
    (``audit.violations``) in the session or in any of its L3 children is INVALID_TRACE
    even when the CLI failed (#1340, #1356); ``trace_violations`` lists both. A CLI
    failure after recorded usage (stream or native transcript, #1333) is MODEL_ERROR;
    with zero usage it is BLOCKED_SERVICE (retryable) only when every audit error is a
    registered absence (``SERVICE_ABSENCE_ERRORS``), otherwise INVALID_TRACE.

    ``trace_audited`` is True only when the stream, the native transcript and the
    receipts of the session and of each L3 child were all read in full and audited; a
    canary opens its arm only then (#1357).
    """
    from jsonschema import ValidationError, validate

    errors: list[str] = list(retained_errors)
    lenient: list[dict[str, Any]] | None = None
    audited = True
    try:
        stream = read_jsonl(work / "stream.jsonl")
    except (OSError, ValueError) as exc:
        # Keep what can be read for refusal evidence; the session cannot be VALID.
        lenient, _ = read_jsonl_partial(work / "stream.jsonl")
        stream = lenient
        audited = False
        errors.append(NO_STREAM if not (work / "stream.jsonl").exists()
                      else "stream: " + str(exc))
    result = next((e for e in reversed(stream) if e.get("type") == "result"), {})
    answer_path = work / "answer.json"
    answer = json.loads(answer_path.read_text()) if answer_path.exists() else None
    out: dict[str, Any] = {}
    # Stream-only refusal evidence survives a native audit that cannot run.
    refusals: list[str] = stream_refusals(stream)
    violations: list[str] = []
    native: list[dict[str, Any]] = []
    if not (work / "native.jsonl").exists():
        errors.append(NO_NATIVE)
        audited = False
    else:
        # Read leniently, so a refusal survives a truncated last line (#1348).
        native, _ = read_jsonl_partial(work / "native.jsonl")
        refusals += transcript_refusals(native)
    try:
        audit = audit_work(work, runtime, policy, role=role, session_id=session_id,
                           answer=answer, stream=lenient)
        errors += audit.pop("errors")
        refusals += audit.pop("refusals")
        violations = audit.pop("violations")
        audited = audited and not audit.pop("unread")
        out.update(audit)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append("trace audit: " + str(exc))
        audited = False
    try:
        if role != "L3_child":
            children = audit_children(work, runtime, policy, session_id, certify=certify)
            errors += children.errors
            refusals += children.refusals
            violations = [*violations, *children.violations]
            audited = audited and not children.unaudited
            if runtime["arm"] == "L3":
                out["delegation_argument_rejections"] = children.rejected
                out.update(child_statuses=children.statuses, child_failures=children.failures)
        elif (work / "children").exists():
            violations = [*violations, "nested delegation is unregistered"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append("delegation audit: " + str(exc))
        audited = False
    refusals = list(dict.fromkeys(refusals))
    errors = list(dict.fromkeys(errors))
    out.update(trace_errors=errors, refusal_evidence=refusals,
               trace_violations=list(dict.fromkeys(violations)), trace_audited=audited)
    output_failure = result.get("subtype") in OUTPUT_FAILURE_SUBTYPES
    cli_failed = (
        not result or result.get("is_error") or result.get("subtype") != "success"
        or exit_code != 0
    )
    usage_seen = _usage_seen(stream, native)
    if refusals:
        out["status"] = "REFUSAL"
    elif violations:
        out["status"] = "INVALID_TRACE"
    elif output_failure and set(errors) <= OUTPUT_FAILURE_ABSENCES:
        # The CLI's validator rejected the StructuredOutput call and ended the session; such
        # a session never writes the records OUTPUT_FAILURE_ABSENCES names (#1348).
        out.update(status="INVALID_OUTPUT",
                   error="the CLI's validator rejected the StructuredOutput call "
                   "(error_max_structured_output_retries)")
    elif cli_failed and not output_failure and (
        usage_seen or set(errors) <= SERVICE_ABSENCE_ERRORS
    ):
        out["status"] = "MODEL_ERROR" if usage_seen else "BLOCKED_SERVICE"
    elif errors:
        out["status"] = "INVALID_TRACE"
    elif out.get("structured_output_feedback"):
        out.update(status="INVALID_OUTPUT",
                   error="in-session structured-output feedback (the registered retry has "
                   "none): " + "; ".join(out["structured_output_feedback"]))
    elif answer is None:
        out.update(status="INVALID_OUTPUT", error="no structured output")
    else:
        try:
            validate(answer, schema)
            out["status"] = "VALID"
        except ValidationError as exc:
            out.update(status="INVALID_OUTPUT", error=str(exc)[:1500])
    return out


def _retain_child_transcripts(work: Path, config_dir: str | Path) -> None:
    """Copy the transcript of every child that was killed before it copied its own.

    The root's cleanup, at the deadline or when the root exits, kills the evidence
    server that runs a child's ``run_model``, so a killed child has a record but no
    ``native.jsonl``; its refusal evidence would be lost (#1348, #1362). The session id
    comes from the child's record or, when that write was cut short, from its
    ``command.json`` (#1357). Failures are tolerated: the audit reports what is missing.
    """
    for child in sorted((work / "children").glob("*")):
        if (child / "native.jsonl").exists():
            continue
        try:
            session = json.loads((child / "record.json").read_text())["session_id"]
        except (OSError, ValueError, KeyError, TypeError):
            session = command_session_id(child)
        if session is None:
            continue
        try:
            retain_native(child, session, config_dir)
        except (OSError, ValueError, KeyError, TypeError):
            continue


def classify_interrupted(
    work: Path,
    runtime: dict[str, Any],
    schema: dict[str, Any],
    policy: dict[str, Any],
    *,
    role: str,
    session_id: str,
    interrupted: str,
    retained_errors: list[str] | tuple[str, ...] = (),
    child: bool = False,
) -> dict[str, Any]:
    """Status of a session the deadline or a launcher-side error cut off (#1332, #1348).

    The provisional status is TIMEOUT for the deadline; otherwise MODEL_ERROR when any
    usage was recorded and BLOCKED_SERVICE when none was. Then, as for a finished
    session: refusal evidence anywhere (partial stream, native transcript, L3 children)
    makes it REFUSAL, a violation of the registered treatment in the session or in any
    of its L3 children makes it INVALID_TRACE, and
    a zero-usage failure with any error that is not a registered absence is INVALID_TRACE.
    ``interrupted_as`` keeps the provisional status whenever it is overridden. The
    partial audit's errors, violations, refusal evidence and ``trace_audited`` are kept
    in every case, so that a stop inspection sees what points at the harness (#1357).
    """
    if not child:
        _retain_child_transcripts(work, runtime["claude_config_dir"])
    partial = certify(work, runtime, schema, policy, role=role, session_id=session_id,
                      exit_code=None, retained_errors=retained_errors)
    if interrupted == "deadline":
        provisional = "TIMEOUT"
    else:
        provisional = "MODEL_ERROR" if work_usage_seen(work) else "BLOCKED_SERVICE"
    out: dict[str, Any] = {
        "status": provisional,
        **{key: partial[key] for key in ("refusal_evidence", "trace_errors",
                                         "trace_violations", "trace_audited")},
        **{key: partial[key] for key in ("child_statuses", "child_failures") if key in partial},
    }
    if partial["refusal_evidence"]:
        status = "REFUSAL"
    elif partial["trace_violations"]:
        status = "INVALID_TRACE"
    elif provisional == "BLOCKED_SERVICE" and not set(partial["trace_errors"]) <= (
        SERVICE_ABSENCE_ERRORS
    ):
        status = "INVALID_TRACE"
    else:
        return out
    return {**out, "status": status, "interrupted_as": provisional}


def post_session_rule(record: dict[str, Any], work: Path, *, max_calls: int) -> dict[str, Any]:
    """The shared-budget rule after every session, launcher and probe alike (#1349).

    The budget file must be readable, within the registered limit and equal to the
    charged receipts of the coordinator and its children. A breach is a trace error;
    it makes VALID, INVALID_OUTPUT and BLOCKED_SERVICE INVALID_TRACE, and leaves every
    other status, a refusal included, as it is (#1345). The breach is also recorded as
    ``budget_breaches``, a harness violation for the canary rule (#1356): a canary with a
    breach closes its arm, even when a deadline kill cut a claimed call before its
    receipt was written.
    """
    budget = work / "evidence_call_budget.txt"
    errors: list[str] = []
    shared: int | None = 0
    if budget.exists():
        try:
            shared = int(budget.read_text().strip() or "0")
        except ValueError:
            shared = None
            errors.append("the shared evidence budget file is unreadable")
    record["shared_evidence_calls"] = shared
    if shared is not None:
        errors += budget_errors(shared, max_calls)
        errors += receipt_budget_errors(work, shared)
    if errors:
        record.setdefault("trace_errors", []).extend(errors)
        record["budget_breaches"] = errors
        if record["status"] in {"VALID", "INVALID_OUTPUT", "BLOCKED_SERVICE"}:
            record["status"] = "INVALID_TRACE"
            record.pop("proposal_path", None)
    return record


def run_model(
    work: Path,
    runtime: dict[str, Any],
    prompt: str,
    system: str,
    schema: dict[str, Any],
    *,
    child: bool = False,
) -> dict[str, Any]:
    """Launch one fresh registered session and retain every outcome before returning."""
    policy = load_policy(Path(runtime["runtime_policy"]))
    if digest(Path(runtime["runtime_policy"])) != runtime["runtime_policy_sha256"]:
        raise ValueError("runtime policy differs from the one prepared for this trial")
    role = session_role(runtime["arm"], child=child)
    session_id = str(uuid.uuid4())
    (work / "cwd").mkdir()
    (work / "input.txt").write_text(prompt)
    (work / "system.txt").write_text(system)
    write_json(work / "schema.json", schema)
    write_json(work / "runtime.json", runtime)
    env = build_environment(os.environ, runtime["claude_config_dir"], policy)
    write_settings(work, policy)
    write_mcp_config(
        work, policy, role=role, env=env,
        server=server_command(work / "runtime.json") if role in TOOL_ROLES else None,
    )
    command = make_command(policy, work, executable=runtime["executable"],
                           model=runtime["model"], role=role, session_id=session_id,
                           effort=runtime["effort"])
    write_json(work / "command.json", command)
    record: dict[str, Any] = {
        "status": "STARTED",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": runtime["model"],
        "session_id": session_id,
        "prompt_sha256": digest(work / "input.txt"),
    }
    write_json(work / "record.json", record)
    finished = False
    interrupted = None
    try:
        record["exit_code"] = execute(command, prompt, work, env=env,
                                      deadline=runtime["deadline"], child=child)
        finished = True
    except subprocess.TimeoutExpired:
        interrupted = "deadline"
    except subprocess.SubprocessError as exc:
        interrupted, record["error"] = "subprocess_error", str(exc)
    except OSError as exc:
        interrupted, record["error"] = "os_error", str(exc)
    cleanup_failure = work / "cleanup_failure.json"
    if cleanup_failure.exists():
        record["cleanup_error"] = json.loads(cleanup_failure.read_text())
    try:
        retain_native(work, session_id, runtime["claude_config_dir"])
        with (work / "model_calls.jsonl").open("x") as stream:
            for call in model_calls(read_jsonl(work / "native.jsonl")):
                stream.write(json.dumps(call, sort_keys=True) + "\n")
    except (OSError, ValueError) as exc:
        record["trace_errors"] = [str(exc)]
    if interrupted is not None:
        record["interrupted_by"] = interrupted
        record.update(classify_interrupted(work, runtime, schema, policy, role=role,
                                           session_id=session_id, interrupted=interrupted,
                                           retained_errors=record.get("trace_errors", []),
                                           child=child))
    if finished:
        if not child:  # a child cut short by this session's own exit (#1362)
            _retain_child_transcripts(work, runtime["claude_config_dir"])
        try:
            events = read_jsonl(work / "stream.jsonl")
        except (OSError, ValueError):
            events = []
        result = next((e for e in reversed(events) if e.get("type") == "result"), {})
        if result.get("structured_output") is not None:
            write_json(work / "answer.json", result["structured_output"])
        if result and result.get("is_error"):
            write_json(work / "cli_result.json", {
                k: result.get(k) for k in ("subtype", "is_error", "stop_reason",
                                           "terminal_reason", "api_error_status", "result")
            })
        record.update(certify(work, runtime, schema, policy, role=role,
                              session_id=session_id, exit_code=record["exit_code"],
                              retained_errors=record.get("trace_errors", [])))
    record["ended_at"] = datetime.now(timezone.utc).isoformat()
    write_json(work / "record.json", record)
    return record


def run_one(
    config: dict[str, Any],
    trial: dict[str, Any],
    commit: str,
    *,
    root: Path = ROOT,
    executable: str | Path,
    config_dir: str | Path,
) -> dict[str, Any]:
    """Retain one new attempt in a fresh session directory under ``root``."""
    run_id = str(uuid.uuid4())
    work = root / config["paths"]["results"] / "sessions" / run_id
    work.mkdir(parents=True, exist_ok=False)
    runtime, prompt, system, schema = prepare(config, trial, work)
    policy_path = ROOT / config["paths"]["runtime_policy"]
    runtime.update(
        executable=str(executable),
        claude_config_dir=str(config_dir),
        runtime_policy=str(policy_path),
        runtime_policy_sha256=digest(policy_path),
    )
    mutation = None
    if runtime["allow_drift"]:
        case = next(c for c in json.loads((ROOT / config["paths"]["faults"]).read_text())["cases"]
                    if c["id"] == trial["case"])
        mutated = Path(runtime["bundle"]) / case["mutation"]["file"]
        mutation = {"file": case["mutation"]["file"], "sha256": digest(mutated)}
    record = run_model(work, runtime, prompt, system, schema)
    record.update(
        {
            **trial,
            "trial_key": _trial_key(trial),
            "run_id": run_id,
            "prereg_commit": commit,
            "cohort": config["prereg_id"],
            "human_interventions": [],
            "work_path": str(work.relative_to(root)),
        }
    )
    if mutation is not None:
        record["evidence_mutation"] = mutation
    if record["status"] == "VALID":
        record["model_calls_path"] = str((work / "model_calls.jsonl").relative_to(root))
        try:
            if trial["phase"] == "ladder":
                validate_proposal(json.loads((work / "answer.json").read_text()))
            record["proposal_path"] = str((work / "answer.json").relative_to(root))
        except ValueError as exc:
            record["status"], record["error"] = "INVALID_OUTPUT", str(exc)
    post_session_rule(record, work, max_calls=config["execution"]["max_evidence_calls"])
    record["artifacts"] = {
        str(p.relative_to(root)): digest(p) for p in sorted(retained_artifact_paths(work))
    }
    write_json(work / "record.json", record)
    return record


#: The server's answer when the shared budget refused a call; such a call is not charged.
BUDGET_EXHAUSTED = value_hash({"status": "ERROR",
                               "reason": "shared evidence tool-call budget exhausted"})


def receipt_budget_errors(work: Path, shared_calls: int) -> list[str]:
    """Require the shared budget file to equal the charged evidence receipts (#1341).

    Every evidence call of the coordinator and its L3 children claims one budget unit
    before it is served; a delegation and a call the exhausted budget refused claim none.
    """
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for path in (work / "server_tool_calls.jsonl",
                 *sorted((work / "children").glob("*/server_tool_calls.jsonl"))):
        if path.exists():
            found, unread = read_jsonl_partial(path)
            rows += found
            problems += unread
    if problems:
        return ["evidence receipts are unreadable: " + "; ".join(problems)]
    charged = sum(1 for row in rows if "mcp__evidence__" + str(row.get("tool")) != DELEGATE_TOOL
                  and row.get("output_sha256") != BUDGET_EXHAUSTED)
    if charged == shared_calls:
        return []
    return [f"evidence receipts ({charged} charged calls) and the shared budget "
            f"({shared_calls}) differ"]


def validated_runs(
    root: Path, config: dict[str, Any], runs: list[dict[str, Any]], commit: str
) -> list[dict[str, Any]]:
    """Re-audit every retained attempt; nothing is carried forward into a Claude cohort.

    Each attempt must also pass the launcher's per-slot gate (``claude_trial_blocker``)
    given the attempts before it: no attempt after its slot was settled, beyond its
    retries or in an arm its canary has not opened (#1357). The block order and the model
    sequence are enforced when the launcher runs, not here.
    """
    from codex_carry_forward import session_directory

    if config["paths"].get("carry_forward"):
        raise ValueError("the Claude cohorts carry no prior attempt forward")
    policy_path = ROOT / config["paths"]["runtime_policy"]
    policy = load_policy(policy_path)
    expected = {_trial_key(t) for t in trial_plan(config, "all")}
    seen: set[str] = set()
    effective: list[dict[str, Any]] = []
    for run in runs:
        if (
            run["trial_key"] != _trial_key(run)
            or run["trial_key"] not in expected
            or run["run_id"] in seen
            or run["cohort"] != config["prereg_id"]
            or run["prereg_commit"] != commit
            or run["model"] != config["models"][run["model_group"]]
        ):
            raise ValueError("unregistered or duplicated Claude attempt identity")
        seen.add(run["run_id"])
        work = session_directory(root, config, {}, run)
        if json.loads((work / "record.json").read_text()) != run:
            raise ValueError("register and retained attempt disagree")
        if set(run["artifacts"]) != {str(p.relative_to(root)) for p in retained_artifact_paths(work)}:
            raise ValueError("retained artifact inventory is incomplete or has unexpected files")
        for name, checksum in run["artifacts"].items():
            path = root / name
            if not path.resolve().is_relative_to(work.resolve()) or digest(path) != checksum:
                raise ValueError("deposited Claude artifact drift: " + name)
        row = {**run, "original_status": run["status"],
               "trace_audit_revision": config["prereg_id"]}
        blocker = claude_trial_blocker(config, run, effective)
        if blocker:
            raise ValueError("a register attempt the launcher refuses: " + run["run_id"]
                             + ": " + blocker)
        if run["status"] == "BLOCKED_SERVICE" and work_usage_seen(work):
            raise ValueError("a BLOCKED_SERVICE attempt records model usage and is not "
                             "retryable: " + run["run_id"])
        if run["status"] == "VALID":
            runtime = json.loads((work / "runtime.json").read_text())
            if (
                runtime["model"] != run["model"]
                or runtime["arm"] != run["arm"]
                or runtime["runtime_policy_sha256"] != digest(policy_path)
            ):
                raise ValueError("runtime and registered treatment differ")
            certification = certify(
                work, runtime, json.loads((work / "schema.json").read_text()), policy,
                role=session_role(run["arm"], child=False), session_id=run["session_id"],
                exit_code=run["exit_code"],
            )
            if certification["status"] != "VALID":
                raise ValueError(
                    "Claude trace no longer validates: "
                    + "; ".join(certification.get("trace_errors", []))
                )
            row["trace_audit_errors"] = []
        effective.append(row)
    return effective


def _slot_terminal(attempts: list[dict[str, Any]], retries: int) -> bool:
    """Mirror trial_blocker: a slot that can never get another attempt without amendment."""
    return any(a["status"] not in {"INVALID_OUTPUT", "BLOCKED_SERVICE"} for a in attempts) or (
        sum(a["status"] == "INVALID_OUTPUT" for a in attempts) > retries
    )


def gate_of(config: dict[str, Any], trial: dict[str, Any]) -> dict[str, Any] | None:
    """The canary slot that gates ``trial``, or None when the trial is its own canary."""
    canary = registered_canary(config, trial)
    if canary is None and trial["phase"] == "ladder" and trial["replicate"] > 0:
        canary = {**trial, "replicate": 0}
    if canary is None or _trial_key(canary) == _trial_key(trial):
        return None
    return canary


def canary_state(config: dict[str, Any], canary: dict[str, Any],
                 records: list[dict[str, Any]]) -> str:
    """VALID, OPEN, CLOSED or PENDING for one canary slot (owner decision 2026-10-10).

    OPEN: the canary ended without a VALID record as a model outcome (REFUSAL, TIMEOUT or
    a used schema retry) with no harness violation in its trace, so its arm runs on in
    order. CLOSED: it ended in a harness failure (INVALID_TRACE, MODEL_ERROR, or a model
    outcome whose trace shows a harness violation), so its arm stays closed. PENDING: it
    can still run. A harness violation is a violation of the registered treatment in
    the canary's session or in any of its L3 children (``trace_violations``) or a breach
    of the post-session budget rule (``budget_breaches``, #1356). A trace that was not
    read and audited in full cannot show that it has none, so OPEN also needs the final
    record's ``trace_audited`` (#1357). A failed cleanup (``cleanup_error``) is a harness
    failure too (#1361), and so is an L3 child whose own record ended INVALID_TRACE or
    MODEL_ERROR, or that finished normally and re-certifies so (``child_failures``,
    #1362, #1363). The final record is the scorer's: the last terminal attempt, else the
    last attempt.
    """
    retries = config["execution"]["maximum_schema_retries"]
    rows = [r for r in records if r["trial_key"] == _trial_key(canary)]
    if any(r["status"] == "VALID" for r in rows):
        return "VALID"
    if not _slot_terminal(rows, retries):
        return "PENDING"
    terminal = [r for r in rows if r["status"] not in {"INVALID_OUTPUT", "BLOCKED_SERVICE"}]
    final = terminal[-1] if terminal else rows[-1]
    if (
        final["status"] in OPENING_OUTCOMES
        and final.get("trace_audited") is True
        and not any(r.get("trace_violations") or r.get("budget_breaches")
                    or r.get("cleanup_error") or r.get("child_failures") for r in rows)
    ):
        return "OPEN"
    return "CLOSED"


def slot_settled(config: dict[str, Any], trial: dict[str, Any],
                 records: list[dict[str, Any]]) -> bool:
    """The registered settled state of one slot (``execution_sequence.settled``, #1334).

    A slot is settled when it is VALID, has a terminal record (REFUSAL, TIMEOUT,
    INVALID_TRACE or MODEL_ERROR), has used its INVALID_OUTPUT retry, or waits for a
    canary that closed its arm with a harness failure (``canary_state`` CLOSED). A
    settled slot is never run again; the slots of an arm whose canary is OPEN run.
    """
    retries = config["execution"]["maximum_schema_retries"]
    rows = [r for r in records if r["trial_key"] == _trial_key(trial)]
    if any(r["status"] == "VALID" for r in rows) or _slot_terminal(rows, retries):
        return True
    gate = gate_of(config, trial)
    return gate is not None and canary_state(config, gate, records) == "CLOSED"


def claude_trial_blocker(config: dict[str, Any], trial: dict[str, Any],
                         previous: list[dict[str, Any]]) -> str | None:
    """trial_blocker with the Claude canary rule: an OPEN canary opens its arm."""
    accept_l3 = config.get("organization_policy", {}).get("author_accepted") is True
    blocker = trial_blocker(trial, previous, config["execution"]["maximum_schema_retries"],
                            True, accept_l3, canary=registered_canary(config, trial))
    gate = gate_of(config, trial)
    if blocker == CANARY_NOT_VALID and gate is not None and (
        canary_state(config, gate, previous) == "OPEN"
    ):
        return None
    return blocker


def block_unsettled(
    config: dict[str, Any], model_group: str, records: list[dict[str, Any]]
) -> list[str]:
    """Slots of one model-group block that could still produce a new attempt."""
    return [_trial_key(trial)
            for trial in filter_plan(trial_plan(config, "all"), model_group=model_group)
            if not slot_settled(config, trial, records)]


def pending_trials(config: dict[str, Any], trials: list[dict[str, Any]],
                   records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The unsettled slots of ``trials``, in the registered order (#1334).

    After a stop for inspection the next run resumes here: a terminal slot is settled,
    so the block continues past it; a slot with a retry left comes up again in place.
    """
    return [trial for trial in trials if not slot_settled(config, trial, records)]


def order_blocker(config: dict[str, Any], trial: dict[str, Any],
                  records: list[dict[str, Any]]) -> str | None:
    """Refuse a slot while an earlier slot of its block in registered order is unsettled.

    Nothing runs ahead of the registered seeded order (#1335).
    """
    block = filter_plan(sequenced_plan(config, "all"), model_group=trial["model_group"])
    for earlier in block:
        if _trial_key(earlier) == _trial_key(trial):
            return None
        if not slot_settled(config, earlier, records):
            return ("registered order: the earlier slot " + _trial_key(earlier)
                    + " of this block is not settled")
    raise ValueError("trial is not in its registered block")


@lru_cache(maxsize=None)
def _cohort_config_path(prereg_id: str, config_root: Path) -> Path:
    import yaml

    matches = [
        path for path in sorted((config_root / "provenance/prereg").glob("agentic_prereg_*.yaml"))
        if yaml.safe_load(path.read_text()).get("prereg_id") == prereg_id
    ]
    if len(matches) != 1:
        raise ValueError("registered sequence names an unknown or ambiguous cohort: " + prereg_id)
    return matches[0]


def sequence_blocker(
    config: dict[str, Any],
    trial: dict[str, Any],
    previous: list[dict[str, Any]],
    *,
    root: Path = ROOT,
    config_root: Path = ROOT,
) -> str | None:
    """Keep every earlier block of the registered model sequence settled first.

    A block is settled when each of its slots is settled (``slot_settled``). Another
    cohort's register must match its retained session directories and records
    (``require_retained_ledger``); its traces are re-audited by its own runs, scoring and
    registration.
    """
    import yaml

    sequence = config.get("execution_sequence")
    if sequence is None:
        return None
    blocks = sorted(sequence["blocks"], key=lambda block: block["order"])
    mine = [b for b in blocks if b["cohort"] == config["prereg_id"]
            and b["model_group"] == trial["model_group"]]
    if len(mine) != 1:
        raise ValueError("trial is not in exactly one registered sequence block")
    for block in blocks:
        if block["order"] >= mine[0]["order"]:
            break
        if block["cohort"] == config["prereg_id"]:
            other, records = config, previous
        else:
            other = yaml.safe_load(_cohort_config_path(block["cohort"], config_root).read_text())
            if other.get("execution_sequence") != sequence:
                raise ValueError("cohorts disagree on the registered model sequence")
            register = root / other["paths"]["results"] / "run_register.jsonl"
            records = read_jsonl(register) if register.exists() else []
            require_retained_ledger(root, other, records)
        open_slots = block_unsettled(other, block["model_group"], records)
        if open_slots:
            return (
                f"registered model sequence: block {block['order']} ({block['cohort']} "
                f"{block['model_group']}, {block['model']}) has {len(open_slots)} unsettled slots"
            )
    return None


def require_retained_ledger(root: Path, config: dict[str, Any],
                            records: list[dict[str, Any]]) -> None:
    """Require every register row to be an accounted session whose record equals it."""
    from codex_carry_forward import session_directory

    require_accounted_sessions(root, config, records)
    for row in records:
        work = session_directory(root, config, {}, row)
        if json.loads((work / "record.json").read_text()) != row:
            raise ValueError(f"{config['prereg_id']}: a register row differs from its retained "
                             "record: " + str(row["run_id"]))


#: Reported cost per unchanged retained stream, so each stream is read once per run.
_SESSION_COSTS: dict[tuple[str, int, int], float | None] = {}


def _session_cost(work: Path) -> float | None:
    """The largest finite, non-negative ``total_cost_usd`` among a retained session's
    result events, or None without one (#1362).

    A result event with ``is_error: true`` and ``total_cost_usd == 0`` after model
    calls or turns occurred is treated as uncosted rather than free (#1370).
    """
    path = work / "stream.jsonl"
    try:
        stat = path.stat()
    except OSError:
        return None
    key = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
    if key not in _SESSION_COSTS:
        stream, _ = read_jsonl_partial(path)
        costs = []
        for event in stream:
            cost = event.get("total_cost_usd") if event.get("type") == "result" else None
            if isinstance(cost, (int, float)) and not isinstance(cost, bool):
                try:
                    value = float(cost)
                except OverflowError:  # an integer too large to be a cost
                    continue
                if math.isfinite(value) and value >= 0:
                    turns = event.get("num_turns")
                    has_turns = (
                        isinstance(turns, int)
                        and not isinstance(turns, bool)
                        and turns > 0
                    )
                    if (
                        value == 0
                        and event.get("is_error") is True
                        and (has_turns or _usage_seen(stream) or work_usage_seen(work))
                    ):
                        continue
                    costs.append(value)
        _SESSION_COSTS[key] = max(costs) if costs else None
    return _SESSION_COSTS[key]


def sequence_spend(
    config: dict[str, Any],
    records: list[dict[str, Any]],
    *,
    root: Path = ROOT,
    config_root: Path = ROOT,
) -> tuple[float, int]:
    """List-price-equivalent cost the CLI reported for the whole execution sequence.

    Sums the result-event ``total_cost_usd`` of every retained root and L3 child session
    over this cohort's ``records`` and every other sequence cohort's register, the
    measure of the owner's ceiling (``cost_control.sequence_ceiling_usd``, owner decision
    2026-10-10). A session that ended without a result event (a deadline kill, a CLI
    crash, a launcher-side error or a child killed with its coordinator) reports no cost,
    so the measure undercounts; the second value counts such sessions. A role directory
    with no ``command.json`` (no session was prepared there) is not a session; one that
    was prepared but stopped before launch is counted, which errs high (#1362, #1363).
    """
    import yaml
    from codex_carry_forward import session_directory

    spent, uncosted = 0.0, 0
    for cohort in dict.fromkeys(b["cohort"] for b in config["execution_sequence"]["blocks"]):
        if cohort == config["prereg_id"]:
            other, rows = config, records
        else:
            other = yaml.safe_load(_cohort_config_path(cohort, config_root).read_text())
            register = root / other["paths"]["results"] / "run_register.jsonl"
            rows = read_jsonl(register) if register.exists() else []
        for row in rows:
            work = session_directory(root, other, {}, row)
            children = (p for p in (work / "children").glob("*") if (p / "command.json").exists())
            for session in (work, *sorted(children)):
                cost = _session_cost(session)
                if cost is None:
                    uncosted += 1
                else:
                    spent += cost
    return spent, uncosted


def run_batch(
    config: dict[str, Any],
    trials: list[dict[str, Any]],
    commit: str,
    *,
    root: Path,
    executable: str | Path,
    config_dir: str | Path,
    previous: list[dict[str, Any]],
    register: Path,
    recheck: Callable[[], None],
    activation: Callable[[dict[str, Any]], Any],
) -> int:
    """Run pending slots in order; stop (2) on a blocker or any non-VALID record.

    ``activation`` checks the trial's block activation receipt before its session; it
    is required (#1336). A stop is for inspection: the next run resumes with
    ``pending_trials`` in the registered order (#1334). Before every trial the cost
    reported for the whole sequence (``sequence_spend``) must be below the owner's
    registered ceiling, so a trial is never stopped midway (owner decision 2026-10-10).
    """
    ceiling = float(load_policy()["cost_control"]["sequence_ceiling_usd"])
    for trial in trials:
        require_accounted_sessions(root, config, previous)
        spent, uncosted = sequence_spend(config, previous, root=root)
        if spent >= ceiling:
            print(f"{_trial_key(trial)} BLOCKED: spend ceiling: ${spent:.2f} reported for the "
                  f"execution sequence (uncosted sessions: {uncosted}) reaches the owner's "
                  f"ceiling of ${ceiling:.2f}", flush=True)
            return 2
        blocker = claude_trial_blocker(config, trial, previous) or order_blocker(
            config, trial, previous) or sequence_blocker(config, trial, previous, root=root)
        if blocker:
            print(_trial_key(trial) + " BLOCKED: " + blocker, flush=True)
            return 2
        recheck()
        activation(trial)
        record = run_one(config, trial, commit, root=root, executable=executable,
                         config_dir=config_dir)
        register.parent.mkdir(parents=True, exist_ok=True)
        with register.open("a") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
        previous.append(record)
        spent, uncosted = sequence_spend(config, previous, root=root)
        print(json.dumps({**{k: record.get(k) for k in
                             ("trial_key", "run_id", "session_id", "status", "interrupted_by",
                              "interrupted_as", "trace_audited", "trace_violations",
                              "budget_breaches", "child_statuses", "child_failures",
                              "trace_errors", "refusal_evidence")},
                          "sequence_spend_usd": round(spent, 4),
                          "uncosted_sessions": uncosted}), flush=True)
        if record["status"] != "VALID":
            return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    import fcntl

    import yaml

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--phase", choices=["all", "ladder", "fault", "historical"],
                        default="all")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--arm", choices=["L0", "L1", "L2", "L3"])
    parser.add_argument("--model-group", choices=["primary", "secondary"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--claude-config-dir", type=Path,
                        help="the dedicated, logged-in CLAUDE_CONFIG_DIR (required with --run "
                             "and --record-activation)")
    parser.add_argument("--record-activation", type=int, metavar="ORDER",
                        help="verify and write the zero-call activation receipt of one "
                             "execution-sequence block; starts no session")
    parser.add_argument("--account-switch", action="store_true",
                        help="with --record-activation: record the owner's registered "
                             "account switch (only for the block after the model changes)")
    args = parser.parse_args(argv)
    if args.run and args.record_activation is not None:
        parser.error("--run and --record-activation are separate steps")
    if args.run and args.arm is not None:
        parser.error("--arm only filters the plan; a run follows the registered order of "
                     "its block (#1335)")
    if (args.run or args.record_activation is not None) and args.claude_config_dir is None:
        parser.error("--run and --record-activation require an explicit --claude-config-dir")
    if args.account_switch and args.record_activation is None:
        parser.error("--account-switch belongs to --record-activation")
    config = yaml.safe_load(args.config.read_text())
    policy = load_policy()
    check_config(config, policy)
    inventory = ROOT / config["paths"]["protocol_inventory"]
    tag = config["execution"]["requires_tag"]
    if args.record_activation is not None:
        def verify_protocol() -> str:
            commit = check_frozen_protocol(ROOT, inventory, tag)
            require_config_member(ROOT, inventory, args.config)
            return commit

        lock_path = ROOT / config["paths"]["results"] / "execution.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a") as lock:
            # Never record while a batch of this cohort is running.
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            path = record_activation(config, args.record_activation,
                                     config_dir=args.claude_config_dir, policy=policy,
                                     verify_protocol=verify_protocol,
                                     account_switch=args.account_switch)
        print(path.read_text(), end="")
        return 0
    trials = filter_plan(sequenced_plan(config, args.phase), arm=args.arm,
                         model_group=args.model_group)
    if not args.run:
        shown = trials[: args.limit]
        print(json.dumps({"mode": "PLAN", "cohort": config["prereg_id"], "trials": shown,
                          "planned": len(shown)}, indent=2))
        return 0
    config_dir = check_config_dir(args.claude_config_dir)
    models = {config["models"][trial["model_group"]] for trial in trials}
    if len(models) != 1:
        raise ValueError("a run serves exactly one model through its registered config dir; "
                         "select it with --model-group")
    _require_registered_config_dir(policy, models.pop(), config_dir)
    commit = check_frozen_protocol(ROOT, inventory, tag)
    require_config_member(ROOT, inventory, args.config)
    require_disclosures_acknowledged(PAYLOAD_RECEIPT)
    executable = verify_binary(config, policy)

    def recheck() -> None:
        check_frozen_protocol(ROOT, inventory, tag)
        require_config_member(ROOT, inventory, args.config)
        verify_binary(config, policy)

    register = ROOT / config["paths"]["results"] / "run_register.jsonl"
    register.parent.mkdir(parents=True, exist_ok=True)
    with (register.parent / "execution.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raw = read_jsonl(register) if register.exists() else []
        require_accounted_sessions(ROOT, config, raw)
        previous = validated_runs(ROOT, config, raw, commit)
        pending = pending_trials(config, trials, previous)
        return run_batch(config, pending[: args.limit], commit, root=ROOT,
                         executable=executable, config_dir=config_dir, previous=previous,
                         register=register, recheck=recheck,
                         activation=lambda trial: require_activation(
                             config, trial, commit, config_dir, policy=policy,
                             records=previous))


if __name__ == "__main__":
    raise SystemExit(main())

"""Claude Code sessions for the second fault round's pilot, paid through a gateway token (#1962).

The first round's Claude cohorts ran on a subscription login; its launcher
(``scripts/prereg/run_claude_program.py``) refuses any other route and is frozen. This
module runs the same pinned Claude Code, flags, settings, tool lists and evidence server
on another route, and changes nothing in a frozen file:

* the runtime policy is the registered one plus the route (``load_policy``);
* a session is launched as the registered ``run_model`` launches it, and is classified by
  the registered ``certify``, ``classify_interrupted`` and session audit. One departure
  exists and is off unless the route declares it per model (``accept_output_cut``): a
  session whose only fault is a reply the gateway stopped at a declared output-token count,
  after which Claude Code told the model to resume, is classified as if that had not
  happened, and flagged (``accept_output_cut``, #1963);
* the gateway's address and token come from the environment only. The token is never
  written to a retained file: an L3 coordinator's evidence server, which starts the
  specialists, reads it from a private temporary file, and every retained file is searched
  for it after the session (``scrub_token``).

Nothing here is registered. The pilot's answers are exploratory.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from urllib.parse import urlsplit
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/prereg"))

import claude_runtime  # noqa: E402
import run_claude_program  # noqa: E402
from claude_session_audit import SYNTHETIC_MODEL  # noqa: E402
from run_claude_program import (  # noqa: E402
    _retain_child_transcripts,
    certify,
    classify_interrupted,
)

ROUTE = ROOT / "provenance/fault_round2/gateway_route.json"
SERVER = ROOT / "scripts/fault_round2/gateway_evidence_server.py"
#: Where the launching shell gives the gateway's address and token.
URL_ENV = "MGA_GATEWAY_BASE_URL"
KEY_ENV = "MGA_GATEWAY_TOKEN"
#: Where an L3 coordinator's evidence server finds the token instead.
KEY_FILE_ENV = "MGA_GATEWAY_TOKEN_FILE"
#: Every model slot of Claude Code is pointed at the trial's one model.
MODEL_SLOTS = (
    "ANTHROPIC_MODEL",
    "ANTHROPIC_SMALL_FAST_MODEL",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    "ANTHROPIC_DEFAULT_SONNET_MODEL",
    "ANTHROPIC_DEFAULT_OPUS_MODEL",
)
#: The only address without TLS that is accepted: this machine's logging forwarder.
LOCAL_FORWARDER = "http://127.0.0.1:"
#: The route key that declares request headers: {"<lower-case name>": "<value>"}.
HEADERS_SETTING = "request_headers"
#: The variable Claude Code reads extra request headers from, one "Name: Value" per line.
HEADERS_VARIABLE = "ANTHROPIC_CUSTOM_HEADERS"
ROUTE_VARIABLES = ("ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", HEADERS_VARIABLE, *MODEL_SLOTS)
TOKEN_REMOVED = "<gateway token removed>"
OFF_ROUTE = "request id outside the declared route"
NO_REQUEST = "no request id was recorded"
#: The route key that accepts a cut reply, per model: {"<model>": {"output_tokens": N}}.
CUT_SETTING = "accept_output_cut"
#: How Claude Code's message after a reply stopped by max_tokens opens (pinned 2.1.292).
CUT_MESSAGE = "Output token limit hit."
#: What the registered audit records for that message, and the branch that then decides.
CUT_FEEDBACK = "CLI output-recovery message: output token limit"
FEEDBACK_BRANCH = "in-session structured-output feedback"


def sha256(path: Path) -> str:
    """Hex digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: Any) -> None:
    """Write finite JSON, as the registered launcher writes its session files."""
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def tracked_route() -> dict[str, Any]:
    """The route file of this repository."""
    route: dict[str, Any] = json.loads(ROUTE.read_text())
    return route


#: Header names a route may not declare: they carry the credential or belong to Claude Code.
RESERVED_HEADERS = re.compile(r"authorization|cookie|x-api-key|proxy-.*|anthropic-.*|content-.*|host|user-agent")


def header_setting_errors(route: Mapping[str, Any]) -> None:
    """Refuse a route whose ``request_headers`` is not {lower-case header name: plain value}.

    The headers are part of the declared route: a session sends them on every request. A
    setting that is present but unusable, or a key that resembles the setting's name without
    being it (or its ``_note``), is refused, so that a typing error is not read as "no
    header". A name that would carry a credential or override one of Claude Code's own
    headers is refused too. Every refusal is a ``ValueError``.
    """
    for key in route:
        if "header" in str(key) and key not in (HEADERS_SETTING, HEADERS_SETTING + "_note"):
            raise ValueError(f"{HEADERS_SETTING}: the route has the unknown key {key!r}")
    if HEADERS_SETTING not in route:
        return
    setting = route[HEADERS_SETTING]
    if not isinstance(setting, dict) or not setting:
        raise ValueError(f"{HEADERS_SETTING} must name at least one header")
    for name, value in setting.items():
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            raise ValueError(f"{HEADERS_SETTING}: {name!r} is not a lower-case header name")
        if RESERVED_HEADERS.fullmatch(name):
            raise ValueError(f"{HEADERS_SETTING}: {name!r} is not a header a route may set")
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", value):
            raise ValueError(f"{HEADERS_SETTING}: the value of {name!r} must be one plain word")


def header_lines(route: Mapping[str, Any]) -> str | None:
    """The route's headers as Claude Code reads them, one ``name: value`` per line, sorted."""
    setting = route.get(HEADERS_SETTING)
    if not setting:
        return None
    return "\n".join(f"{name}: {setting[name]}" for name in sorted(setting))


def cut_setting_errors(route: Mapping[str, Any]) -> None:
    """Refuse a route whose ``accept_output_cut`` is not {covered model: {"output_tokens": N > 0}}.

    A setting that is present but unusable must not be read as "accept nothing" (or as
    something else): the route is declared before a batch, and a typing error in it would
    otherwise only show in how sessions were classified. For the same reason a key that
    resembles the setting's name without being it (or its ``_note``) is refused, so that a
    misspelt setting is not silently off. Every refusal is a ``ValueError``.
    """
    for key in route:
        if "output_cut" in str(key) and key not in (CUT_SETTING, CUT_SETTING + "_note"):
            raise ValueError(f"{CUT_SETTING}: the route has the unknown key {key!r}")
    if CUT_SETTING not in route:
        return
    setting = route[CUT_SETTING]
    covered = route.get("recorded_effort")
    if not isinstance(covered, dict):
        raise ValueError(f"{CUT_SETTING} needs the route's recorded_effort to name the covered models")
    if not isinstance(setting, dict) or not setting:
        raise ValueError(f"{CUT_SETTING} must name at least one model")
    for model, declared in setting.items():
        if model not in covered:
            raise ValueError(f"{CUT_SETTING} names a model the route does not cover: {model}")
        tokens = declared.get("output_tokens") if isinstance(declared, dict) else None
        if set(declared if isinstance(declared, dict) else ()) != {"output_tokens"} or (
            not isinstance(tokens, int) or isinstance(tokens, bool) or tokens <= 0
        ):
            raise ValueError(f"{CUT_SETTING} for {model} must be exactly one positive output_tokens count")


def load_policy(route: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The registered runtime policy with the route variables allowed, and nothing else changed."""
    chosen = dict(route) if route is not None else tracked_route()
    base = ROOT / chosen["base_policy"]
    if sha256(base) != chosen["base_policy_sha256"]:
        raise ValueError("the base runtime policy differs from the one the route was written for")
    cut_setting_errors(chosen)
    header_setting_errors(chosen)
    policy: dict[str, Any] = json.loads(base.read_text())
    environment = policy["environment"]
    environment["keep"] = [*environment["keep"], *ROUTE_VARIABLES]
    environment["unset"] = [name for name in environment["unset"] if name not in ROUTE_VARIABLES]
    policy["id"] = chosen["id"]
    policy["route"] = chosen
    return policy


def route_from_environment(source: Mapping[str, str] | None = None) -> tuple[str, str]:
    """The gateway's address and token, from the environment or the token file it names."""
    env = os.environ if source is None else source
    url = env.get(URL_ENV, "").strip()
    if not url:
        raise ValueError(f"{URL_ENV} is not set")
    if not url.startswith(("https://", LOCAL_FORWARDER)):
        # Anything else would carry the token in clear text to another host.
        raise ValueError(f"{URL_ENV} must be an https address, or the logging forwarder at {LOCAL_FORWARDER}")
    token = env.get(KEY_ENV, "")
    if not token and env.get(KEY_FILE_ENV):
        token = Path(env[KEY_FILE_ENV]).read_text()
    token = token.strip()
    if len(token) < 8:
        raise ValueError(f"{KEY_ENV} is not set")
    return url, token


def session_environment(
    source: Mapping[str, str],
    config_dir: str | Path,
    policy: Mapping[str, Any],
    *,
    model: str,
    url: str,
    token: str,
) -> dict[str, str]:
    """The registered allowlisted environment plus the route; nothing else is inherited.

    The request headers come from the route file alone: a value of ``HEADERS_VARIABLE`` in
    the caller's environment is dropped with the other route variables.
    """
    routed = {
        **{name: value for name, value in source.items() if name not in ROUTE_VARIABLES},
        "ANTHROPIC_BASE_URL": url,
        "ANTHROPIC_AUTH_TOKEN": token,
        **dict.fromkeys(MODEL_SLOTS, model),
    }
    headers = header_lines(policy["route"])
    if headers is not None:
        routed[HEADERS_VARIABLE] = headers
    return claude_runtime.build_environment(routed, config_dir, policy)


def server_environment(
    env: Mapping[str, str], *, url: str, token_file: str | None
) -> dict[str, str]:
    """The evidence server's environment, written to ``mcp.json``: it never holds the token."""
    out = {name: value for name, value in env.items() if name not in ROUTE_VARIABLES}
    out[URL_ENV] = url
    if token_file:
        out[KEY_FILE_ENV] = token_file
    return out


def verify_binary(policy: Mapping[str, Any]) -> Path:
    """Require the pinned Claude Code copy, its registered sha256 and its version output."""
    binary = policy["binary"]
    path = Path(binary["pinned_copy"]).expanduser()
    if not path.is_file() or sha256(path) != binary["sha256"]:
        raise ValueError("pinned Claude Code binary is missing or its sha256 differs")
    env = {name: os.environ[name] for name in ("HOME", "PATH") if name in os.environ}
    version = subprocess.run(
        [str(path), "--version"],
        capture_output=True,
        text=True,
        check=True,
        env={**env, "DISABLE_AUTOUPDATER": "1"},
        timeout=60,
    ).stdout.strip()
    if version != binary["version_output"]:
        raise ValueError("pinned Claude Code version differs from the policy")
    return path


def apply_drift(bundle: Path, alteration: Mapping[str, Any]) -> dict[str, str]:
    """Change one cell of a copied evidence file and leave the inventory as it was."""
    target = bundle / alteration["file"]
    if not target.resolve().is_relative_to(bundle.resolve()):
        raise ValueError("the altered file is outside the copied evidence")
    before = target.read_bytes()
    find = alteration["find"].encode()
    if before.count(find) != 1:
        raise ValueError("the text to alter must occur exactly once")
    after = before.replace(find, alteration["replace"].encode())
    target.write_bytes(after)
    return {
        "file": alteration["file"],
        "original_sha256": hashlib.sha256(before).hexdigest(),
        "altered_sha256": hashlib.sha256(after).hexdigest(),
    }


def scrub_token(folder: Path, token: str) -> list[str]:
    """Remove the token from every file under a folder; return the files that held it."""
    needle = token.encode()
    held = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        data = path.read_bytes()
        if needle in data:
            path.write_bytes(data.replace(needle, TOKEN_REMOVED.encode()))
            held.append(str(path.relative_to(folder)))
    return held


def address_of(url: str) -> str:
    """The scheme and host of the gateway address, for the trial's record."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def ids_off_route(work: Path, record: Mapping[str, Any], policy: Mapping[str, Any]) -> list[str]:
    """An error when any request id of a session, whatever its status, lacks the route's prefix."""
    prefix = policy["route"]["request_id_prefix"]
    ids = {str(value) for value in record.get("request_ids") or [] if value}
    try:
        ids |= {
            str(row["request_id"])
            for row in claude_runtime.read_jsonl(work / "model_calls.jsonl")
            if row.get("request_id")
        }
    except (OSError, ValueError):
        pass  # no model-call log: a session that made no call has no id to check
    outside = [value for value in ids if not value.startswith(prefix)]
    return [f"{OFF_ROUTE}: {len(outside)} of {len(ids)}"] if outside else []


def route_errors(record: Mapping[str, Any], policy: Mapping[str, Any]) -> list[str]:
    """Errors of a certified session whose request ids do not carry the route's prefix."""
    prefix = policy["route"]["request_id_prefix"]
    ids = [str(value) for value in record.get("request_ids") or []]
    if not ids:
        return [NO_REQUEST]
    outside = [value for value in ids if not value.startswith(prefix)]
    return [f"{OFF_ROUTE}: {len(outside)} of {len(ids)}"] if outside else []


def recovered_cuts(work: Path, tokens: int, model: str) -> tuple[int, list[str]]:
    """Count the replies cut at ``tokens`` output tokens and resumed, from the native transcript.

    Returns the count and every reason the session is not purely that. A cut reply is one
    message whose every transcript record has stop reason ``max_tokens`` and exactly
    ``tokens`` output tokens. It is recovered when a meta user record whose parent is the
    reply's last record is the plain string Claude Code writes, opening with
    ``CUT_MESSAGE``. Every cut reply must have its message,
    every meta message must be such a message after a cut reply, and the limit Claude
    Code reports for the model must be above the count (so the stop was not its own limit).
    The record and the stream cannot show this: the audit's label is shared by two CLI
    messages and is not counted, and the stream gives a cut reply no stop reason.
    """
    try:
        native = claude_runtime.read_jsonl(work / "native.jsonl")
        events = claude_runtime.read_jsonl(work / "stream.jsonl")
    except (OSError, ValueError) as exc:
        return 0, [f"the transcript or the stream cannot be read: {type(exc).__name__}"]
    problems: list[str] = []
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    limit = ((result.get("modelUsage") or {}).get(model) or {}).get("maxOutputTokens")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= tokens:
        problems.append("the output limit recorded for the model is not above the declared count")
    replies: dict[str, list[dict[str, Any]]] = {}
    for record in native:
        message = record.get("message") or {}
        if record.get("type") == "assistant" and message.get("model") != SYNTHETIC_MODEL:
            replies.setdefault(str(message.get("id")), []).append(record)
    ends: set[str] = set()  # the uuid of each cut reply's last record
    cuts = 0
    for records in replies.values():
        stops = [(r.get("message") or {}).get("stop_reason") for r in records]
        if "max_tokens" not in stops:
            continue
        counts = [((r.get("message") or {}).get("usage") or {}).get("output_tokens") for r in records]
        if set(stops) != {"max_tokens"} or set(counts) != {tokens}:
            problems.append("a reply stopped by max_tokens is not at the declared count in every record")
            continue
        cuts += 1
        end = records[-1].get("uuid")
        if not isinstance(end, str) or not end or end in ends:
            problems.append("a cut reply's last record has no id of its own")
            continue
        ends.add(end)
    answered: set[str] = set()
    for record in native:
        if record.get("type") != "user" or record.get("isMeta") is not True:
            continue
        said = (record.get("message") or {}).get("content")
        parent = record.get("parentUuid")
        if not isinstance(said, str) or not said.startswith(CUT_MESSAGE):
            problems.append("a CLI meta message other than the output-limit message")
        elif not isinstance(parent, str) or parent not in ends or parent in answered:
            problems.append("an output-limit message does not follow a cut reply of its own")
        else:
            answered.add(parent)
    if answered != ends:
        problems.append("a cut reply has no output-limit message after it")
    if not cuts:
        problems.append("no reply was cut at the declared count")
    return cuts, list(dict.fromkeys(problems))


def output_token_difference(work: Path) -> dict[str, int] | None:
    """The output tokens a session's result reports against those of its recorded replies (#1996).

    A request that leaves no reply record has no request id to check against the route; the
    totals are the one place it shows. Each reply counts once, at its last record's count.
    This is a recorded fact and changes no classification. ``None`` when the transcript, the
    stream or the result's count cannot be read: that is no reading, not a difference of 0.
    """
    try:
        native = claude_runtime.read_jsonl(work / "native.jsonl")
        events = claude_runtime.read_jsonl(work / "stream.jsonl")
    except (OSError, ValueError):
        return None
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    reported = (result.get("usage") or {}).get("output_tokens")
    if not isinstance(reported, int) or isinstance(reported, bool):
        return None
    counts: dict[str, int] = {}
    for record in native:
        message = record.get("message") or {}
        if record.get("type") != "assistant" or not message.get("id"):
            continue
        count = (message.get("usage") or {}).get("output_tokens")
        counts[str(message["id"])] = count if isinstance(count, int) and not isinstance(count, bool) else 0
    recorded = sum(counts.values())
    return {"reported": reported, "recorded": recorded, "difference": reported - recorded}


def accept_output_cut(
    found: dict[str, Any],
    work: Path,
    runtime: Mapping[str, Any],
    schema: Mapping[str, Any],
    policy: Mapping[str, Any],
) -> dict[str, Any]:
    """Reclassify a session whose only fault is the declared cut.

    Anything else keeps the registered classification; a session that reached the gate
    below but whose transcript is not purely declared cuts also gains
    ``output_cut_not_accepted``, the reasons.

    Applies when the route names the session's model under ``CUT_SETTING``, the registered
    classification reached its feedback branch (so no refusal, violation, CLI failure or
    audit error decided first) with the output-limit label as the only feedback, and
    ``recovered_cuts`` finds nothing but declared cuts. The two branches that follow the
    feedback branch in the registered ``certify`` are then applied again: no answer, then
    the answer schema. The status and error the classification gave before are kept on the
    record as ``registered_status`` and ``registered_error``; for a coordinator ``run_model``
    replaces them with what the registered rules alone say (``with_registered_view``).
    """
    setting = (policy["route"].get(CUT_SETTING) or {}).get(runtime["model"])
    if (
        setting is None
        or found.get("status") != "INVALID_OUTPUT"
        or not str(found.get("error", "")).startswith(FEEDBACK_BRANCH)
        or found.get("structured_output_feedback") != [CUT_FEEDBACK]
        or found.get("trace_errors")
        or found.get("trace_violations")
        or found.get("refusal_evidence")
        or found.get("trace_audited") is not True
    ):
        return found
    cuts, problems = recovered_cuts(work, setting["output_tokens"], runtime["model"])
    if problems:
        return {**found, "output_cut_not_accepted": problems}
    from jsonschema import ValidationError, validate

    out = {**found, "output_cuts_accepted": cuts, "registered_status": found["status"],
           "registered_error": found["error"]}
    del out["error"]
    answer_path = work / "answer.json"
    if not answer_path.exists():
        out.update(status="INVALID_OUTPUT", error="no structured output")
        return out
    try:
        validate(json.loads(answer_path.read_text()), schema)
        out["status"] = "VALID"
    except ValidationError as exc:
        out.update(status="INVALID_OUTPUT", error=str(exc)[:1500])
    return out


def certify_on_route(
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
    """The registered ``certify``, then the route's one departure (``accept_output_cut``)."""
    found = certify(work, runtime, schema, policy, role=role, session_id=session_id,
                    exit_code=exit_code, retained_errors=retained_errors)
    return accept_output_cut(found, Path(work), runtime, schema, policy)


def with_registered_view(found: dict[str, Any], registered: Mapping[str, Any]) -> dict[str, Any]:
    """Put on a coordinator's record what the registered rules alone say, where it differs.

    ``found`` was classified with the session's specialists certified by the route's rule;
    ``registered`` is the registered ``certify`` of the same folder with nothing replaced.
    When status, error and trace errors agree, ``found`` is returned as it is. Otherwise
    ``registered_status``, ``registered_error`` (when the registered rules give one) and
    ``registered_trace_errors`` (when they find any) say what they made of the session, so
    that a coordinator accepted only because its specialists were is marked as such.
    """
    same = all(registered.get(key) == found.get(key) for key in ("status", "error"))
    if same and list(registered.get("trace_errors") or []) == list(found.get("trace_errors") or []):
        return found
    out = {key: value for key, value in found.items() if key != "registered_error"}
    out["registered_status"] = registered.get("status")
    if "error" in registered:
        out["registered_error"] = registered["error"]
    if registered.get("trace_errors"):
        out["registered_trace_errors"] = list(registered["trace_errors"])
    return out


@contextmanager
def children_certified_on_route(policy: Mapping[str, Any]) -> Iterator[None]:
    """While a coordinator is classified, certify its specialists by the route's rule too.

    The registered classification re-certifies each specialist with the classifier its
    module names ``certify``. That name is pointed at ``certify_on_route`` for the length
    of the call and put back, and only when the route accepts a cut; no frozen file is
    edited. Without it a specialist this route accepted would fail its coordinator.

    ``classify_interrupted`` runs in the same scope. It certifies the interrupted session
    itself through that name too, but takes only the audit's errors, violations, refusal
    evidence and specialist statuses from the result, none of which acceptance changes:
    an interrupted session is never accepted, and its accepted specialists are not listed
    as failures.
    """
    if not policy["route"].get(CUT_SETTING):
        yield
        return
    registered = run_claude_program.certify
    run_claude_program.certify = certify_on_route  # type: ignore[assignment]
    try:
        yield
    finally:
        run_claude_program.certify = registered  # type: ignore[assignment]


def run_model(
    work: Path,
    runtime: dict[str, Any],
    prompt: str,
    system: str,
    schema: dict[str, Any],
    *,
    child: bool = False,
) -> dict[str, Any]:
    """Launch one fresh session on the gateway route and retain every outcome.

    The steps and their order are those of the registered ``run_model``. Three things
    differ: the policy and environment carry the route, the evidence server is this
    folder's wrapper, and a session the registered rules call VALID or INVALID_OUTPUT is
    INVALID_TRACE when its request ids are not the route's. A fourth differs only on a
    route that declares ``accept_output_cut``: the session is classified by
    ``certify_on_route``, and a coordinator's record also carries what the registered
    rules alone say whenever that differs. ``runtime["effort"]`` is the
    effort Claude Code records for the model (what the audit requires) and
    ``runtime["effort_flag"]`` the flag that is passed.
    """
    policy = load_policy(runtime["route"])
    url, token = route_from_environment()
    role = claude_runtime.session_role(runtime["arm"], child=child)
    session_id = str(uuid.uuid4())
    (work / "cwd").mkdir()
    (work / "input.txt").write_text(prompt)
    (work / "system.txt").write_text(system)
    write_json(work / "schema.json", schema)
    write_json(work / "runtime.json", runtime)
    env = session_environment(
        os.environ, runtime["claude_config_dir"], policy, model=runtime["model"], url=url, token=token
    )
    tooled = role in claude_runtime.TOOL_ROLES
    claude_runtime.write_settings(work, policy)
    claude_runtime.write_mcp_config(
        work,
        policy,
        role=role,
        env=server_environment(
            env, url=url, token_file=runtime.get("token_file") if role == "L3" else None
        ),
        server=[sys.executable, str(SERVER), "--config", str(work / "runtime.json")] if tooled else None,
    )
    command = claude_runtime.make_command(
        policy,
        work,
        executable=runtime["executable"],
        model=runtime["model"],
        role=role,
        session_id=session_id,
        effort=runtime["effort_flag"],
    )
    write_json(work / "command.json", command)
    record: dict[str, Any] = {
        "status": "STARTED",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "model": runtime["model"],
        "session_id": session_id,
        "prompt_sha256": sha256(work / "input.txt"),
    }
    write_json(work / "record.json", record)
    finished = False
    interrupted = None
    try:
        record["exit_code"] = claude_runtime.execute(
            command, prompt, work, env=env, deadline=runtime["deadline"], child=child
        )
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
        claude_runtime.retain_native(work, session_id, runtime["claude_config_dir"])
        with (work / "model_calls.jsonl").open("x") as stream:
            for call in claude_runtime.model_calls(claude_runtime.read_jsonl(work / "native.jsonl")):
                stream.write(json.dumps(call, sort_keys=True) + "\n")
    except (OSError, ValueError) as exc:
        record["trace_errors"] = [str(exc)]
    if interrupted is not None:
        record["interrupted_by"] = interrupted
        with children_certified_on_route(policy):
            record.update(
                classify_interrupted(
                    work,
                    runtime,
                    schema,
                    policy,
                    role=role,
                    session_id=session_id,
                    interrupted=interrupted,
                    retained_errors=record.get("trace_errors", []),
                    child=child,
                )
            )
    if finished:
        if not child:
            _retain_child_transcripts(work, runtime["claude_config_dir"])
        try:
            events = claude_runtime.read_jsonl(work / "stream.jsonl")
        except (OSError, ValueError):
            events = []
        result = next((e for e in reversed(events) if e.get("type") == "result"), {})
        if result.get("structured_output") is not None:
            write_json(work / "answer.json", result["structured_output"])
        if result and result.get("is_error"):
            write_json(
                work / "cli_result.json",
                {
                    key: result.get(key)
                    for key in (
                        "subtype",
                        "is_error",
                        "stop_reason",
                        "terminal_reason",
                        "api_error_status",
                        "result",
                    )
                },
            )
        arguments: dict[str, Any] = {
            "role": role,
            "session_id": session_id,
            "exit_code": record["exit_code"],
            "retained_errors": record.get("trace_errors", []),
        }
        with children_certified_on_route(policy):
            found = certify_on_route(work, runtime, schema, policy, **arguments)
        if policy["route"].get(CUT_SETTING) and not child:
            # A specialist has no specialists of its own, so its record already says what
            # the registered rules made of it. A coordinator's has to be asked for.
            found = with_registered_view(found, certify(work, runtime, schema, policy, **arguments))
        record.update(found)
    # The route holds for every session. An answer that is off route, or has no request
    # id, is INVALID_TRACE; any other status keeps the registered precedence and carries
    # the error, and the batch stops on it.
    answered = record["status"] in {"VALID", "INVALID_OUTPUT"}
    off_route = (route_errors(record, policy) if answered else []) or ids_off_route(work, record, policy)
    if off_route:
        record["route_errors"] = off_route
        if answered:
            record["trace_errors"] = [*record.get("trace_errors", []), *off_route]
            record["status"] = "INVALID_TRACE"
    record["ended_at"] = datetime.now(timezone.utc).isoformat()
    write_json(work / "record.json", record)
    return record

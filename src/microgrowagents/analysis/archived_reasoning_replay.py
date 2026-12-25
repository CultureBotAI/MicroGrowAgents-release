"""Render an archived record from pinned source literals, without running its builder."""

from __future__ import annotations

import argparse
import ast
from contextlib import ExitStack
import ctypes as ctypes  # Retain the existing publication test seam.
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import stat
import subprocess
from typing import Any

from microgrowagents.utils.directory_publication import rename_exclusively as _rename_exclusively

_MODELS = {"INFERRED_MODEL_FEB_2026", "INFERRED_MODEL_MAY_2026"}
_SELECTED = {"NONDETERMINISTIC_GENERATIVE", "HUMAN_JUDGEMENT"}
_OUTPUTS = {"reasoning_trace.json", "reasoning_trace.md"}
#: The reasoning-trace module as it stood when the archived record was made: a
#: byte-identical copy, never edited. The live module is ``reasoning_trace.py``.
ARCHIVED_CORE = "archived_reasoning_core.py"
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_CLAIM_FIELDS = (
    "claim_id", "claim_text", "claim_type", "status", "confidence", "asserted_by",
    "derived_from_activities", "falsifiable", "falsification_test", "refuted_by_activity",
    "refutation_note", "supersedes", "superseded_by", "reporting_decision", "human_reviewed",
)
_ACTIVITY_FIELDS = ("activity_id", "label", "activity_type", "determinism", "dbtl_phase",
                    "used", "generated", "description")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _literal(node: ast.AST, names: dict[str, Any]) -> Any:
    """Interpret data expressions only; calls, attributes and unknown names refuse."""
    if isinstance(node, ast.Constant):
        _require(type(node.value) in (str, int, float, bool, type(None)), "Unsupported literal")
        return node.value
    if isinstance(node, ast.Name):
        _require(node.id in names, f"Unbound literal name at line {node.lineno}")
        return names[node.id]
    if isinstance(node, (ast.List, ast.Tuple)):
        values = [_literal(value, names) for value in node.elts]
        return values if isinstance(node, ast.List) else tuple(values)
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            _require(key is not None, "Unsupported dictionary expansion")
            assert key is not None
            decoded = _literal(key, names)
            _require(isinstance(decoded, str) and decoded not in result,
                     "Unsupported or duplicate dictionary key")
            result[decoded] = _literal(value, names)
        return result
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _literal(node.left, names), _literal(node.right, names)
        _require(type(left) is type(right) and type(left) in (str, list, tuple),
                 "Unsupported literal addition")
        return left + right
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                parts.append(value.value)
            elif isinstance(value, ast.FormattedValue) and value.conversion == -1 and value.format_spec is None:
                decoded = _literal(value.value, names)
                _require(type(decoded) in (str, int), "Unsupported string field")
                parts.append(str(decoded))
            else:
                raise ValueError("Unsupported string expression")
        return "".join(parts)
    if isinstance(node, ast.ListComp):
        _require(len(node.generators) == 1, "Unsupported multiple generators")
        generator = node.generators[0]
        _require(not generator.ifs and not generator.is_async and isinstance(generator.target, ast.Name),
                 "Unsupported comprehension")
        assert isinstance(generator.target, ast.Name)
        values = _literal(generator.iter, names)
        _require(type(values) in (list, tuple) and len(values) <= 100, "Unsupported comprehension extent")
        return [_literal(node.elt, {**names, generator.target.id: value}) for value in values]
    raise ValueError(f"Unsupported literal expression at line {getattr(node, 'lineno', 0)}")


def _mapping(value: Any) -> dict[str, Any]:
    _require(isinstance(value, dict), "Expected a record mapping")
    return value


def _minimal_claim(value: Any) -> dict[str, Any]:
    claim = _mapping(value)
    result = {key: claim[key] for key in _CLAIM_FIELDS if key in claim}
    evidence = claim.get("evidence") or []
    priors = claim.get("expert_priors") or []
    _require(isinstance(evidence, list) and isinstance(priors, list), "Expected evidence/prior lists")
    result["evidence"] = [{key: item[key] for key in ("description", "entity_ref", "evidence_strength")
                           if key in item} for item in map(_mapping, evidence)]
    # The existing core consumes only this count, never the identifying prior details.
    result["expert_priors"] = [{} for _ in priors]
    return result


def _minimal_activity(activity: dict[str, Any]) -> dict[str, Any]:
    result = {key: activity[key] for key in _ACTIVITY_FIELDS if key in activity}
    nondeterminism = _mapping(activity.get("nondeterminism") or {})
    invocation = _mapping(nondeterminism.get("llm_invocation") or {})
    inferred = _mapping(invocation.get("inferred_model") or {})
    review = invocation.get("human_review") or nondeterminism.get("human_decision")
    decision = review.get("decision") if isinstance(review, dict) else None
    result["nondeterminism"] = {"llm_invocation": {
        "inferred_model": {key: inferred.get(key) for key in ("model_id", "confidence")},
        "human_review": {"decision": decision}}}
    return result


def _selected_name_uses(function: ast.FunctionDef, assembly: ast.Call) -> None:
    """Allow only the pinned builders' declarations, appends and final assembly."""
    declarations: dict[str, tuple[ast.Name, ast.AST]] = {}
    for statement in function.body:
        target: ast.AST | None = None
        value: ast.AST | None = None
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target, value = statement.targets[0], statement.value
        elif isinstance(statement, ast.AnnAssign):
            target, value = statement.target, statement.value
            _require(not isinstance(target, ast.Name) or target.id != "claims", "Unsupported annotated claims")
        if isinstance(target, ast.Name) and target.id in ("claims", "activities", "A"):
            _require(target.id not in declarations and value is not None, "Unsupported selected declaration")
            assert value is not None
            declarations[target.id] = (target, value)
    _require("activities" in declarations and "A" in declarations, "Unsupported activity collection")
    _, initial = declarations["activities"]
    _require(isinstance(initial, ast.List) and not initial.elts, "Unsupported initial activities")
    _, append = declarations["A"]
    _require(isinstance(append, ast.Attribute) and append.attr == "append"
             and isinstance(append.value, ast.Name) and append.value.id == "activities",
             "Unsupported activity appender")
    assert isinstance(append, ast.Attribute)
    allowed: set[ast.AST] = {target for target, _ in declarations.values()}
    allowed.add(append.value)
    keywords = {keyword.arg: keyword.value for keyword in assembly.keywords}
    _require(len(keywords) == len(assembly.keywords), "Unsupported duplicate assembly keyword")
    for name in ("claims", "activities"):
        value = keywords.get(name)
        if name == "claims" and name not in declarations:
            _require(isinstance(value, ast.List) and not value.elts, "Unsupported empty claims")
        else:
            _require(isinstance(value, ast.Name) and value.id == name, "Unsupported selected assembly")
            assert value is not None
            allowed.add(value)
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "A":
            _require(not node.keywords and len(node.args) == 1 and isinstance(node.args[0], ast.Call)
                     and isinstance(node.args[0].func, ast.Name) and node.args[0].func.id == "activity",
                     "Unsupported activity insertion")
            allowed.add(node.func)
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and node.id in ("claims", "activities", "A"):
            _require(node in allowed, "Unsupported selected-name mutation or alias")


def selected_manifests(source: bytes) -> list[dict[str, Any]]:
    """Reconstruct consumed fields; omit entities, unused attribution and prior text."""
    _require(len(source) <= 1_000_000, "Builder source exceeds the bounded input size")
    tree = ast.parse(source)
    constants: dict[str, Any] = {}
    node: ast.AST
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in _MODELS:
                _require(target.id not in constants, "Duplicate model constant")
                constants[target.id] = _literal(node.value, {})
    _require(constants.keys() == _MODELS, "Missing historical model constants")
    manifests = []
    for number in (0, 1, 2):
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name == f"build_round{number}"]
        _require(len(functions) == 1, "Missing or duplicate round builder")
        function = functions[0]
        parents = {child: node for node in ast.walk(function) for child in ast.iter_child_nodes(node)}
        returns = [node for node in function.body if isinstance(node, ast.Return)]
        _require(len(returns) == 1 and isinstance(returns[0].value, ast.Call), "Unsupported round return")
        assembly = returns[0].value
        assert isinstance(assembly, ast.Call)
        _require(isinstance(assembly.func, ast.Name) and assembly.func.id == "assemble", "Unsupported round assembly")
        _selected_name_uses(function, assembly)
        keywords = {kw.arg: kw.value for kw in assembly.keywords}
        _require("round_id" in keywords and "round_meta" in keywords, "Missing round identity")
        round_id = _literal(keywords["round_id"], constants)
        round_meta = _mapping(_literal(keywords["round_meta"], constants))
        _require(round_meta.get("round_number") == number and isinstance(round_id, str), "Invalid round identity")
        claims = []
        activities = []
        seen_claims = False
        for node in sorted(ast.walk(function), key=lambda item: getattr(item, "lineno", -1)):
            if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
                _require(node.target.id not in ("claims", "activities"), "Unsupported selected-section mutation")
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                    _require(node.func.value.id not in ("claims", "activities"), "Unsupported selected-section mutation")
                if isinstance(node.func, ast.Name) and node.func.id == "A":
                    _require(len(node.args) == 1 and isinstance(node.args[0], ast.Call)
                             and isinstance(node.args[0].func, ast.Name) and node.args[0].func.id == "activity",
                             "Unsupported activity insertion")
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "claims"):
                _require(parents[node] is function and not seen_claims, "Unsupported claims assignment")
                seen_claims = True
                values = _literal(node.value, constants)
                _require(isinstance(values, list), "Expected a claim list")
                claims = [_minimal_claim(value) for value in values]
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "activity"):
                continue
            _require(len(node.args) == 4, "Unsupported activity arguments")
            if _literal(node.args[3], constants) not in _SELECTED:
                continue
            parent = parents[node]
            _require(isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name)
                     and parent.func.id == "A" and len(parent.args) == 1, "Unsupported activity insertion")
            statement = parents[parent]
            _require(isinstance(statement, ast.Expr) and parents[statement] is function,
                     "Unsupported conditional activity")
            values = [_literal(arg, constants) for arg in node.args]
            activity = dict(zip(("activity_id", "label", "activity_type", "determinism"), values))
            for keyword in node.keywords:
                _require(keyword.arg is not None and keyword.arg not in activity, "Unsupported activity keyword")
                assert keyword.arg is not None
                activity[keyword.arg] = _literal(keyword.value, constants)
            activities.append(_minimal_activity(activity))
        _require(seen_claims or number == 0, "Missing historical claims")
        manifests.append({"round_id": round_id, "round": {"round_number": number},
                          "claims": claims, "activities": activities})
    return manifests


def _contract(data: bytes) -> dict[str, Any]:
    contract = _mapping(json.loads(data))
    _require(type(contract.get("schema_version")) is int and contract["schema_version"] == 1,
             "Unsupported contract version")
    _require(isinstance(contract.get("record_id"), str)
             and re.fullmatch(r"[a-z0-9_-]+", contract["record_id"]) is not None, "Invalid record identity")
    source = _mapping(contract.get("source"))
    _require(source.keys() == {"revision", "builder_path", "builder_sha256", "reasoning_core_sha256"},
             "Unexpected source identity fields")
    for key, length in (("revision", 40), ("builder_sha256", 64), ("reasoning_core_sha256", 64)):
        _require(isinstance(source.get(key), str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", source[key]) is not None,
                 "Invalid source identity")
    path_value = source.get("builder_path")
    _require(isinstance(path_value, str) and bool(path_value), "Invalid builder path")
    assert isinstance(path_value, str)
    relative = PurePosixPath(path_value)
    _require(not relative.is_absolute() and ".." not in relative.parts and ":" not in path_value,
             "Invalid builder path")
    outputs = _mapping(contract.get("outputs"))
    _require(outputs.keys() == _OUTPUTS, "Expected exactly two record outputs")
    for output in outputs.values():
        pin = _mapping(output)
        _require(isinstance(pin.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]) is not None
                 and type(pin.get("size_bytes")) is int and pin["size_bytes"] > 0, "Invalid output pin")
    counts = contract.get("round_counts")
    _require(isinstance(counts, list) and len(counts) == 3, "Expected three round counts")
    assert isinstance(counts, list)
    for number, row in enumerate(counts):
        row = _mapping(row)
        _require(type(row.get("round_number")) is int and row["round_number"] == number
                 and all(type(row.get(key)) is int and row[key] >= 0
                 for key in ("claims", "generative_steps")), "Invalid round counts")
    return contract


def _source(identity: dict[str, Any], repository: Path, supplied: Path | None) -> bytes:
    if supplied is not None:
        _require(not supplied.is_symlink() and supplied.is_file(), "Builder source must be a regular file")
        data = supplied.read_bytes()
    else:
        # Partial clones must never trigger Git's implicit promisor fetch.
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        result = subprocess.run(["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(repository), "cat-file", "blob",
                                 f"{identity['revision']}:{identity['builder_path']}"],
                                env=env, capture_output=True, check=False)
        if result.returncode:
            raise ValueError("Pinned historical Git source unavailable (Git must support --no-lazy-fetch). No fetch was attempted. "
                             f"Explicitly run: git fetch origin {identity['revision']} "
                             "or supply the exact file with --builder-source.")
        data = result.stdout
    _require(_sha(data) == identity["builder_sha256"], "Historical builder hash mismatch")
    return data


def _directories(path: Path, handles: ExitStack, *, create: bool) -> int:
    current = os.open(path.anchor, _DIRECTORY)
    handles.callback(os.close, current)
    for part in path.parts[1:]:
        try:
            child = os.open(part, _DIRECTORY, dir_fd=current)
        except FileNotFoundError:
            if not create:
                raise
            os.mkdir(part, 0o700, dir_fd=current)
            child = os.open(part, _DIRECTORY, dir_fd=current)
        handles.callback(os.close, child)
        current = child
    return current


def _canonical(path: Path, expected: int) -> None:
    with ExitStack() as handles:
        actual = os.fstat(_directories(path, handles, create=False))
        bound = os.fstat(expected)
        _require((actual.st_dev, actual.st_ino) == (bound.st_dev, bound.st_ino), "Output directory moved during publication")


def _verify_published(path: Path, directory: int, payloads: dict[str, bytes]) -> None:
    for name, data in payloads.items():
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            _require(stat.S_ISREG(before.st_mode), "Published output is not a regular file")
            _require(stream.read() == data, "Published output changed during verification")
            after = os.fstat(stream.fileno())
        canonical = os.stat(name, dir_fd=directory, follow_symlinks=False)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode")
        _require(all(getattr(before, key) == getattr(after, key) == getattr(canonical, key) for key in fields),
                 "Published output changed during verification")
        _canonical(path, directory)


def _publish(path: Path, payloads: dict[str, bytes]) -> None:
    _require(".." not in path.parts, "Parent traversal is not permitted in the output path")
    path = path.absolute()
    with ExitStack() as handles:
        parent = _directories(path.parent, handles, create=True)
        _canonical(path.parent, parent)
        try:
            os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass  # Absence is required; final publication checks it atomically again.
        else:
            raise FileExistsError("Output destination already exists")
        staging_name = ".archived-record-" + secrets.token_hex(16)
        os.mkdir(staging_name, 0o700, dir_fd=parent)
        staging = path.with_name(staging_name)
        initial = os.stat(staging_name, dir_fd=parent, follow_symlinks=False)
        directory = os.open(staging_name, _DIRECTORY, dir_fd=parent)
        handles.callback(os.close, directory)
        opened = os.fstat(directory)
        _require((initial.st_dev, initial.st_ino) == (opened.st_dev, opened.st_ino)
                 and stat.S_IMODE(opened.st_mode) == 0o700 and not os.listdir(directory),
                 "Private staging changed during acquisition")
        for name, data in payloads.items():
            _canonical(staging, directory)
            descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            _canonical(staging, directory)
        _verify_published(staging, directory, payloads)
        _canonical(path.parent, parent)
        _rename_exclusively(parent, staging_name, path.name)
        _canonical(path, directory)
        _verify_published(path, directory, payloads)
        # On concurrent interference, preserve any newly published files; never unlink user changes.


def replay(contract_path: Path, output_dir: Path, *, repository: Path = Path("."),
           builder_source: Path | None = None) -> dict[str, Any]:
    """Verify inputs and rendered bytes before publishing to a new directory."""
    contract_bytes = contract_path.read_bytes()
    contract = _contract(contract_bytes)
    source = _source(contract["source"], repository, builder_source)
    # The core is the frozen copy, not the live module: the archived outputs were rendered by
    # the reasoning-trace module as it stood then, and the live module has changed since
    # (#1781). ``archived_reasoning_core.py`` holds those bytes unchanged, so it cannot
    # carry a note of its own; the contract pins its hash.
    core_path = Path(__file__).with_name(ARCHIVED_CORE)
    _require(core_path.is_file(), f"Archived reasoning core is missing: {ARCHIVED_CORE}")
    _require(_sha(core_path.read_bytes()) == contract["source"]["reasoning_core_sha256"],
             "Installed reasoning core hash mismatch")
    from . import archived_reasoning_core as reasoning_trace

    manifests = selected_manifests(source)
    counts = [{"round_number": number, "claims": len(item["claims"]), "generative_steps": len(item["activities"])}
              for number, item in enumerate(manifests)]
    _require(counts == contract["round_counts"], "Selected record counts mismatch")
    trace = reasoning_trace.build_reasoning_trace(manifests)
    summary = reasoning_trace.summarize(trace)
    payloads = {
        "reasoning_trace.json": (json.dumps(reasoning_trace.render_json(trace, summary), indent=2) + "\n").encode(),
        "reasoning_trace.md": reasoning_trace.render_markdown(trace, summary).encode(),
    }
    actual = {name: {"sha256": _sha(data), "size_bytes": len(data)} for name, data in payloads.items()}
    _require(actual == contract["outputs"], "Archived output identity mismatch; no output written")
    receipt = {"record_id": contract["record_id"], "contract_sha256": _sha(contract_bytes),
               "source": contract["source"], "input_kind": "reconstructed_selected_fields",
               "original_yaml_recovered": False, "historical_invocation_proven": False,
               "full_builder_executed": False, "expert_prior_projection": "count_only",
               "selected_input_sha256": [_sha(json.dumps(item, sort_keys=True, separators=(",", ":")).encode())
                                         for item in manifests], "round_counts": counts, "outputs": actual}
    payloads["REPLAY_RECEIPT.json"] = (json.dumps(receipt, indent=2) + "\n").encode()
    _publish(output_dir, payloads)
    return receipt


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point; errors report technical categories, never record text."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--repository", type=Path, default=Path("."))
    source.add_argument("--builder-source", type=Path)
    args = parser.parse_args(argv)
    try:
        receipt = replay(args.contract, args.output_dir, repository=args.repository, builder_source=args.builder_source)
    except (OSError, ValueError, SyntaxError, TypeError, KeyError) as exc:
        # SyntaxError text can contain a source literal; expose only its category/location.
        message = (f"Unsupported source syntax at line {exc.lineno}" if isinstance(exc, SyntaxError)
                   else str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
        parser.exit(1, f"Archived replay refused: {message}\n")
    print(f"Verified archived record {receipt['record_id']}; wrote two outputs and a technical receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Versioned, checkout-independent bindings for replay command scripts (#1266).

This covers script filenames recognized in a command or one level of a just recipe, and
scripts a command reads from a pinned commit with ``git show <full hash>:<path>``, which
are bound by their bytes at that commit (#2226). Imported modules, configuration and
arbitrary shell interpretation remain outside its scope. Legacy absolute-path digests
are checked only with retained location evidence.

A replay may also declare ``bound_source_files``: tracked files other than its scripts
whose bytes its result depends on, such as the modality registry a sidecar is rendered
from (#2198). Their digest is a separate, opt-in binding. It leaves the script digest and
its scheme unchanged, so activities that declare no bound files behave as before.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

CODE_HASH_SCHEME = "repo-relative-scripts-v2"

#: Folder, relative to a checkout, holding one file per replay step whose write targets
#: are not restored. The replay runner writes a file when the step's backup is complete,
#: before its command runs, and removes it when every target is restored; so a failed
#: restore, an interrupt or a kill leaves it. While any is there no replay starts and
#: the manifest builder refuses to write: a rerun would delete the backup, the only
#: intact copy, and a build would record the changed files (#2253). It is in the
#: checkout, not beside the backup, so every session sees it.
NOT_RESTORED_DIR = Path("data") / "provenance" / "replay_not_restored"


def unrestored_replay_records(root: Path) -> dict[str, str]:
    """Replay steps of the checkout at `root` recorded as not restored: activity id to the record's text."""
    folder = root / NOT_RESTORED_DIR
    found: dict[str, str] = {}
    if folder.is_dir():
        for path in sorted(folder.glob("*.txt")):
            text = path.read_text(encoding="utf-8", errors="replace")
            first = text.splitlines()[0] if text.strip() else ""
            found[first.removeprefix("activity: ") if first.startswith("activity: ") else path.stem] = text
    return found


def replay_record_is_running(text: str) -> bool:
    """Whether the process that wrote a not-restored record is still alive on this host.

    A record is written before every replay command, so a healthy replay has one too.
    The record names its writer's process id and host; a record whose restore failed,
    or whose writer is gone or on another host, is not running. A process id can be
    reused, so "running" means "appears to be" (#2267).
    """
    fields = dict(line.split(": ", 1) for line in text.splitlines() if ": " in line)
    if "state: RESTORE FAILED" in text or fields.get("host") != socket.gethostname():
        return False
    try:
        os.kill(int(fields.get("pid", "")), 0)
    except (ValueError, ProcessLookupError):
        return False
    except PermissionError:  # alive, owned by someone else
        return True
    except OSError:
        return False
    return True
SOURCE_HASH_SCHEME = "repo-relative-sources-v1"


@dataclass(frozen=True)
class CodeBinding:
    """Result of comparing retained source binding with current script bytes."""

    status: str  # MATCH | STALE | UNVERIFIABLE
    reason: str = ""


def scripts_in_just_recipe(recipe: str, root: Path, *, legacy: bool = False) -> list[Path]:
    """Return recognized script tokens from one recipe, without running just."""
    justfile = root / "justfile"
    if not justfile.is_file():
        return []
    body: list[str] = []
    capturing = False
    for line in justfile.read_text(encoding="utf-8").splitlines():
        header = re.match(r"^([a-z][a-z0-9-]*)(?:\s+[^:\n]*)?:", line)
        if header:
            if capturing:
                break
            capturing = header.group(1) == recipe
            continue
        if capturing:
            if line.strip() and not line.startswith((" ", "\t")):
                break
            body.append(line)
    if legacy:
        return [root / token for line in body
                for token in line.replace("'", " ").replace('"', " ").split()
                if token.endswith((".py", ".sh")) and (root / token).is_file()]

    # Native just quiet/ignore-error prefixes are not shell command text.
    # Normalize them only for portable analysis, after legacy discovery returns.
    body = [line.lstrip().lstrip("@-").lstrip() for line in body]
    body = [line for line in body if not line.startswith("#")]
    unsupported = re.compile(
        r"(?:^|[\s;&|()])(?:cd|pushd|popd|if|elif|else|then|fi|for|while|until|do|done|"
        r"case|esac|function|eval|exec|source)(?:[\s;&|()]|$)"
    )
    if any(unsupported.search(line) for line in body):
        return []
    return [root / token for line in body
            for token in line.replace("'", " ").replace('"', " ").split()
            if token.endswith((".py", ".sh"))]


def _legacy_script_paths(command: str, root: Path) -> list[Path]:
    """Keep the historical token-discovery scope, including lexical path spelling."""
    tokens = [token.strip("\"'") for token in command.split()]
    bases = [root]
    for index, token in enumerate(tokens):
        if token == "cd" and index + 1 < len(tokens):
            candidate = root / tokens[index + 1]
            if candidate.is_dir():
                bases.append(candidate)
    paths: list[Path] = []
    for token in tokens:
        if token.endswith((".py", ".sh")) and not token.startswith("-"):
            candidates = [base / token for base in bases]
            existing = [path for path in candidates if path.is_file()]
            # A partially resolved command is not a source binding. Preserve a
            # missing candidate so _script_records rejects the complete binding.
            paths.extend(existing or candidates[:1])
    for index, token in enumerate(tokens):
        if token == "just" and index + 1 < len(tokens):
            paths.extend(scripts_in_just_recipe(tokens[index + 1], root, legacy=True))
    return sorted(set(paths))


@dataclass(frozen=True, order=True)
class PinnedScript:
    """A script a command reads from a pinned commit with ``git show <hash>:<path>`` (#2226).

    Its bytes are read from the repository's object store, not from the working tree, so
    the binding holds in any clone that has the commit. ``name`` is its record name in
    the digest; it cannot collide with a repository-relative path, which never starts
    with ``git:``.
    """

    commit: str
    path: str

    @property
    def name(self) -> str:
        return f"git:{self.commit}:{self.path}"


#: A full object name, SHA-1 or SHA-256. A shorter prefix can become ambiguous later.
_FULL_OBJECT_NAME = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def _pinned_script(token: str) -> PinnedScript | None:
    """Parse ``<full hash>:<path>``, refusing any spelling git could resolve differently later.

    Refused: an abbreviated hash, a branch, tag or other ref name, and a path that is
    empty, absolute, relative to the working directory (``./``) or contains ``..``.
    """
    revision, separator, path = token.partition(":")
    if not separator or _FULL_OBJECT_NAME.fullmatch(revision) is None:
        return None
    # Split by hand: PurePosixPath would drop "." segments and empty ones silently.
    if any(segment in ("", ".", "..") for segment in path.split("/")):
        return None
    return PinnedScript(revision, path)


def _pinned_bytes(script: PinnedScript, root: Path) -> bytes | None:
    """Read a pinned script's bytes from ``root``'s repository, or None if it cannot.

    The hash must name a commit itself (an annotated tag's own hash is refused, since it
    names another object), and the path must exist at that commit. A checkout without
    the commit, or without git, gets None, which leaves the binding unverifiable.

    Git reads only ``root``'s own repository (#2229). Inherited ``GIT_*`` variables are
    dropped, so a hook's ``GIT_DIR`` cannot redirect it. Discovery stops at ``root``, so a
    copy without ``.git`` inside another checkout does not read that checkout. A partial
    clone does not fetch, and replace refs cannot substitute other bytes.
    """
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CEILING_DIRECTORIES=str(root.parent), GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0")
    git = ["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(root)]
    try:
        commit = subprocess.run(
            [*git, "rev-parse", "--verify", "--quiet", f"{script.commit}^{{commit}}"],
            capture_output=True, text=True, timeout=60, check=False, env=env)
        if commit.returncode != 0 or commit.stdout.strip() != script.commit:
            return None
        blob = subprocess.run(
            [*git, "cat-file", "blob", f"{script.commit}:{script.path}"],
            capture_output=True, timeout=60, check=False, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return blob.stdout if blob.returncode == 0 else None


def _script_paths(command: str, root: Path) -> list[Path | PinnedScript] | None:
    """Resolve supported cd commands in order, without a repository-root fallback.

    ``git show <full hash>:<path>`` yields a ``PinnedScript`` (#2226); any other
    ``git show <rev>:<path>`` spelling makes the command unresolvable.
    """
    tokens = [token.strip("\"'") for token in command.split()]
    working = root
    paths: list[Path] = []
    pins: list[PinnedScript] = []
    skip = False
    for index, token in enumerate(tokens):
        if skip:
            skip = False
            continue
        if (token == "show" and index and tokens[index - 1] == "git"
                and index + 1 < len(tokens) and ":" in tokens[index + 1]):
            pin = _pinned_script(tokens[index + 1])
            if pin is None:
                return None
            pins.append(pin)
            skip = True
        elif token == "cd":
            # This parser supports only explicit `cd ... && ...` chains, not
            # occurrences of the same word among a command's arguments.
            if index and tokens[index - 1] != "&&":
                return None
            if index + 1 == len(tokens) or tokens[index + 1].startswith("-"):
                return None
            working = working / tokens[index + 1]
            if not working.is_dir():
                return None
            skip = True
        elif token == "just" and index + 1 < len(tokens):
            # Recipe discovery is intentionally one level and root-scoped.
            if working != root:
                return None
            recipe_paths = scripts_in_just_recipe(tokens[index + 1], root)
            if not recipe_paths:
                return None
            paths.extend(recipe_paths)
            skip = True
        elif token.endswith((".py", ".sh")) and not token.startswith("-"):
            paths.append(working / token)
    return [*sorted(set(paths)), *sorted(set(pins))]


def _script_records(
    command: str, root: Path, *, legacy: bool = False,
) -> list[tuple[str, bytes]] | None:
    """Read only contained scripts; retain lexical names for legacy hashing."""
    root = root.absolute()
    records: list[tuple[str, bytes]] = []
    paths: Sequence[Path | PinnedScript] | None = (
        _legacy_script_paths(command, root) if legacy else _script_paths(command, root))
    if paths is None:
        return None
    for path in paths:
        if isinstance(path, PinnedScript):
            pinned = _pinned_bytes(path, root)
            if pinned is None:
                return None
            records.append((path.name, pinned))
            continue
        try:
            relative = path.relative_to(root)
            path.resolve(strict=True).relative_to(root.resolve(strict=True))
            if not path.is_file() or ".." in relative.parts:
                return None
            content = path.read_bytes()
        except (OSError, ValueError, RuntimeError):
            return None
        records.append((relative.as_posix(), content))
    return records or None


def command_code_sha256(command: str, root: Path) -> str | None:
    """Hash framed relative names and bytes using the portable v2 scheme."""
    records = _script_records(command, root)
    if records is None:
        return None
    payload = {"scheme": CODE_HASH_SCHEME, "scripts": [
        {"path": name, "sha256": hashlib.sha256(content).hexdigest()}
        for name, content in sorted(records)
    ]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def _legacy_root(outcome: Mapping[str, Any], entities: Mapping[str, str]) -> PurePosixPath | None:
    """Recover one prefix from recorded absolute outputs and matching entity paths.

    No current-checkout fallback is allowed. Matching the resulting legacy digest
    authenticates this location spelling with the current script bytes; this does
    not create or backdate a new execution record.
    """
    outputs = outcome.get("outputs")
    if not isinstance(outputs, list) or not outputs:
        return None
    prefixes: set[PurePosixPath] = set()
    for output in outputs:
        if not isinstance(output, dict):
            return None
        entity_id, recorded = output.get("entity_id"), output.get("path")
        relative = entities.get(entity_id) if isinstance(entity_id, str) else None
        if not isinstance(recorded, str) or not isinstance(relative, str):
            return None
        absolute, suffix = PurePosixPath(recorded), PurePosixPath(relative)
        if (not absolute.is_absolute() or suffix.is_absolute() or not suffix.parts
                or ".." in absolute.parts or ".." in suffix.parts
                or absolute.parts[-len(suffix.parts):] != suffix.parts
                or len(absolute.parts) <= len(suffix.parts)):
            return None
        prefixes.add(PurePosixPath(*absolute.parts[:-len(suffix.parts)]))
    return next(iter(prefixes)) if len(prefixes) == 1 else None


def verify_code_binding(
    command: str, root: Path, outcome: Mapping[str, Any], entities: Mapping[str, str],
) -> CodeBinding:
    """Check the declared scheme without rewriting a historical replay outcome."""
    recorded = outcome.get("code_sha256")
    if not isinstance(recorded, str) or re.fullmatch(r"[0-9a-f]{64}", recorded) is None:
        return CodeBinding("UNVERIFIABLE", "no valid recorded script digest")
    scheme = outcome.get("code_hash_scheme")
    if scheme == CODE_HASH_SCHEME:
        current = command_code_sha256(command, root)
    elif "code_hash_scheme" not in outcome:
        prefix = _legacy_root(outcome, entities)
        if prefix is None:
            return CodeBinding("UNVERIFIABLE", "legacy digest has no consistent recorded checkout prefix")
        # Legacy digests covered a broader candidate set. Reproduce their exact
        # spelling only after the command's current working-dir targets resolve.
        current_records = _script_records(command, root)
        if current_records is None:
            return CodeBinding("UNVERIFIABLE", "command scripts cannot be fully resolved within this checkout")
        records = _script_records(command, root, legacy=True)
        if records is None:
            return CodeBinding("UNVERIFIABLE", "command scripts cannot be fully resolved within this checkout")
        legacy_contents = dict(records)
        if any(legacy_contents.get(name) != content for name, content in current_records):
            return CodeBinding("UNVERIFIABLE", "legacy digest does not cover the current command scripts")
        digest = hashlib.sha256()
        for name, content in sorted(records):
            digest.update((prefix / name).as_posix().encode("utf-8"))
            digest.update(content)
        current = digest.hexdigest()
    else:
        return CodeBinding("UNVERIFIABLE", "unsupported script digest scheme")
    if current is None:
        return CodeBinding("UNVERIFIABLE", "command scripts cannot be fully resolved within this checkout")
    if current != recorded:
        return CodeBinding("STALE", "current command-script binding differs from the recorded digest")
    return CodeBinding("MATCH")


def bound_sources_sha256(paths: Sequence[str], root: Path) -> str | None:
    """Hash declared repository-relative files, framed by their names (#2198).

    Returns None when the list is empty, or when any entry is absolute, climbs out of
    the checkout, resolves outside it, or is not a readable file: a partly resolved
    list is not a binding. The replay writer and ``stamp_replay_outcomes`` both call
    this function, so they cannot disagree about what is hashed.
    """
    if not paths:
        return None
    root = root.absolute()
    records: list[dict[str, str]] = []
    for name in paths:
        relative = PurePosixPath(name)
        if not relative.parts or relative.is_absolute() or ".." in relative.parts:
            return None
        path = root / relative
        try:
            path.resolve(strict=True).relative_to(root.resolve(strict=True))
            if not path.is_file():
                return None
            content = path.read_bytes()
        except (OSError, ValueError, RuntimeError):
            return None
        records.append({"path": relative.as_posix(), "sha256": hashlib.sha256(content).hexdigest()})
    payload = {"scheme": SOURCE_HASH_SCHEME,
               "sources": sorted(records, key=lambda record: record["path"])}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def verify_source_binding(
    paths: Sequence[str], root: Path, outcome: Mapping[str, Any],
) -> CodeBinding:
    """Check a replay outcome's bound-source digest against the current files (#2198)."""
    recorded = outcome.get("bound_sources_sha256")
    if not isinstance(recorded, str) or re.fullmatch(r"[0-9a-f]{64}", recorded) is None:
        return CodeBinding("UNVERIFIABLE", "no recorded digest of the bound source files")
    if list(outcome.get("bound_source_files") or []) != list(paths):
        return CodeBinding("STALE", "the declared bound source files differ from those the replay recorded")
    current = bound_sources_sha256(paths, root)
    if current is None:
        return CodeBinding("UNVERIFIABLE", "a bound source file cannot be read within this checkout")
    if current != recorded:
        return CodeBinding("STALE", "a bound source file differs from the recorded digest")
    return CodeBinding("MATCH")


#: A declared key: a dotted path of non-empty parts. The schema's ``KeyExclusion.keys``
#: carries the same pattern (#2223).
KEY_PATH_PATTERN = r"^[^.]+(\.[^.]+)*$"
#: Outputs a key exclusion may apply to: they are parsed, not compared as bytes (#2217).
KEY_EXCLUSION_SUFFIXES = (".yaml", ".yml", ".json")
_PIN = re.compile(r"[0-9a-f]{64}")


def key_exclusion_problems(spec: Mapping[str, Any], entity_paths: Mapping[str, Any]) -> list[str]:
    """Why a replay spec's key exclusions cannot be applied (#2198 and the PR #2199 reviews).

    The runner refuses a step with any problem before its command runs, and the
    manifest verifier rejects the manifest; both call this, so they cannot disagree
    (#2223). An exclusion loosens a comparison, so a malformed one is refused rather
    than skipped. Each must name one of the activity's expected outputs, once (#2219),
    with a YAML or JSON path in the same manifest (#2210, #2217); declare at least one
    key, each a dotted path of non-empty parts (#2213, #2223); and pin the recorded
    file's sha256 (#2202). ``entity_paths`` maps the manifest's own entity ids to
    their paths. Messages name ids and declared keys only.
    """
    expected = set(spec.get("expected_outputs") or [])
    problems: list[str] = []
    seen: set[Any] = set()
    for exclusion in spec.get("key_exclusions") or []:
        target = exclusion.get("entity")
        if target in seen:
            problems.append(f"{target} is declared more than once")
        seen.add(target)
        path = entity_paths.get(target)
        if target not in expected:
            problems.append(f"{target} is not one of this activity's expected_outputs")
        elif not isinstance(path, str) or not path:
            problems.append(f"{target} has no path, so it would never be compared")
        elif not path.lower().endswith(KEY_EXCLUSION_SUFFIXES):
            problems.append(f"{target} is not a YAML or JSON output")
        keys = exclusion.get("keys")
        if not isinstance(keys, list) or not keys:
            problems.append(f"{target} declares no keys")
        elif not all(isinstance(key, str) and re.fullmatch(KEY_PATH_PATTERN, key)
                     for key in keys):
            problems.append(f"{target} declares a key that is not a dotted path of non-empty parts")
        pin = exclusion.get("recorded_sha256")
        if not isinstance(pin, str) or _PIN.fullmatch(pin) is None:
            problems.append(f"{target} pins no valid recorded_sha256")
    return problems


def exclusion_declaration(exclusions: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The part of a key-exclusion declaration a replay receipt depends on (#2215).

    Entity, keys and pin, in a canonical order; the reason text is left out, since it
    does not change the comparison. The runner records this in the receipt before the
    command runs, and the stamp compares it with the declaration current at build time.
    """
    rows = []
    for exclusion in exclusions or []:
        keys = exclusion.get("keys")
        rows.append({
            "entity": exclusion.get("entity"),
            "keys": sorted(str(key) for key in keys) if isinstance(keys, list) else [],
            "recorded_sha256": exclusion.get("recorded_sha256"),
        })
    return sorted(rows, key=lambda row: json.dumps(row, sort_keys=True, default=str))


def verify_exclusion_binding(
    exclusions: Sequence[Mapping[str, Any]], outcome: Mapping[str, Any],
) -> CodeBinding:
    """Check that a receipt ran under the key exclusions declared now (#2201, #2215).

    One rule: the declaration recorded in the receipt must equal the current one.
    Adding, removing, narrowing or widening an exclusion, re-pinning it, or declaring
    an output twice all make the receipt STALE (#2218, #2219). A receipt written before
    the runner recorded declarations counts as having run under none, so it stays
    valid only for an activity that declares none.
    """
    if exclusion_declaration(exclusions) != exclusion_declaration(
            outcome.get("key_exclusions") or []):
        return CodeBinding("STALE", "the key exclusions declared now differ from those "
                                    "the replay ran under")
    return CodeBinding("MATCH")

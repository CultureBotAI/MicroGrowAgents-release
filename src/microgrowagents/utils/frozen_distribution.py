"""Install selected frozen artifacts without replacing local bytes (#984)."""

from __future__ import annotations

from contextlib import ExitStack
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
from typing import BinaryIO, Callable, NamedTuple
from uuid import uuid4

from microgrowagents.utils.distribution_availability import load_frozen_availability


MANIFEST = Path("provenance/frozen_distribution/manifest.json")
PRIMARY_MANIFEST = Path("provenance/frozen_distribution/round2_primary_manifest.json")
REDACTED_MANIFEST = Path("provenance/frozen_distribution/redacted_manifest.json")
NOTICES = Path("provenance/frozen_distribution/notices.json")
MATCHED_CULTURE_MANIFEST = Path("provenance/replay_inputs/matched_culture_pareto.json")
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_MAX_BYTES = 64 * 1024 * 1024


class MemberSpec(NamedTuple):
    """Trusted content identity from a tracked distribution contract."""

    sha256: str
    size_bytes: int


def _relative(name: object) -> PurePosixPath:
    if not isinstance(name, str):
        raise ValueError("Frozen member paths must be strings")
    path = PurePosixPath(name)
    if (path.is_absolute() or not path.parts or path.parts[0] not in {"data", "outputs"}
            or len(path.parts) < 2 or ".." in path.parts or str(path) != name):
        raise ValueError(f"Unsafe frozen member path: {name}")
    return path


def _spec(value: object) -> MemberSpec:
    if not isinstance(value, dict):
        raise ValueError("Expected a frozen content identity mapping")
    digest, size = value.get("sha256"), value.get("size_bytes")
    if (not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None
            or type(size) is not int or not 0 <= size <= _MAX_BYTES):
        raise ValueError("Invalid frozen content hash or size")
    return MemberSpec(digest, size)


def _contract(root: Path) -> tuple[MemberSpec, dict[str, MemberSpec]]:
    metadata = json.loads((root / MANIFEST).read_text())
    baseline = json.loads((root / "frozen_baseline.json").read_text())
    if (not isinstance(metadata, dict) or metadata.get("schema_version") != 1
            or not isinstance(metadata.get("members"), list)
            or not isinstance(baseline, dict) or not isinstance(baseline.get("entities"), dict)):
        raise ValueError("Invalid frozen distribution metadata")
    archive_spec = _spec(metadata.get("archive"))
    members: dict[str, MemberSpec] = {}
    selected: set[str] = set()
    for item in metadata["members"]:
        if not isinstance(item, dict) or not isinstance(item.get("entity_id"), str):
            raise ValueError("Frozen selection must name entity IDs")
        entity_id = item["entity_id"]
        entity = baseline["entities"].get(entity_id)
        if entity_id in selected or not isinstance(entity, dict):
            raise ValueError("Duplicate or unknown frozen entity selection")
        selected.add(entity_id)
        path = str(_relative(entity.get("path")))
        identity = _spec({"sha256": entity.get("sha256"), "size_bytes": item.get("size_bytes")})
        if path in members:
            raise ValueError("Duplicate frozen member path")
        members[path] = identity
    _validate_selection(members)
    return archive_spec, members


def _validate_selection(members: dict[str, MemberSpec]) -> None:
    if not members or sum(s.size_bytes for s in members.values()) > _MAX_BYTES:
        raise ValueError("Empty or oversized frozen selection")
    paths = [PurePosixPath(p) for p in members]
    if any(parent in paths for path in paths for parent in path.parents):
        raise ValueError("Frozen file paths cannot also be parent directories")


def _distribution_metadata(root: Path, path: Path) -> dict:
    metadata = json.loads((root / path).read_text())
    if (not isinstance(metadata, dict) or metadata.get("schema_version") != 1
            or not isinstance(metadata.get("members"), list)):
        raise ValueError("Invalid frozen distribution selection")
    return metadata


def primary_contract(root: Path) -> tuple[MemberSpec, dict[str, MemberSpec]]:
    """Resolve selected public sidecars from the unchanged primary-data manifest."""
    metadata = _distribution_metadata(root, PRIMARY_MANIFEST)
    manifest = json.loads((root / "round2_primary_data_manifest.json").read_text())
    if not isinstance(manifest, dict) or not isinstance(manifest.get("checksums"), dict):
        raise ValueError("Invalid authoritative primary-data manifest")
    private = load_frozen_availability(root)
    members: dict[str, MemberSpec] = {}
    for selected in metadata["members"]:
        path = str(_relative(selected))
        if path in members or path in private or path not in manifest["checksums"]:
            raise ValueError("Duplicate, private or unknown primary member selection")
        members[path] = _spec(manifest["checksums"][path])
    _validate_selection(members)
    return _spec(metadata.get("archive")), members


def redacted_contract(root: Path) -> tuple[MemberSpec, dict[str, MemberSpec]]:
    """Require every public view and derivation record in the separate policy."""
    metadata = _distribution_metadata(root, REDACTED_MANIFEST)
    policy = load_frozen_availability(root)
    hashes: dict[str, str] = {}
    for entry in policy.values():
        view = entry["derivative"]
        hashes[view["path"]] = view["sha256"]
        hashes[view["record_path"]] = view["record_sha256"]
    members: dict[str, MemberSpec] = {}
    for selected in metadata["members"]:
        if not isinstance(selected, dict):
            raise ValueError("Expected a separately pinned view selection")
        path = str(_relative(selected.get("path")))
        if path in members or path not in hashes:
            raise ValueError("Duplicate or unknown public view selection")
        members[path] = _spec({"sha256": hashes[path], "size_bytes": selected.get("size_bytes")})
    if members.keys() != hashes.keys():
        raise ValueError("Public selection must include every derivative and record")
    _validate_selection(members)
    return _spec(metadata.get("archive")), members


def matched_culture_contract(root: Path) -> tuple[MemberSpec, dict[str, MemberSpec]]:
    """Resolve separately pinned replay inputs and public modality views (#1138)."""
    return _matched_culture_selection(_distribution_metadata(root, MATCHED_CULTURE_MANIFEST))


def _matched_culture_selection(metadata: object) -> tuple[MemberSpec, dict[str, MemberSpec]]:
    if (not isinstance(metadata, dict) or metadata.get("schema_version") != 1
            or not isinstance(metadata.get("members"), list)):
        raise ValueError("Invalid matched-culture distribution selection")
    archive = metadata.get("archive")
    if not isinstance(archive, dict) or archive.get("local_name") != "matched_culture_replay_inputs.tar.gz":
        raise ValueError("Invalid matched-culture replay archive name")
    required = {
        "outputs/round2_mc_pareto_samewell/mc_pareto_membership.tsv",
        "outputs/replay_inputs/matched_culture/NOTICE.md",
        "outputs/replay_inputs/matched_culture/DERIVATION.json",
    }
    for suffix in ("asezuran_samewell_od600", "asezuran"):
        stem = f"v10_maxprooptblock_long__round2_results_{suffix}"
        directory = f"outputs/plate_designs_{stem}_experimental_analysis_absolute"
        required.add(f"{directory}/{stem}_replicate_statistics_absolute.tsv")
        required.add(f"{directory}/measurement_modality.redacted.yaml")
    members: dict[str, MemberSpec] = {}
    for selected in metadata["members"]:
        if not isinstance(selected, dict):
            raise ValueError("Expected a matched-culture member mapping")
        path = str(_relative(selected.get("path")))
        if path in members or path not in required:
            raise ValueError("Duplicate or unexpected matched-culture member")
        members[path] = _spec(selected)
    if set(members) != required:
        raise ValueError("Matched-culture selection must include all inputs, sidecars and notices")
    _validate_selection(members)
    return _spec(archive), members


def read_modality_sidecar(directory: Path, *, root: Path | None = None) -> str | None:
    """Read the original declaration, or an explicitly pinned separate public view.

    Existing originals always take precedence and retain their parser semantics.
    Symlinks are refused. Only the two replay directories directly under outputs
    may use a public view, and its identity and schema must be valid before any
    reporting consumer can treat it as a declaration. No original is rewritten.
    """
    original = directory / "measurement_modality.yaml"
    if os.path.lexists(original):
        if original.is_symlink():
            raise FileExistsError("Refusing a symlink modality declaration")
        try:
            descriptor = os.open(original, _FILE_FLAGS)
        except OSError as error:
            if error.errno == errno.ELOOP:
                raise FileExistsError("Refusing a symlink modality declaration") from error
            raise
        with os.fdopen(descriptor, "r") as stream:
            attributes = os.fstat(stream.fileno())
            if not stat.S_ISREG(attributes.st_mode):
                raise ValueError("Modality declaration must be a regular file")
            text = stream.read()
            current = original.lstat()
            if not stat.S_ISREG(current.st_mode) or not _same_inode(attributes, current):
                raise FileExistsError("Original modality declaration changed during reading")
            return text
    derivative = directory / "measurement_modality.redacted.yaml"
    if not os.path.lexists(derivative):
        return None
    directory = directory.absolute()
    root = root.absolute() if root is not None else directory.parent.parent
    if directory.parent != root / "outputs":
        raise ValueError("Public modality views require a declared replay directory")
    with ExitStack() as handles:
        root_fd = _open_directory(root)
        handles.callback(os.close, root_fd)
        metadata = json.loads(_tracked_notice_bytes(
            root, root_fd, PurePosixPath(MATCHED_CULTURE_MANIFEST), handles,
        ))
        _, members = _matched_culture_selection(metadata)
        relative = PurePosixPath((directory / derivative.name).relative_to(root).as_posix())
        pin = members.get(str(relative))
        if pin is None:
            raise ValueError("Public modality view is not selected by the replay contract")
        text = _tracked_notice_bytes(root, root_fd, relative, handles, pin).decode("utf-8")
        if os.path.lexists(original):
            raise FileExistsError("Original modality declaration appeared during public-view verification")
    # Validate public metadata before the legacy reporting helpers' parse catches.
    import math
    import yaml
    from microgrowagents.provenance.modality import load_registry

    doc = yaml.safe_load(text)
    if (not isinstance(doc, dict) or not isinstance(doc.get("modality_id"), str)
            or not isinstance(doc.get("column_prefix_after_postprocess"), str)
            or re.fullmatch(r"(?:Abs\d+|Nd_uM|OD600)", doc["column_prefix_after_postprocess"]) is None
            or "wavelength_nm" not in doc):
        raise ValueError("Invalid public modality declaration schema")
    nm = doc["wavelength_nm"]
    if nm is not None and (type(nm) not in (int, float) or not math.isfinite(nm) or nm <= 0):
        raise ValueError("Invalid public modality wavelength")
    try:
        load_registry().get(doc["modality_id"])
    except KeyError as error:
        raise ValueError("Unknown public modality identifier") from error
    return text


def _digest(stream: BinaryIO) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def _payload(archive: Path, identity: MemberSpec, expected: dict[str, MemberSpec]) -> dict[str, bytes]:
    try:
        descriptor = os.open(archive, _FILE_FLAGS)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise FileExistsError("Refusing a symlink archive") from error
        raise
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if (not stat.S_ISREG(attributes.st_mode) or attributes.st_size != identity.size_bytes
                or _digest(source) != identity.sha256):
            raise ValueError("Frozen archive hash or size mismatch")
        source.seek(0)
        payload: dict[str, bytes] = {}
        with tarfile.open(fileobj=source, mode="r:gz") as stream:
            for member in stream:
                name = str(_relative(member.name))
                if name not in expected or name in payload:
                    raise ValueError(f"Unexpected or duplicate frozen member: {name}")
                pin = expected[name]
                if not member.isfile() or member.sparse is not None or member.size != pin.size_bytes:
                    raise ValueError(f"Invalid frozen member type or size: {name}")
                extracted = stream.extractfile(member)
                if extracted is None:
                    raise ValueError(f"Unreadable frozen member: {name}")
                with extracted:
                    content = extracted.read(pin.size_bytes + 1)
                if len(content) != pin.size_bytes or hashlib.sha256(content).hexdigest() != pin.sha256:
                    raise ValueError(f"Frozen member hash mismatch: {name}")
                payload[name] = content
        if set(payload) != set(expected):
            raise ValueError("Frozen archive is missing selected members")
    return payload


def _directory(root: int, relative: PurePosixPath, handles: ExitStack, *, create: bool) -> int:
    current = root
    for component in relative.parts:
        try:
            child = os.open(component, _DIRECTORY_FLAGS, dir_fd=current)
        except FileNotFoundError:
            if not create:
                raise
            try:
                os.mkdir(component, dir_fd=current)
            except FileExistsError:
                pass
            child = _open_directory(component, current)
        except OSError as error:
            if error.errno in {errno.ELOOP, errno.ENOTDIR}:
                raise FileExistsError("Refusing a symlink or changed output parent") from error
            raise
        handles.callback(os.close, child)
        current = child
    return current


def _open_directory(path: str | Path, parent: int | None = None) -> int:
    try:
        return os.open(path, _DIRECTORY_FLAGS, dir_fd=parent)
    except OSError as error:
        if error.errno in {errno.ELOOP, errno.ENOTDIR}:
            raise FileExistsError("Refusing a symlink or changed output directory") from error
        raise


def _existing(parent: int, name: str, pin: MemberSpec) -> os.stat_result | None:
    try:
        descriptor = os.open(name, _FILE_FLAGS, dir_fd=parent)
    except FileNotFoundError:
        return None
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise FileExistsError("Refusing a symlink output") from error
        raise
    with os.fdopen(descriptor, "rb") as stream:
        attributes = os.fstat(descriptor)
        if (not stat.S_ISREG(attributes.st_mode) or attributes.st_size != pin.size_bytes
                or _digest(stream) != pin.sha256):
            raise FileExistsError(f"Refusing differing existing frozen artifact: {name}")
        current = os.fstat(descriptor)
        try:
            canonical = os.stat(name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError as error:
            raise FileExistsError("Frozen target changed while being verified") from error
        if (not _same_inode(attributes, current) or not _same_inode(attributes, canonical)
                or not stat.S_ISREG(canonical.st_mode)
                or any((s.st_size, s.st_mtime_ns, s.st_ctime_ns) !=
                       (attributes.st_size, attributes.st_mtime_ns, attributes.st_ctime_ns)
                       for s in (current, canonical))):
            raise FileExistsError("Frozen target changed while being verified")
        return attributes


def _same_inode(first: os.stat_result, second: os.stat_result) -> bool:
    return (first.st_dev, first.st_ino) == (second.st_dev, second.st_ino)


def _canonical_parent(root: Path, relative: PurePosixPath, expected: int, root_fd: int) -> None:
    with ExitStack() as handles:
        current = _open_directory(root)
        handles.callback(os.close, current)
        if not _same_inode(os.fstat(current), os.fstat(root_fd)):
            raise FileExistsError("Frozen installation root changed")
        current = _directory(current, relative, handles, create=False)
        if not _same_inode(os.fstat(current), os.fstat(expected)):
            raise FileExistsError("Frozen output parent changed during installation")


def _tracked_notice_bytes(root: Path, root_fd: int, relative: PurePosixPath,
                          handles: ExitStack, pin: MemberSpec | None = None) -> bytes:
    """Read bounded regular tracked bytes through unchanged, non-symlink parents."""
    directory = _directory(root_fd, relative.parent, handles, create=False)
    try:
        descriptor = os.open(relative.name, _FILE_FLAGS, dir_fd=directory)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise FileExistsError("Refusing a symlink notice source") from error
        raise
    with os.fdopen(descriptor, "rb") as stream:
        attributes = os.fstat(stream.fileno())
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_size > _MAX_BYTES:
            raise ValueError("Notice source must be a bounded regular file")
        data = stream.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES:
            raise ValueError("Notice source exceeds the bounded byte limit")
        identity = pin or MemberSpec(hashlib.sha256(data).hexdigest(), len(data))
        if len(data) != identity.size_bytes or hashlib.sha256(data).hexdigest() != identity.sha256:
            raise ValueError("Notice source differs from its tracked content identity")
        observed = _existing(directory, relative.name, identity)
        if observed is None or not _same_inode(observed, attributes):
            raise FileExistsError("Notice source changed during verification")
        _canonical_parent(root, relative.parent, directory, root_fd)
        return data


def _notice_payload(root: Path, root_fd: int, expected: dict[str, MemberSpec],
                    handles: ExitStack) -> tuple[dict[str, MemberSpec], dict[str, bytes]]:
    """Select pinned warnings only for directories carried by this frozen bundle."""
    metadata = json.loads(_tracked_notice_bytes(root, root_fd, PurePosixPath(NOTICES), handles))
    if (not isinstance(metadata, dict) or metadata.get("schema_version") != 1
            or not isinstance(metadata.get("notices"), list)):
        raise ValueError("Invalid frozen notice metadata")
    pins: dict[str, MemberSpec] = {}
    payload: dict[str, bytes] = {}
    seen: set[str] = set()
    for item in metadata["notices"]:
        if not isinstance(item, dict):
            raise ValueError("Expected a frozen notice mapping")
        destination = _relative(item.get("path"))
        if (destination.parts[0] != "outputs"
                or destination.name not in {"RETRACTED_PAIRING.md", "RETIRED.md"}
                or str(destination) in seen or str(destination) in expected):
            raise ValueError("Duplicate or invalid frozen notice destination")
        seen.add(str(destination))
        source_name = item.get("source_path")
        if not isinstance(source_name, str):
            raise ValueError("Notice source path must be a string")
        source = PurePosixPath(source_name)
        if (source.is_absolute() or ".." in source.parts or str(source) != source_name
                or source.parts[:3] != ("provenance", "frozen_distribution", "notices")
                or len(source.parts) < 4 or source.suffix != ".md"):
            raise ValueError("Unsafe tracked notice source path")
        pin = _spec(item)
        if not any(destination.parent in PurePosixPath(name).parents for name in expected):
            continue
        payload[str(destination)] = _tracked_notice_bytes(root, root_fd, source, handles, pin)
        pins[str(destination)] = pin
    return pins, payload


def install_frozen_bundle(archive: Path, root: Path) -> int:
    """Validate the whole selected bundle and exclusively publish missing artifacts.

    Existing matching bytes are retained. Differing files, symlinks and changed
    parents are refused. A late failure retains already published files and newly
    created directories. Retry safely resumes; no published file is ever unlinked.
    Verification checks identity and parent paths after hashing, establishing an
    observation boundary rather than a filesystem lock against later changes.
    Pickled artifacts are copied as opaque bytes and are never deserialized.

    Associated tracked warnings are preflighted with all targets and published
    first, so an interrupted install cannot expose new artifacts without them.
    """
    return _install_bundle(archive, root, _contract, include_notices=True)


def install_primary_sidecars(archive: Path, root: Path) -> int:
    """Install selected primary-data sidecars without replacing local artifacts."""
    return _install_bundle(archive, root, primary_contract)


def install_redacted_views(archive: Path, root: Path) -> int:
    """Install separate privacy views; never write to an original's frozen path."""
    return _install_bundle(archive, root, redacted_contract)


def install_matched_culture_inputs(archive: Path, root: Path) -> int:
    """Install retained replay inputs through the existing exclusive publication guard."""
    return _install_bundle(archive, root, matched_culture_contract)


def _install_bundle(archive: Path, root: Path,
                    contract: Callable[[Path], tuple[MemberSpec, dict[str, MemberSpec]]],
                    *, include_notices: bool = False) -> int:
    with ExitStack() as handles:
        root_fd = _open_directory(root)
        handles.callback(os.close, root_fd)
        archive_pin, expected = contract(root)
        payload = _payload(archive, archive_pin, expected)
        if include_notices:
            notice_pins, notice_payload = _notice_payload(root, root_fd, expected, handles)
            expected = {**notice_pins, **expected}
            payload = {**notice_payload, **payload}
            _validate_selection(expected)
        missing: list[str] = []
        for name, pin in expected.items():
            relative = PurePosixPath(name)
            try:
                directory = _directory(root_fd, relative.parent, handles, create=False)
                exists = _existing(directory, relative.name, pin) is not None
            except FileNotFoundError:
                exists = False
            if not exists:
                missing.append(name)
        installed = 0
        for name in missing:
            relative = PurePosixPath(name)
            directory = _directory(root_fd, relative.parent, handles, create=True)
            _canonical_parent(root, relative.parent, directory, root_fd)
            temporary = ".frozen-" + uuid4().hex
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                                 0o644, dir_fd=directory)
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(payload[name])
                    attributes = os.fstat(stream.fileno())
                os.link(temporary, relative.name, src_dir_fd=directory,
                        dst_dir_fd=directory, follow_symlinks=False)
                installed += 1
                final = _existing(directory, relative.name, expected[name])
                if final is None or not _same_inode(final, attributes):
                    raise FileExistsError("Frozen target changed during installation")
                _canonical_parent(root, relative.parent, directory, root_fd)
            finally:
                os.unlink(temporary, dir_fd=directory)
        for name, pin in expected.items():
            relative = PurePosixPath(name)
            directory = _directory(root_fd, relative.parent, handles, create=False)
            if _existing(directory, relative.name, pin) is None:
                raise FileExistsError("Frozen target disappeared during installation")
            _canonical_parent(root, relative.parent, directory, root_fd)
        return installed

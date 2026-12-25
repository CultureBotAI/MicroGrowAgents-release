"""Recover pinned Flang bottle/runtime evidence for #1457 (2026-10-19).

Inputs: retained Homebrew bottle, selected SciPy wheel and committed evidence.
Outputs: new raw inspection directory and optional portable provenance packet.
Reads archive bytes only: no download, installation, build or candidate execution.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from typing import Any


Json = dict[str, Any]
BOTTLE_SHA = "db8f5bba7c53468f87e62998bb8c7f7983d54ce918923d9f26df1b0555a705b1"
BOTTLE_URL = f"https://ghcr.io/v2/homebrew/core/flang/blobs/sha256:{BOTTLE_SHA}"
WHEEL = "scipy-1.16.3+mga.flang1-cp313-cp313-macosx_26_0_arm64.whl"
WHEEL_SHA = "b6ad6cc2eb76041f5b080f3b5e0f67f22e40016439db02e29741cb2a162466cd"
LEDGER = "provenance/license_audit/20261019/incorporation/scipy-macos.json"
LEDGER_SHA = "9a155356c899ddceac03eb03c675c584dd7b2d5ce2f56a810940c0a63b920395"
PACKAGE_NOTICE = "flang/23.1.3/LICENSE.TXT"
FORMULA = "flang/23.1.3/.brew/flang.rb"
PACKAGE_RUNTIME = "flang/23.1.3/lib/clang/23/lib/darwin/libflang_rt.runtime.dylib"
PACKAGE_STATIC = "flang/23.1.3/lib/clang/23/lib/darwin/libflang_rt.runtime.a"
WHEEL_RUNTIME = "scipy/.dylibs/libflang_rt.runtime.dylib"
WHEEL_NOTICE = "scipy-1.16.3+mga.flang1.dist-info/licenses/LLVM-Flang-LICENSE.TXT"
RUNTIME_SHA = "381b0819d71c5f5daa61c8b923d4f8a30f06e5544735ad5246791ae99fe2fb86"
NOTICE_SHA = "8d85c1057d742e597985c7d4e6320b015a9139385cff4cbae06ffc0ebe89afee"
SOURCE_URL = "https://github.com/llvm/llvm-project/releases/download/llvmorg-23.1.3/llvm-project-23.1.3.src.tar.xz"
SOURCE_SHA = "c44186a7762ed28954be72e5ff6df9808e0779d4f1bf014ecc4e7e211d31ee34"
DEPENDENCIES = {
    "assemble_notice_collection_1462.py": "6f9faf4c1773162626a2da4411bb06aa3f37268efaaebe6626f4764748b65279",
    "recover_macos_sklearn_publisher_20261019.py": "988d19f2262aa75b311b1ef10670d1f7147aa8e04221a6e197dcabda8bcf14be",
}
COMPILER_PACKAGES: dict[str, Json] = {
    "llvm": {
        "version": "23.1.3_1", "sha256": "569a3ec02072ac72fe0709bb596485256da6f2337ee0141de47222866b5952f8",
        "formula": "llvm/23.1.3_1/.brew/llvm.rb",
        "formula_sha256": "da9beb4b94e63849b24112f01c2608e87d163436d9e183124effaf41cd1bd59a",
        "notice": "llvm/23.1.3_1/LICENSE.TXT", "notice_sha256": NOTICE_SHA,
        "source_url": SOURCE_URL, "source_sha256": SOURCE_SHA,
        "additional_declared_patch": "Patches/llvm/pull-111397.diff",
    },
    "z3": {
        "version": "5.1.0", "sha256": "5968f6ca3a4c4f2b12e4711b9ca7556fa65a82937f1af7a2a210456ab754adb7",
        "formula": "z3/5.1.0/.brew/z3.rb",
        "formula_sha256": "413111fa74c8c0c659ff926545db19103ca62d18717f2f5fbb3f74a5091e00c0",
        "notice": "z3/5.1.0/LICENSE.txt",
        "notice_sha256": "e617cad2ab9347e3129c2b171e87909332174e17961c5c3412d0799469111337",
        "source_url": "https://github.com/Z3Prover/z3/archive/refs/tags/z3-5.1.0.tar.gz",
        "source_sha256": "c433e1add0431c5edf1644bd9951c40588024d2d288f0e4215e5fcb6e3b4277d",
    },
}


def sha(raw: bytes) -> str:
    """Return SHA256 of exact bytes."""
    return hashlib.sha256(raw).hexdigest()


def load_helper(name: str) -> Any:
    """Import only the independently reviewed ordinary evidence helper."""
    path = Path(__file__).with_name(name)
    if sha(path.read_bytes()) != DEPENDENCIES[name]:
        raise ValueError(f"reviewed helper hash changed: {name}")
    spec = importlib.util.spec_from_file_location(f"flang_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"helper cannot be loaded: {name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_selected(path: Path, kind: str, member: str) -> bytes:
    """Reuse bounded archive selection; never resolve archive or host symlinks."""
    collector = load_helper("assemble_notice_collection_1462.py")
    collector.safe_path(path)
    collector.relative(member)
    if kind not in {"tar", "zip"}:
        raise ValueError("unsupported archive kind")
    return bytes(collector.read_member(path, {"kind": kind}, {"member": member}))


def source_declaration(formula: bytes) -> Json:
    """Record the bottle's literal stable-source declaration without evaluating Ruby."""
    text = formula.decode("utf-8")
    matches = re.findall(r'stable do\s+url "([^"\n]+)"\s+sha256 "([0-9a-f]{64})"', text)
    if matches != [(SOURCE_URL, SOURCE_SHA)]:
        raise ValueError("formula source declaration differs from pinned release")
    flags = re.findall(r"-D(?:FLANG_RT_ENABLE_SHARED|FLANG_RT_ENABLE_STATIC|FLANG_RT_INCLUDE_TESTS|LLVM_ENABLE_RUNTIMES)=[^\s\]]+", text)
    return {"url": SOURCE_URL, "sha256": SOURCE_SHA,
            "formula_member": FORMULA, "formula_sha256": sha(formula),
            "literal_runtime_flags": flags,
            "status": "formula declaration; historical source consumption unverified",
            "source_archive_retrieved": False, "ruby_evaluated": False}


def compare_runtime(before: bytes, after: bytes) -> Json:
    """Compare bound ARM64 bytes with positive coverage and nonoverlapping metadata."""
    macho = load_helper("recover_macos_sklearn_publisher_20261019.py")
    for raw in (before, after):
        layout = macho.macho_layout(raw)
        sections = [row for row in layout["sections"] if row["file_backed"] and row["size"] > 0]
        if not sections:
            raise ValueError("no nonempty file-backed Mach-O sections")
        excluded = [(0, layout["load_command_region_end"])]
        excluded.extend((row["offset"], row["offset"] + row["size"]) for row in layout["code_signatures"])
        seen: list[tuple[int, int]] = []
        for row in sections:
            start, end = row["offset"], row["offset"] + row["size"]
            if any(start < upper and lower < end for lower, upper in excluded + seen):
                raise ValueError("Mach-O section overlap with metadata or another section")
            seen.append((start, end))
    result: Json = macho.compare_macho(before, after)
    result["comparison_kind"] = "bounded passive section and offset comparison; no relocation applied"
    result["historical_compilation_proven"] = False
    return result


def _new_destination(path: Path) -> None:
    collector = load_helper("assemble_notice_collection_1462.py")
    collector.safe_path(path)
    if path.exists():
        raise FileExistsError(path)


def _json(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def _write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(payload)


def compiler_records(paths: dict[str, Path], acquisition_rows: list[Json]) -> tuple[list[Json], dict[str, bytes]]:
    """Bind selected host-dependency formulas/notices without asserting target linkage."""
    if set(paths) != set(COMPILER_PACKAGES):
        raise ValueError("compiler acquisition scope must match both selected packages")
    collector = load_helper("assemble_notice_collection_1462.py")
    records: list[Json] = []
    materials: dict[str, bytes] = {}
    for name, pin in COMPILER_PACKAGES.items():
        before = collector.file_digest(paths[name])
        if before != pin["sha256"]:
            raise ValueError(f"compiler package pin mismatch: {name}")
        rows = [row for row in acquisition_rows if row.get("name") == name]
        if len(rows) != 1 or rows[0]["sha256"] != pin["sha256"] or rows[0]["version"] != pin["version"]:
            raise ValueError(f"compiler acquisition record differs from fixed pin: {name}")
        selected = {}
        for kind, filename in (("formula", "formula.rb"), ("notice", "NOTICE.txt")):
            raw = read_selected(paths[name], "tar", pin[kind])
            if sha(raw) != pin[f"{kind}_sha256"]:
                raise ValueError(f"compiler selected member pin mismatch: {name}/{kind}")
            destination = f"compiler-dependencies/{name}/{filename}"
            materials[destination] = raw
            selected[kind] = {"member": pin[kind], "sha256": sha(raw), "bytes": len(raw), "output": destination}
        formula = materials[f"compiler-dependencies/{name}/formula.rb"].decode("utf-8")
        declaration = None
        if "source_url" in pin:
            if f'url "{pin["source_url"]}"' not in formula or f'sha256 "{pin["source_sha256"]}"' not in formula:
                raise ValueError(f"compiler formula source declaration missing: {name}")
            declaration = {"url": pin["source_url"], "sha256": pin["source_sha256"],
                           "status": "literal formula declaration, not historical source consumption",
                           "additional_declared_patch": pin.get("additional_declared_patch"),
                           "source_and_patch_retrieved": False}
            if pin.get("additional_declared_patch") and pin["additional_declared_patch"] not in formula:
                raise ValueError(f"compiler formula patch declaration missing: {name}")
        after = collector.file_digest(paths[name])
        if before != after:
            raise ValueError(f"compiler archive changed during reading: {name}")
        records.append({"name": name, "version": pin["version"], "package_sha256": before,
                        "package_bytes": paths[name].stat().st_size, "recorded_url": rows[0]["url"],
                        "members": selected, "source_declaration": declaration,
                        "role": "compiler-dependency acquisition evidence; target incorporation unverified",
                        "selected_scipy_c_cxx_compiler": False, "all_inputs_unchanged": True})
    return records, materials


def inspect(repo: Path, bottle: Path, wheel: Path, output: Path, packet: Path | None,
            *, canary: bool = False, compiler_bottles: dict[str, Path] | None = None) -> Json:
    """Verify fixed inputs before selecting bytes, then write only new destinations."""
    _new_destination(output)
    if packet is not None:
        _new_destination(packet)
        if canary or output.resolve().is_relative_to(packet.resolve()) or packet.resolve().is_relative_to(output.resolve()):
            raise ValueError("packet requires a full inspection and separate output directory")
    collector = load_helper("assemble_notice_collection_1462.py")
    paths = {"bottle": bottle, "wheel": wheel, "ledger": repo / LEDGER}
    expected = {"bottle": BOTTLE_SHA, "wheel": WHEEL_SHA, "ledger": LEDGER_SHA}
    if compiler_bottles is not None:
        if canary or set(compiler_bottles) != set(COMPILER_PACKAGES):
            raise ValueError("compiler batch requires full, exact selected scope")
        paths.update({f"compiler-{name}": path for name, path in compiler_bottles.items()})
        expected.update({f"compiler-{name}": pin["sha256"] for name, pin in COMPILER_PACKAGES.items()})
    helper_before = sha(Path(__file__).read_bytes())
    observed = {name: collector.file_digest(path) for name, path in paths.items()}
    if observed != expected:
        raise ValueError("input hash differs from independent pin")
    ledger = json.loads(paths["ledger"].read_bytes())
    component = ledger["compiler_runtime_components"][0]
    if (component["member"] != WHEEL_RUNTIME or component["sha256"] != RUNTIME_SHA
            or component["notice"]["member"] != WHEEL_NOTICE or component["notice"]["sha256"] != NOTICE_SHA
            or component["compiler_acquisition_receipt"]["sha256"] != BOTTLE_SHA
            or component["compiler_acquisition_receipt"]["url"] != BOTTLE_URL
            or ledger["historical_build_provenance"]["scipy-wheel-provenance.json"]["sha256"] != WHEEL_SHA):
        raise ValueError("ledger's selected component binding differs from fixed scope")
    package_names = [PACKAGE_NOTICE] if canary else [PACKAGE_NOTICE, FORMULA, PACKAGE_RUNTIME, PACKAGE_STATIC]
    package = {member: read_selected(bottle, "tar", member) for member in package_names}
    wheel_names = [WHEEL_NOTICE] if canary else [WHEEL_NOTICE, WHEEL_RUNTIME]
    wheel_members = {member: read_selected(wheel, "zip", member) for member in wheel_names}
    if sha(wheel_members[WHEEL_NOTICE]) != NOTICE_SHA:
        raise ValueError("wheel notice differs from pinned member")
    comparison = None
    declaration = None
    if not canary:
        if sha(wheel_members[WHEEL_RUNTIME]) != RUNTIME_SHA:
            raise ValueError("wheel runtime differs from pinned member")
        if not package[PACKAGE_STATIC].startswith(b"!<arch>\n"):
            raise ValueError("selected static runtime is not an ordinary archive")
        declaration = source_declaration(package[FORMULA])
        comparison = compare_runtime(package[PACKAGE_RUNTIME], wheel_members[WHEEL_RUNTIME])
    compiler_dependencies: list[Json] = []
    compiler_materials: dict[str, bytes] = {}
    if compiler_bottles is not None:
        if canary:
            raise ValueError("notice canary must not include compiler dependency batch")
        compiler_dependencies, compiler_materials = compiler_records(
            compiler_bottles, ledger["historical_build_provenance"]["compiler-provenance.json"])
    after = {name: collector.file_digest(path) for name, path in paths.items()}
    if observed != after:
        raise ValueError("input changed during inspection")
    for name in DEPENDENCIES:
        load_helper(name)
    if sha(Path(__file__).read_bytes()) != helper_before:
        raise ValueError("inspection helper changed during reading")
    result: Json = {
        "schema": "mga-flang-package-lineage-v1", "date": "2026-10-19", "issue": 1457,
        "mode": "notice-canary" if canary else "selected-package-runtime-inspection",
        "helper_sha256": helper_before, "helper_dependencies": DEPENDENCIES,
        "input_hashes_before": observed, "input_hashes_after": after, "all_inputs_unchanged": True,
        "source_record": {"path": LEDGER, "sha256": LEDGER_SHA,
                          "field": "compiler_runtime_components[0] and historical_build_provenance"},
        "bottle": {"sha256": BOTTLE_SHA, "bytes": bottle.stat().st_size, "recorded_url": BOTTLE_URL},
        "wheel": {"filename": WHEEL, "sha256": WHEEL_SHA, "bytes": wheel.stat().st_size,
                  "profile": "macos-arm64-cp313; retained wheel requires macOS >=26"},
        "package_members": [{"member": member, "sha256": sha(raw), "bytes": len(raw)} for member, raw in package.items()],
        "wheel_members": [{"member": member, "sha256": sha(raw), "bytes": len(raw)} for member, raw in wheel_members.items()],
        "notice_byte_identical": package[PACKAGE_NOTICE] == wheel_members[WHEEL_NOTICE],
        "source_declaration": declaration, "runtime_comparison": comparison,
        "compiler_dependencies": compiler_dependencies,
        "scipy_c_cxx_attribution": "Original Apple clang21/ld64 record retained; LLVM23 acquisition is not SciPy C/C++ compiler selection.",
        "candidate_executed": False, "installed": False, "rebuilt": False, "network_used": False,
        "historical_build_inputs_complete": False, "legal_clearance": False,
        "limits": [
            "The bottle equals the historical acquisition pin; this is not independent publisher-signature authentication.",
            "The formula declares a source archive and runtime flags; exact historical source consumption and build execution are not established.",
            "Runtime whole-byte and section differences are preserved; no bytes are patched or normalized by this inspection.",
            "Matching sections do not prove source-to-object closure, every runtime contribution or historical compilation.",
            "The bottle's static runtime is inventoried, not asserted shipped or linked into the selected SciPy wheel.",
            "This later supplement narrows the earlier runtime-recovery limitation without rewriting its original ledger or receipts.",
        ],
    }
    portable = {"LICENSE.TXT": package[PACKAGE_NOTICE], "wheel-LLVM-Flang-LICENSE.TXT": wheel_members[WHEEL_NOTICE],
                "receipt.json": _json(result)}
    portable.update(compiler_materials)
    if not canary:
        portable["flang.rb"] = package[FORMULA]
        portable["runtime-comparison.json"] = _json(comparison)
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in portable.items():
        _write(output / name, raw)
    for name, raw in package.items():
        _write(output / "selected-package-members" / name, raw)
    for name, raw in wheel_members.items():
        _write(output / "selected-wheel-members" / name, raw)
    if packet is not None:
        packet.mkdir(parents=True, exist_ok=False)
        for name, raw in portable.items():
            _write(packet / name, raw)
    return result


def verify_packet(packet: Path, reviewed_receipt_sha: str) -> Json:
    """Recheck an explicitly reviewed receipt/material set without reopening archives."""
    collector = load_helper("assemble_notice_collection_1462.py")
    collector.safe_path(packet)
    collector.safe_path(packet / "receipt.json")
    raw = (packet / "receipt.json").read_bytes()
    if not re.fullmatch("[0-9a-f]{64}", reviewed_receipt_sha) or sha(raw) != reviewed_receipt_sha:
        raise ValueError("reviewed receipt hash mismatch")
    record = json.loads(raw)
    if (record["schema"] != "mga-flang-package-lineage-v1" or record["mode"] != "selected-package-runtime-inspection"
            or record["historical_build_inputs_complete"] is not False or record["legal_clearance"] is not False
            or record["candidate_executed"] is not False or record["all_inputs_unchanged"] is not True):
        raise ValueError("packet scope or evidence limits changed")
    if record["helper_sha256"] != sha(Path(__file__).read_bytes()) or record["helper_dependencies"] != DEPENDENCIES:
        raise ValueError("packet helper binding changed")
    for name in DEPENDENCIES:
        load_helper(name)
    package = {row["member"]: row for row in record["package_members"]}
    wheel = {row["member"]: row for row in record["wheel_members"]}
    expected: dict[str, Json] = {
        "LICENSE.TXT": package[PACKAGE_NOTICE], "flang.rb": package[FORMULA],
        "wheel-LLVM-Flang-LICENSE.TXT": wheel[WHEEL_NOTICE],
        "runtime-comparison.json": {"sha256": sha(_json(record["runtime_comparison"])), "bytes": len(_json(record["runtime_comparison"]))},
    }
    for dependency in record["compiler_dependencies"]:
        for member in dependency["members"].values():
            collector.relative(member["output"])
            if member["output"] in expected:
                raise ValueError("duplicate packet material")
            expected[member["output"]] = member
    actual_files = set()
    for path in packet.rglob("*"):
        collector.safe_path(path)
        if path.is_file():
            actual_files.add(path.relative_to(packet).as_posix())
        elif not path.is_dir():
            raise ValueError("nonregular packet payload")
    if actual_files - {"README.md"} != set(expected) | {"receipt.json"}:
        raise ValueError("missing or unexpected packet payload")
    for name, member in expected.items():
        path = packet / name
        if path.stat().st_size != member["bytes"] or collector.file_digest(path) != member["sha256"]:
            raise ValueError(f"packet material mismatch: {name}")
    return {"status": "reviewed-record-and-material-integrity-verified", "receipt_sha256": reviewed_receipt_sha,
            "original_archives_reopened": False, "historical_build_inputs_complete": False, "legal_clearance": False}


def main() -> int:
    """Expose only passive local inspection with mandatory fixed input identities."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--bottle", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--canary", action="store_true")
    parser.add_argument("--llvm-bottle", type=Path)
    parser.add_argument("--z3-bottle", type=Path)
    parser.add_argument("--verify-packet", type=Path)
    parser.add_argument("--reviewed-receipt-sha")
    args = parser.parse_args()
    try:
        if args.verify_packet is not None:
            if args.reviewed_receipt_sha is None:
                raise ValueError("offline verification requires independent reviewed receipt SHA256")
            print(json.dumps(verify_packet(args.verify_packet, args.reviewed_receipt_sha)))
            return 0
        if args.bottle is None or args.wheel is None or args.output is None:
            raise ValueError("inspection requires bottle, wheel and new output")
        compilers = None
        if args.llvm_bottle is not None or args.z3_bottle is not None:
            if args.llvm_bottle is None or args.z3_bottle is None:
                raise ValueError("both compiler bottles are required together")
            compilers = {"llvm": args.llvm_bottle, "z3": args.z3_bottle}
        result = inspect(args.repo_root, args.bottle, args.wheel, args.output, args.packet,
                         canary=args.canary, compiler_bottles=compilers)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Flang inspection refused: {exc}\n")
    print(json.dumps({"mode": result["mode"], "all_inputs_unchanged": result["all_inputs_unchanged"],
                      "notice_byte_identical": result["notice_byte_identical"], "historical_build_inputs_complete": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

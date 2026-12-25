#!/usr/bin/env python3
"""Resolve retained Rust graphs and release recipes for #1457, 2026-10-19.

Inputs: checksum-bound retained archives and first-pass inspection receipts.
Outputs: new exclusive raw evidence directories; optional Cargo metadata/tree
without compilation, build-script execution, dependency downloads, or imports.
Current graph resolution is evidence about the recipe, not a historical build.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib
from urllib.error import HTTPError

from inspect_rust_incorporation_20261019 import (
    checked, digest, gh, retain_remote, save, save_json, source_members,
)


RUST_COMMITS = {
    "pydantic-core": "f8297e351a40c1439a467bbbb6879088047f50b3",
    "rpds-py": "ed61e7d7e242494fb7057f2657300d9e77bb4fcb",
}


def run(command: list[str], cwd: Path, env: dict[str, str], output: Path) -> bool:
    """Record one non-building local inspection command completely."""
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, check=False)
    save_json(output, {
        "command": command, "cwd": str(cwd), "exit_code": result.returncode,
        "stdout": result.stdout.decode(errors="replace"),
        "stderr": result.stderr.decode(errors="replace"),
        "scoped_environment": {key: value for key, value in env.items()
                               if key in {"CARGO_HOME", "CARGO_TARGET_DIR", "RUSTC", "RUSTUP_HOME"}},
    })
    return result.returncode == 0


def offline_graph(root: Path, receipt: dict, output: Path) -> None:
    """Resolve checksum-verified manifests offline without invoking build.rs."""
    archive = root / receipt["source_archive"]["archive_path"]
    checked(archive, receipt["source_archive"]["archive_sha256"])
    source = output / "source"
    for name, data in source_members(archive).items():
        save(source / name, data)
    vendor = output / "vendor"
    for crate in receipt["crates"]:
        identity = f"{crate['name']}-{crate['version']}"
        path = root / "tmp/publication-upstream-review-20261015/crates" / f"{identity}.crate"
        checked(path, crate["archive_sha256"])
        members = source_members(path)
        for name, data in members.items():
            save(vendor / identity / name, data)
        save_json(vendor / identity / ".cargo-checksum.json", {
            "package": crate["archive_sha256"],
            "files": {name: digest(data) for name, data in members.items()},
        })
    toolchain = Path.home() / ".rustup/toolchains/stable-aarch64-apple-darwin/bin"
    cargo = str(toolchain / "cargo")
    rustc = str(toolchain / "rustc")
    env = os.environ.copy()
    env.update({"CARGO_HOME": str(output / "cargo-home"),
                "CARGO_TARGET_DIR": str(output / "cargo-target"), "RUSTC": rustc})
    Path(env["CARGO_HOME"]).mkdir()
    before_lock = digest((source / "Cargo.lock").read_bytes())
    commands = [([cargo, "--version", "--verbose"], "cargo-version"),
                ([rustc, "--version", "--verbose"], "rustc-version")]
    options = ["--offline", "--locked", "--config", 'source.crates-io.replace-with="retained-vendor"',
               "--config", f'source.retained-vendor.directory="{vendor}"']
    for target in ("aarch64-unknown-linux-gnu", "aarch64-apple-darwin"):
        commands.extend([
            ([cargo, "metadata", *options, "--format-version", "1", "--filter-platform", target],
             f"metadata-{target}"),
            ([cargo, "tree", *options, "--target", target, "--edges", "normal,build",
              "--prefix", "depth", "--format", "{p} | features={f}"], f"tree-{target}"),
            ([cargo, "tree", *options, "--target", target, "--edges", "features,no-dev",
              "--prefix", "depth"], f"features-{target}"),
        ])
    outcomes = []
    for command, name in commands:
        outcomes.append({"record": name, "success": run(command, source, env, output / f"{name}.json")})
    save_json(output / "resolution.json", {
        "package": receipt["package"], "commands": outcomes,
        "lock_sha256_before": before_lock, "lock_sha256_after": digest((source / "Cargo.lock").read_bytes()),
        "status": "current-offline-manifest-resolution",
        "limitations": "Uses the installed inspection Cargo, not the historical compiler; does not run build.rs, compile, recreate generated files, or prove linker retention.",
    })


def network_followup(receipt: dict, output: Path) -> None:
    """Retrieve pinned release-action/compiler source records using primary URLs."""
    package = receipt["package"]
    records = []
    if package == "pydantic-core":
        revision = receipt["upstream"]["release_commit"]
        repository = "pydantic/pydantic-core"
        records.append(retain_remote(
            f"https://raw.githubusercontent.com/{repository}/{revision}/.github/actions/build-pgo-wheel/action.yml",
            output / "build-pgo-wheel/action.yml"))
        runs = gh(f"repos/{repository}/actions/runs?head_sha={revision}&per_page=100", output / "release-runs.json")
        if runs:
            for item in runs.get("workflow_runs", []):
                gh(f"repos/{repository}/actions/runs/{item['id']}/jobs?per_page=100", output / f"run-{item['id']}-jobs.json")
    else:
        revision = "86b9d133d34bc1b40018696f782949dac11bd380"
        repository = "PyO3/maturin-action"
        tree = gh(f"repos/{repository}/git/trees/{revision}?recursive=1", output / "maturin-action-tree.json")
        if tree:
            for item in tree["tree"]:
                name = item["path"]
                if item["type"] == "blob" and (name in {"action.yml", "package.json", "LICENSE", "LICENSE-MIT", "LICENSE-APACHE"}
                                              or name.startswith("src/")):
                    records.append(retain_remote(f"https://raw.githubusercontent.com/{repository}/{revision}/{name}", output / "maturin-action" / name))
    rust_revision = RUST_COMMITS[package]
    compiler_tree = gh(f"repos/rust-lang/rust/git/trees/{rust_revision}?recursive=1", output / "rust-tree.json")
    if compiler_tree:
        wanted = {"LICENSE-MIT", "LICENSE-APACHE", "COPYRIGHT", "library/Cargo.toml", "library/Cargo.lock",
                  "library/core/Cargo.toml", "library/alloc/Cargo.toml", "library/std/Cargo.toml", "library/std/build.rs",
                  "library/unwind/Cargo.toml", "library/unwind/build.rs", "library/panic_unwind/Cargo.toml",
                  "library/compiler-builtins/Cargo.toml", "library/compiler-builtins/build.rs", ".gitmodules"}
        for item in compiler_tree["tree"]:
            if item["type"] == "blob" and item["path"] in wanted:
                records.append(retain_remote(f"https://raw.githubusercontent.com/rust-lang/rust/{rust_revision}/{item['path']}", output / "rust" / item["path"]))
    save_json(output / "sources.json", {"records": records, "compiler_source_commit_from_binary": rust_revision})


def runtime_followup(receipt: dict, followup: Path, output: Path) -> None:
    """Retain the compiler library's additional source and component notices."""
    revision = RUST_COMMITS[receipt["package"]]
    tree = json.loads((followup / "rust-tree.json").read_bytes())
    wanted = {"REUSE.toml", "license-metadata.json", "library/unwind/src/lib.rs",
              "library/compiler-builtins/compiler-builtins/Cargo.toml",
              "library/compiler-builtins/compiler-builtins/build.rs",
              "library/compiler-builtins/LICENSE.txt", "library/std_detect/Cargo.toml",
              "library/std/src/sys/backtrace.rs", "library/std/src/sys/alloc/unix.rs",
              "src/bootstrap/src/core/build_steps/compile.rs"}
    records = []
    for item in tree["tree"]:
        path = item["path"]
        if item["type"] == "blob" and (path in wanted or re.match(r"library/(stdarch|portable-simd)/(LICENSE|COPYRIGHT)", path)):
            records.append(retain_remote(f"https://raw.githubusercontent.com/rust-lang/rust/{revision}/{path}", output / "rust" / path))
    version = "1.91.0" if receipt["package"] == "pydantic-core" else "1.91.1"
    url = f"https://doc.rust-lang.org/{version}/COPYRIGHT-library.html"
    try:
        records.append(retain_remote(url, output / "COPYRIGHT-library.html"))
    except HTTPError as error:
        save_json(output / "copyright-retrieval.json", {"url": url, "http_status": error.code})
    lockpath = followup / "rust/library/Cargo.lock"
    lock = tomllib.loads(lockpath.read_text())
    names = set()
    for wheel in receipt["wheels"]:
        for native in wheel["native_members"]:
            for reference in native["rust_source_references"]:
                text = reference["text"]
                if not text.startswith("registry/"):
                    match = re.match(r"([^/]+)-([0-9]+\.[0-9]+\.[0-9]+)/", text)
                    if match:
                        names.add(match.group(1))
    # Additional std manifest declarations are a conservative candidate closure,
    # not evidence that their entire object code survives the final linker.
    names.update({"cfg-if", "libc", "rustc-demangle", "adler2", "memchr", "rustc-std-workspace-alloc",
                  "rustc-std-workspace-core", "rustc-std-workspace-std"})
    crates = []
    for entry in lock["package"]:
        if entry["name"] not in names or "checksum" not in entry:
            continue
        name = f"{entry['name']}-{entry['version']}"
        url = f"https://static.crates.io/crates/{entry['name']}/{name}.crate"
        archive = output / "crates" / f"{name}.crate"
        record = retain_remote(url, archive)
        checked(archive, entry["checksum"])
        members = source_members(archive)
        manifest = tomllib.loads(members["Cargo.toml"].decode())
        source_records = []
        for path, data in members.items():
            if path in {"Cargo.toml", "Cargo.toml.orig", "build.rs"} or re.search(r"(^|/)(LICENSE|COPYING|NOTICE|COPYRIGHT)", path, re.I):
                save(output / "crate-sources" / name / path, data)
                source_records.append({"member": path, "sha256": digest(data)})
        crates.append({**record, "name": entry["name"], "version": entry["version"],
                       "lock_checksum": entry["checksum"], "license_expression": manifest["package"].get("license"),
                       "manifest": manifest, "sources": source_records})
    save_json(output / "sources.json", {"records": records, "runtime_crates": crates,
               "library_lock_sha256": digest(lockpath.read_bytes()), "revision": revision})


def build_driver_followup(receipt: dict, output: Path) -> None:
    """Bind Maturin's extension settings and availability of historical job logs."""
    version = "1.9.6" if receipt["package"] == "pydantic-core" else "1.10.2"
    commit = gh(f"repos/PyO3/maturin/commits/v{version}", output / "maturin-commit.json")
    records = []
    if commit:
        revision = commit["sha"]
        tree = gh(f"repos/PyO3/maturin/git/trees/{revision}?recursive=1", output / "maturin-tree.json")
        if tree:
            for entry in tree["tree"]:
                name = entry["path"]
                if entry["type"] == "blob" and name in {"src/build_context.rs", "src/compile.rs", "src/project_layout.rs", "src/lib.rs", "src/bridge.rs", "LICENSE-MIT", "LICENSE-APACHE"}:
                    records.append(retain_remote(f"https://raw.githubusercontent.com/PyO3/maturin/{revision}/{name}", output / "maturin" / name))
    if receipt["package"] == "pydantic-core":
        jobs = [54466425449, 54466425515]
        repository = "pydantic/pydantic-core"
    else:
        # Entire run logs are checked once; no retries around absent retained logs.
        jobs = []
        repository = "crate-py/rpds"
        run(["gh", "api", f"repos/{repository}/actions/runs/19804221287/logs"], output, os.environ.copy(), output / "run-logs-retrieval.json")
    for job in jobs:
        run(["gh", "api", f"repos/{repository}/actions/jobs/{job}/logs"], output, os.environ.copy(), output / f"job-{job}-logs-retrieval.json")
    save_json(output / "sources.json", {"records": records, "maturin_version_from_wheel": version})


def runtime_extra(receipt: dict, followup: Path, output: Path) -> None:
    """Follow in-tree source inclusion and pinned backtrace submodule notices."""
    revision = RUST_COMMITS[receipt["package"]]
    records = []
    for name in ("library/std/src/lib.rs", "library/core/src/unicode/unicode_data.rs",
                 "library/compiler-builtins/compiler-builtins/src/lib.rs",
                 "library/compiler-builtins/compiler-builtins/src/math/mod.rs",
                 "library/compiler-builtins/libm/Cargo.toml"):
        records.append(retain_remote(f"https://raw.githubusercontent.com/rust-lang/rust/{revision}/{name}", output / "rust" / name))
    tree = json.loads((followup / "rust-tree.json").read_bytes())
    backtrace, = [item for item in tree["tree"] if item["path"] == "library/backtrace"]
    for name in ("Cargo.toml", "LICENSE-MIT", "LICENSE-APACHE", "src/lib.rs"):
        records.append(retain_remote(f"https://raw.githubusercontent.com/rust-lang/backtrace-rs/{backtrace['sha']}/{name}", output / "backtrace" / name))
    save_json(output / "sources.json", {"records": records, "backtrace_revision": backtrace["sha"]})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("offline", "network", "runtime", "driver", "runtime-extra"), required=True)
    parser.add_argument("--followup", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    receipt = json.loads(args.receipt.read_bytes())
    if args.mode == "offline":
        offline_graph(args.root.resolve(), receipt, output)
    elif args.mode == "network":
        network_followup(receipt, output)
    elif args.mode in {"runtime", "runtime-extra"}:
        if args.followup is None:
            raise ValueError("--followup is required for runtime source recovery")
        if args.mode == "runtime":
            runtime_followup(receipt, args.followup.resolve(), output)
        else:
            runtime_extra(receipt, args.followup.resolve(), output)
    else:
        build_driver_followup(receipt, output)
    save_json(output / "receipt.json", {
        "created_utc": datetime.now(timezone.utc).isoformat(), "mode": args.mode,
        "script_sha256": digest(Path(__file__).read_bytes()),
        "input_receipt_sha256": digest(args.receipt.read_bytes()), "package": receipt["package"],
    })


if __name__ == "__main__":
    main()

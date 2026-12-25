#!/usr/bin/env python3
"""Assess retained Linux link-evidence feasibility (#1457, 2026-10-19).

Inputs: existing NumPy/SciPy/scikit-learn build trees, read-only.
Output: exclusive JSON inventory of recorded link targets and retained inputs.
No build tools or audited native code are executed. This is a graph inventory,
not a claim that every archive member survived linking or dead-code removal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha(path: Path) -> str:
    """Hash file bytes without importing or executing the file."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tokens(value: str) -> list[str]:
    """Tokenize Ninja path lists, preserving its escaped path characters."""
    result: list[str] = []
    current = ""
    index = 0
    while index < len(value):
        char = value[index]
        if char == "$":
            index += 1
            if index >= len(value) or value[index] not in "$ :":
                raise ValueError(f"Unsupported Ninja path expansion: {value}")
            current += value[index]
        elif char.isspace():
            if current:
                result.append(current)
                current = ""
        else:
            current += char
        index += 1
    if current:
        result.append(current)
    return result


def parse_edges(path: Path) -> dict[str, dict[str, Any]]:
    """Read explicit/implicit/order-only edge lists without running Ninja."""
    edges: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    for line in path.read_text().replace("$\n", "").splitlines():
        if line.startswith("build "):
            outputs, rest = line[6:].split(": ", 1)
            parts = tokens(rest)
            current = {"rule": parts[0], "direct": [], "implicit": [], "order_only": []}
            group = "direct"
            for item in parts[1:]:
                if item in {"|", "||"}:
                    group = "implicit" if item == "|" else "order_only"
                else:
                    current[group].append(item)
            for output in tokens(outputs):
                if output == "|":
                    continue
                if output in edges:
                    raise ValueError(f"Repeated output: {output}")
                edges[output] = current
        elif line.startswith(" LINK_ARGS = ") and current is not None:
            current["link_args"] = line.split(" = ", 1)[1]
        elif line and not line.startswith(" "):
            current = None
    return edges


def inventory(root: Path, package: str) -> dict[str, Any]:
    build = root / f"{package}-build"
    edges = parse_edges(build / "build.ninja")
    log = (build / ".ninja_log").read_text().splitlines()
    assert log[0].startswith("# ninja log v")
    completed = {line.split("\t")[3] for line in log[1:] if line}
    targets: list[dict[str, Any]] = []
    for name, edge in sorted(edges.items()):
        if not name.endswith(".so") or edge["rule"].removesuffix("_RSP") not in {"c_LINKER", "cpp_LINKER", "fortran_LINKER"}:
            continue
        direct = [value for value in edge["direct"] if value.endswith(".o")]
        archives = [value for value in edge["direct"] + edge["implicit"] if value.endswith(".a") and not value.startswith("/")]
        archive_objects = sorted({value for archive in archives for value in edges.get(archive, {}).get("direct", []) if value.endswith(".o")})
        objects = sorted(set(direct + archive_objects))
        existing = [value for value in objects if (build / value).is_file()]
        assert len(existing) == len(objects), f"Missing objects for {name}"
        targets.append({
            "target": name,
            "sha256": sha(build / name) if (build / name).is_file() else None,
            "logged_completion": name in completed,
            "direct_objects": direct,
            "local_archives": archives,
            "archive_object_inputs": archive_objects,
            "retained_object_count": len(existing),
            "link_args": edge.get("link_args"),
        })
    assert targets
    intro_path = build / "meson-info/intro-targets.json"
    intro = json.loads(intro_path.read_bytes())
    intro_shared = [entry for entry in intro if entry["type"] == "shared module"]
    assert len(intro_shared) == len(targets), "Ninja/Meson shared-target counts disagree"
    local_archives = {name: edge for name, edge in edges.items() if name.endswith(".a") and edge["rule"].removesuffix("_RSP") == "STATIC_LINKER"}
    shared_objects = sorted({value for target in targets for value in target["direct_objects"] + target["archive_object_inputs"]})
    compiled_objects = {name for name, edge in edges.items() if name.endswith(".o") and edge["rule"].endswith("_COMPILER")}
    unreferenced_objects = sorted(compiled_objects - set(shared_objects))
    files = [build / name for name in ("build.ninja", ".ninja_log", ".ninja_deps")]
    files.append(intro_path)
    return {
        "package": package,
        "evidence_hashes": {str(path.relative_to(root)): sha(path) for path in files},
        "summary": {
            "final_shared_link_targets": len(targets),
            "intro_shared_module_targets": len(intro_shared),
            "retained_final_targets": sum(target["sha256"] is not None for target in targets),
            "logged_final_targets": sum(target["logged_completion"] for target in targets),
            "unique_direct_and_archive_objects": len(shared_objects),
            "compiled_object_edge_count": len(compiled_objects),
            "compiled_objects_not_in_final_shared_input_lists": len(unreferenced_objects),
            "static_archive_targets": len(local_archives),
            "retained_static_archives": sum((build / name).is_file() for name in local_archives),
        },
        "static_archives": [{"path": name, "sha256": sha(build / name) if (build / name).is_file() else None,
                              "object_inputs": edge["direct"]} for name, edge in sorted(local_archives.items())],
        "targets": targets,
        "compiled_objects_not_in_final_shared_input_lists": unreferenced_objects,
        "limits": ["Ninja edges describe submitted object/archive inputs, not final retained sections.",
                   "Archive extraction choices, implicit runtime inputs and system header content need separate evidence.",
                   "Final build targets still require exact hash mapping to distributed wheel members."],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--package", choices=("numpy", "scipy", "scikit-learn"), action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = [inventory(args.retained_root, package) for package in args.package]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump({"script_sha256": sha(Path(__file__)), "packages": records}, stream, indent=2)
        stream.write("\n")
    print(json.dumps({row["package"]: row["summary"] for row in records}, indent=2))


if __name__ == "__main__":
    main()

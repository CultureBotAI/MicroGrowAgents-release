#!/usr/bin/env python3
"""Retain Linux numerical incorporation evidence (#1457, 2026-10-19).

Inputs: passive build-inspection receipts and original retained /work source tree.
Outputs: portable package ledgers plus compressed per-file/unit evidence. Source
prefixes identify review groups, not an exhaustive legal classification or proof
that every compiled object survived linking. No candidate code is executed.
"""

import argparse
import gzip
import hashlib
import json
from pathlib import Path


GROUPS = {
    "numpy": [
        ("NumPy", "", "BSD-3-Clause with per-file exceptions", ["LICENSE.txt", "LICENSES_bundled.txt"]),
        ("Highway", "numpy/_core/src/highway/", "Apache-2.0; additional BSD licence file retained", ["numpy/_core/src/highway/LICENSE", "numpy/_core/src/highway/LICENSE-BSD3"]),
        ("dragon4", "numpy/_core/src/multiarray/dragon4.c", "MIT", ["numpy/_core/src/multiarray/dragon4.c"]),
        ("libdivide", "numpy/_core/include/numpy/libdivide/", "Zlib", ["numpy/_core/include/numpy/libdivide/LICENSE.txt"]),
        ("pythoncapi-compat", "numpy/_core/src/common/pythoncapi-compat/", "0BSD", ["numpy/_core/src/common/pythoncapi-compat/COPYING"]),
        ("pocketfft", "numpy/fft/pocketfft/", "BSD-3-Clause", ["numpy/fft/pocketfft/LICENSE.md"]),
        ("random distributions", "numpy/random/", "Multiple permissive per-component notices; selected terms require review", ["numpy/random/LICENSE.md", "numpy/random/src/distributions/LICENSE.md", "numpy/random/src/mt19937/LICENSE.md", "numpy/random/src/pcg64/LICENSE.md", "numpy/random/src/philox/LICENSE.md", "numpy/random/src/sfc64/LICENSE.md"]),
        ("lapack-lite", "numpy/linalg/lapack_lite/", "BSD-3-Clause", ["numpy/linalg/lapack_lite/LICENSE.txt"]),
    ],
    "scipy": [
        ("SciPy", "", "BSD-3-Clause with per-file exceptions", ["LICENSE.txt", "LICENSES_bundled.txt"]),
        ("Qhull", "subprojects/qhull_r/", "Qhull", ["subprojects/qhull_r/libqhull_r/COPYING.txt"]),
        ("Boost.Math", "subprojects/boost_math/", "BSL-1.0", ["subprojects/boost_math/math/LICENSE"]),
        ("XSF", "subprojects/xsf/", "BSD-3-Clause AND MIT AND BSD-3-Clause-LBNL AND Apache-2.0 WITH LLVM-exception", ["subprojects/xsf/LICENSE", "subprojects/xsf/LICENSES_bundled.txt"]),
        ("HiGHS", "subprojects/highs/", "MIT with bundled permissive exceptions", ["subprojects/highs/LICENSE.txt", "subprojects/highs/extern/pdqsort/license.txt", "subprojects/highs/extern/filereaderlp/LICENSE"]),
        ("SuperLU", "scipy/sparse/linalg/_dsolve/SuperLU/", "BSD-3-Clause", ["scipy/sparse/linalg/_dsolve/SuperLU/License.txt"]),
        ("ARPACK", "scipy/sparse/linalg/_eigen/arpack/ARPACK/", "BSD-3-Clause", ["scipy/sparse/linalg/_eigen/arpack/ARPACK/COPYING"]),
        ("PROPACK", "scipy/sparse/linalg/_propack/PROPACK/", "BSD-3-Clause", ["scipy/sparse/linalg/_propack/PROPACK/license.txt"]),
        ("UNU.RAN", "scipy/_lib/unuran/", "BSD permission for incorporated version; exclusions still require link review", ["scipy/_lib/unuran/license.txt"]),
        ("BiasedUrn", "scipy/stats/biasedurn/", "BSD permission for SciPy version", ["scipy/stats/biasedurn/license.txt"]),
        ("fast_matrix_market", "scipy/io/_fast_matrix_market/", "BSD-2-Clause with BSD-3-Clause, MIT and BSL-1.0 nested notices", ["scipy/io/_fast_matrix_market/LICENSE.txt", "scipy/io/_fast_matrix_market/fast_matrix_market/dependencies/fast_float/LICENSE-MIT", "scipy/io/_fast_matrix_market/fast_matrix_market/dependencies/ryu/LICENSE-Boost"]),
        ("pocketfft", "scipy/_lib/pocketfft/", "BSD-3-Clause", ["scipy/_lib/pocketfft/LICENSE.md"]),
        ("uarray", "scipy/_lib/_uarray/", "BSD-3-Clause", ["scipy/_lib/_uarray/LICENSE"]),
        ("TNC", "scipy/optimize/tnc/", "MIT-style grant; exact notice retained", ["scipy/optimize/tnc/LICENSE"]),
        ("DIRECT", "scipy/optimize/_direct/", "MIT-style grant; exact notice retained", ["scipy/optimize/_direct/COPYING"]),
    ],
    "scikit-learn": [
        ("scikit-learn", "", "BSD-3-Clause with per-file exceptions", ["COPYING"]),
        ("liblinear", "sklearn/svm/src/liblinear/", "BSD-3-Clause grant recorded in source", ["sklearn/svm/src/liblinear/COPYRIGHT"]),
        ("libsvm", "sklearn/svm/src/libsvm/", "BSD-3-Clause grant recorded in source", ["sklearn/svm/src/libsvm/svm.cpp"]),
    ],
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retained-root", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--package", choices=sorted(GROUPS), action="append")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for package in args.package or sorted(GROUPS):
        receipt = args.receipts / package
        summary = json.loads((receipt / "summary.json").read_text())
        details = {}
        for filename, expected in summary["detail_hashes"].items():
            content = (receipt / filename).read_bytes()
            if sha(content) != expected:
                raise ValueError(f"Receipt detail drift: {package}/{filename}")
            details[filename] = json.loads(content)
        source_dir = summary["source"]["url"].rsplit("/", 1)[1].removesuffix(".tar.gz")
        source = args.retained_root / "sources" / source_dir
        components = []
        for name, prefix, terms, notices in GROUPS[package]:
            full_prefix = f"/work/sources/{source_dir}/{prefix}"
            rows = [row for row in details["inputs.json"] if row["historical_path"].startswith(full_prefix)]
            notice_records = []
            for filename in notices:
                path = source / filename
                notice_records.append({"path": filename, "sha256": sha(path.read_bytes()) if path.is_file() else None,
                                       "status": "retained" if path.is_file() else "missing; reviewer must locate grant"})
            components.append({
                "name": name, "source_prefix": prefix, "declared_terms_for_review": terms,
                "input_records": [r["historical_path"] for r in rows],
                "retained_input_count": len(rows),
                "status": "referenced-in-compile-or-header-record" if rows else "not-observed-in-this-record-set; not-an-exclusion-proof",
                "notice_records": notice_records,
                "notice_obligation": "Review exact grants and retain applicable attribution, conditions, disclaimers and any required notices; distribution-specific disposition pending.",
            })
        for name, prefix in [("build-environment headers and generated runtime inputs", "/work/build-env/"),
                             ("generated build inputs", f"/work/{package}-build/"),
                             ("OpenBLAS headers", "/work/openblas-prefix/")]:
            rows = [r for r in details["inputs.json"] if r["historical_path"].startswith(prefix)]
            components.append({"name": name, "input_records": rows, "retained_input_count": len(rows),
                               "status": "retained-bytes; source-and-notice-reconciliation-pending"})
        payload = json.dumps(details, sort_keys=True, separators=(",", ":")).encode() + b"\n"
        compressed = gzip.compress(payload, mtime=0)
        detail_name = package + "-linux-build-details.json.gz"
        (args.output / detail_name).write_bytes(compressed)
        record = {
            "issue": 1457, "package": package, "profile": "linux-aarch64-cp313",
            "evidence_status": "in-progress source-incorporation investigation; not licensing clearance",
            "build_receipt": summary,
            "details": {"file": detail_name, "sha256": sha(compressed), "uncompressed_sha256": sha(payload)},
            "components": components,
            "unresolved": [
                "Compiler-database entries include separately classified generated sources and native-object outputs; these are not counts of linked object files.",
                "Final link membership and static archive member selection need separate review.",
                "System/compiler/CPython headers outside the retained root lack byte recovery; local Docker endpoint is unavailable.",
                "OpenBLAS nested LAPACK and statically incorporated compiler-runtime contributions need source/link closure.",
                "Per-file embedded notices may add to the named review groups; this is not a complete licence classification.",
                "macOS source/build input reconciliation remains separate; Linux build receipts cannot establish it.",
            ],
            "candidate_executed": False,
            "reviewer_disposition": "pending",
        }
        (args.output / f"{package}-linux.json").write_text(json.dumps(record, indent=2) + "\n")
        print(f"Retained {package}: {summary['build_to_raw']['matched']} raw native members bound to build outputs")


if __name__ == "__main__":
    main()

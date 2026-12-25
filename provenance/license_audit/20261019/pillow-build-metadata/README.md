# Pillow build metadata supplement

This #1457 supplement records passive lookups on 2026-10-19 of the already
identified Pillow release build. [summary.json](summary.json) owns the retrieved
job outcomes, source identities, hashes, timestamps and limitations. It was
produced by `scripts/adhoc/summarize_pillow_build_metadata_20261019.py` from
receipt-bound fetches made with `recover_pillow_incorporation_20261019.py`.

The attempt-2 job listing is complete at the retrieval time and includes
successful Linux aarch64 and macOS arm64 build jobs. The endpoint can retain
successful jobs from earlier attempts; each returned job's actual attempt remains
explicit. All 21 jobs in this receipt report attempt 2. The aggregate
run's failure is not evidence that those wheel builds failed. The listed
release-SBOM publishing job failed, while the PyPI upload job succeeded.

The current artifact listing is empty. This does not establish that artifacts
were never uploaded, and it does not recover the consumed dependency cache.
The earlier expired build-log request was not repeated.

The requirements file at the Pillow release commit matches its independently
recorded Git blob and pins cibuildwheel 4.0.0. A retrieved release-tag reference
maps that version to the recorded cibuildwheel source commit. That commit's
configuration names a dated default image for manylinux_2_28 aarch64. This is
source-recipe evidence: it establishes neither the historical image digest nor
whether an environment override changed the image actually consumed.

The original five fetch directories and receipts remain local audit evidence
under `tmp/pillow-build-metadata/` in the owned worktree, with relocation recorded
when that worktree is removed. The summary retains every source URL and payload
hash. It deliberately omits runner/account metadata from the technical table.

To replay from the retained fetch directories, choose a new destination:

```bash
uv run python scripts/adhoc/summarize_pillow_build_metadata_20261019.py \
  --input tmp/pillow-build-metadata --output tmp/pillow-build-metadata-replay.json
```

The helper refuses changed payloads, unexpected URLs/run identities, partial
pages and existing output files. Its independent review is recorded under
#1465. No Pillow binary, container or build rule was executed. These records do
not close the moving-cache or exact build-input gaps in the main Pillow ledger.

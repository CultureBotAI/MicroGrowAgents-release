"""The agentic program's call log must be inspectable from the repository alone (#724).

#724's DONE-WHEN under route B requires that "the harness, prompts, and call log are
released". The prompts (`provenance/prereg/prompts/`), the frozen protocol and the
sealed execution accounts were already tracked. The per-run call ledgers were not: they
were written under `outputs/`, which `.gitignore` excludes wholesale, so a reader with
only the repository could verify a checksum but never see the runs it pins.

These tests assert the tracked copies are byte-identical to what the execution accounts
pin, so the integrity chain closes inside the repository instead of pointing at a local
directory the reader does not have.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

#: Tracked ledger -> the account file that pins its sha256, and the original
#: gitignored path that account names. The bytes must match all three ways.
REGISTERS: dict[str, tuple[str, str]] = {
    "provenance/agentic_program_units_896_v1_run_register.jsonl": (
        "provenance/agentic_program_units_v1_1_execution_account.json",
        "outputs/agentic_program_codex_units_896_v1/run_register.jsonl",
    ),
    "provenance/agentic_program_units_v1_1_run_register.jsonl": (
        "provenance/agentic_program_units_v1_1_execution_account.json",
        "outputs/agentic_program_codex_units_896_v1_1/run_register.jsonl",
    ),
    "provenance/agentic_program_v2_2_1_run_register.jsonl": (
        "provenance/agentic_program_execution_account.json",
        "outputs/agentic_program_codex_v2_2_1/run_register.jsonl",
    ),
    "provenance/agentic_program_claude_units_v1_run_register.jsonl": (
        "provenance/agentic_program_claude_v1_execution_account.json",
        "outputs/agentic_program_claude_units_v1/run_register.jsonl",
    ),
    "provenance/agentic_program_claude_faults_opus_v1_run_register.jsonl": (
        "provenance/agentic_program_claude_v1_execution_account.json",
        "outputs/agentic_program_claude_faults_opus_v1/run_register.jsonl",
    ),
    "provenance/agentic_program_claude_faults_fable_v1_run_register.jsonl": (
        "provenance/agentic_program_claude_v1_execution_account.json",
        "outputs/agentic_program_claude_faults_fable_v1/run_register.jsonl",
    ),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pinned_shas(account: Path) -> dict[str, str]:
    """Every {path, sha256} pair an account records for a run register or ledger."""
    pins: dict[str, str] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if (
                    key in {"run_register", "ledger"}
                    and isinstance(value, dict)
                    and "path" in value
                    and "sha256" in value
                ):
                    original = value["path"]
                    digest = value["sha256"]
                    assert isinstance(original, str) and original.strip(), (
                        f"{account}: {key} must have a nonempty string path"
                    )
                    assert (
                        isinstance(digest, str)
                        and len(digest) == 64
                        and all(character in "0123456789abcdefABCDEF" for character in digest)
                    ), f"{account}: {key} for {original} must have a 64-character SHA256"
                    digest = digest.lower()
                    assert original not in pins or pins[original] == digest, (
                        f"{account}: conflicting SHA256 pins for {original}"
                    )
                    pins[original] = digest
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(json.loads(account.read_text()))
    return pins


@pytest.mark.parametrize("tracked", sorted(REGISTERS))
def test_tracked_register_matches_the_account_pin(tracked: str) -> None:
    """The tracked ledger reproduces the sha256 its execution account recorded."""
    account_rel, original_rel = REGISTERS[tracked]
    tracked_path = REPO_ROOT / tracked
    assert tracked_path.is_file(), f"{tracked} is missing; the call log is not released"

    pins = _pinned_shas(REPO_ROOT / account_rel)
    assert original_rel in pins, (
        f"{account_rel} no longer pins {original_rel}; the mapping in this test is stale"
    )
    assert _sha256(tracked_path) == pins[original_rel], (
        f"{tracked} does not reproduce the sha256 pinned for {original_rel}. "
        "The tracked copy must be byte-identical to the registered ledger; do not "
        "regenerate or reformat it."
    )


#: No string anywhere in the tracked ledgers reaches this length. The longest
#: legitimate value measured is 223 characters (a session-relative path used as an
#: `artifacts` key); digests are 64 and ids are 36. Prose payload is orders of magnitude
#: longer, so this bound separates the two with room to spare for longer paths.
MAX_STRING_LENGTH = 512


def _strings(node: object, path: str = "") -> list[tuple[str, str]]:
    """Every string in the record, including dict keys and nested list members."""
    if isinstance(node, str):
        return [(path, node)]
    if isinstance(node, dict):
        out: list[tuple[str, str]] = []
        for key, value in node.items():
            out += _strings(key, f"{path}/<key>")
            out += _strings(value, f"{path}/{key}")
        return out
    if isinstance(node, list):
        out = []
        for index, item in enumerate(node):
            out += _strings(item, f"{path}[{index}]")
        return out
    return []


@pytest.mark.parametrize("tracked", sorted(REGISTERS))
def test_register_is_payload_free_and_well_formed(tracked: str) -> None:
    """Every line parses, carries run identity, and holds no prompt or response text.

    The ledger is releasable precisely because it records hashes, ids and counts rather
    than model input or output. A record that started carrying text would turn a
    provenance artifact into a transcript, which is a different disclosure decision.

    The named-field check is a fast, legible signal, but on its own it fails open on any
    field name nobody thought of (#919). The length bound is the guard that actually
    holds, because it does not depend on predicting what a future writer calls things.
    """
    required = {"run_id", "arm", "model", "status", "prompt_sha256", "trial_key"}
    forbidden = {"prompt", "response", "completion", "messages", "output_text", "answer"}

    lines = (REPO_ROOT / tracked).read_text().splitlines()
    assert lines, f"{tracked} is empty"

    seen_runs: set[str] = set()
    for number, line in enumerate(lines, start=1):
        record = json.loads(line)
        missing = required - record.keys()
        assert not missing, f"{tracked}:{number} is missing {sorted(missing)}"
        leaked = forbidden & record.keys()
        assert not leaked, f"{tracked}:{number} carries payload field(s) {sorted(leaked)}"
        assert record["run_id"] not in seen_runs, (
            f"{tracked}:{number} repeats run_id {record['run_id']}"
        )
        seen_runs.add(record["run_id"])

        for where, value in _strings(record):
            assert len(value) <= MAX_STRING_LENGTH, (
                f"{tracked}:{number} has a {len(value)}-character string at {where}, "
                f"over the {MAX_STRING_LENGTH} bound. The ledger is released on the "
                "basis that it carries identifiers, paths and digests rather than model "
                "input or output; a string this long suggests payload text. If a longer "
                "legitimate value is genuinely needed, raise the bound deliberately and "
                "say why."
            )


def _assert_registers_released(provenance_root: Path, tracked_originals: set[str]) -> None:
    """Check completeness against the original paths of the released ledger copies."""
    unreleased: list[str] = []
    for account in sorted(provenance_root.rglob("*.json")):
        for original in _pinned_shas(account):
            if original not in tracked_originals:
                unreleased.append(f"{account.relative_to(provenance_root)} pins {original}")
    assert not unreleased, (
        "These run ledgers are pinned by a tracked account but are not themselves "
        "tracked, so a reader cannot inspect them: " + "; ".join(unreleased)
    )


def test_every_pinned_register_is_tracked() -> None:
    """No execution account may pin a ledger that the repository does not carry.

    This is the guard that keeps #724 closed: adding a future cohort whose ledger lives
    only under the gitignored outputs/ tree reopens exactly the gap this change fixed.
    """
    _assert_registers_released(
        REPO_ROOT / "provenance", {original for _, original in REGISTERS.values()}
    )


def _write_account(root: Path, relative_path: str, record: object) -> Path:
    account = root / relative_path
    account.parent.mkdir(parents=True, exist_ok=True)
    account.write_text(json.dumps(record))
    return account


@pytest.mark.parametrize("relative_path", ["other_account.json", "prereg/new/account.json"])
@pytest.mark.parametrize("pin_key", ["run_register", "ledger"])
def test_completeness_discovers_unreleased_pins_recursively(
    tmp_path: Path, relative_path: str, pin_key: str
) -> None:
    """#920: account placement and filename must not hide an unreleased ledger."""
    original = "outputs/new_cohort/run_register.jsonl"
    _write_account(
        tmp_path,
        relative_path,
        {"cohorts": [{"artifacts": {pin_key: {"path": original, "sha256": "a" * 64}}}]},
    )

    with pytest.raises(AssertionError, match="not themselves tracked") as error:
        _assert_registers_released(tmp_path, set())
    assert f"{relative_path} pins {original}" in str(error.value)


def test_completeness_accepts_registered_nested_and_repeated_pins(tmp_path: Path) -> None:
    """A released ledger may be referenced more than once with the same digest."""
    first = {"path": "outputs/first/run_register.jsonl", "sha256": "a" * 64}
    second = {"path": "outputs/second/run_register.jsonl", "sha256": "b" * 64}
    account = _write_account(
        tmp_path,
        "prereg/other_account.json",
        {"cohorts": [{"run_register": first}, {"nested": {"ledger": second}}, {"ledger": first}]},
    )

    assert _pinned_shas(account) == {first["path"]: first["sha256"], second["path"]: second["sha256"]}
    _assert_registers_released(tmp_path, {first["path"], second["path"]})


def test_pin_discovery_ignores_nonledger_metadata(tmp_path: Path) -> None:
    """Other artifacts and incomplete metadata are not ledger pin declarations."""
    account = _write_account(
        tmp_path,
        "agentic_program_metadata.json",
        {
            "source": {"path": "inputs/source.json", "sha256": "a" * 64},
            "run_register": {"path": "outputs/proposed.jsonl"},
            "ledger": {"sha256": "b" * 64},
            "notes": [{"ledger": "description"}, {"run_register": None}],
        },
    )

    assert _pinned_shas(account) == {}
    _assert_registers_released(tmp_path, set())


@pytest.mark.parametrize("invalid_path", [None, "", "  ", []])
def test_pin_discovery_rejects_malformed_paths(tmp_path: Path, invalid_path: object) -> None:
    account = _write_account(
        tmp_path,
        "account.json",
        {"ledger": {"path": invalid_path, "sha256": "a" * 64}},
    )

    with pytest.raises(AssertionError, match="nonempty string path"):
        _pinned_shas(account)


@pytest.mark.parametrize("invalid_digest", [None, "", "not-a-digest", "g" * 64])
def test_pin_discovery_rejects_malformed_digests(tmp_path: Path, invalid_digest: object) -> None:
    account = _write_account(
        tmp_path,
        "account.json",
        {"run_register": {"path": "outputs/register.jsonl", "sha256": invalid_digest}},
    )

    with pytest.raises(AssertionError, match="64-character SHA256"):
        _pinned_shas(account)


def test_pin_discovery_rejects_conflicting_duplicate_pins(tmp_path: Path) -> None:
    original = "outputs/register.jsonl"
    account = _write_account(
        tmp_path,
        "account.json",
        {
            "cohorts": [
                {"run_register": {"path": original, "sha256": "a" * 64}},
                {"ledger": {"path": original, "sha256": "b" * 64}},
            ]
        },
    )

    with pytest.raises(AssertionError, match="conflicting SHA256 pins"):
        _pinned_shas(account)

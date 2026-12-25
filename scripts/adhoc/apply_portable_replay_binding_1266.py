#!/usr/bin/env python3
"""Apply #1266/#1385's reviewed binding integration (2026-10-13).

Inputs: original assembly, replay runner, and semantic-normalization test.
Outputs: shared-helper consumers, explicit scheme marker, fail-closed stamping.
This one-time exact-source edit preserves scientific outputs and stored sidecars.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old[:100]
    return text.replace(old, new)


def main() -> None:
    assembly = ROOT / "src/microgrowagents/provenance/builder/assembly.py"
    text = assembly.read_text()
    text = replace_once(text, "import hashlib\nimport re\n", "")
    start = text.index("def _scripts_in_just_recipe(")
    end = text.index("def stamp_replay_outcomes(")
    text = text[:start] + '''def _command_code_sha256(command: str) -> str | None:
    """Use the same portable script binding as the replay writer (#1266)."""
    return command_code_sha256(command, REPO_ROOT)


''' + text[end:]
    text = replace_once(text, "from microgrowagents.provenance.manifest import summarize_reproducibility\n",
                        "from microgrowagents.provenance.manifest import summarize_reproducibility\n"
                        "from microgrowagents.provenance.replay_code import command_code_sha256, verify_code_binding\n")
    start = text.index('        recorded = outcome.get("code_sha256")')
    end = text.index('        spec["verification_status"] = {', start)
    text = text[:start] + '''        entity_paths = {
            entity["entity_id"]: entity["path"]
            for entity in manifest.get("entities", [])
            if isinstance(entity.get("path"), str)
            and entity.get("entity_id") in spec.get("expected_outputs", [])
        }
        binding = verify_code_binding(str(spec.get("command", "")), REPO_ROOT, outcome, entity_paths)
        if binding.status != "MATCH":
            spec["verification_status"] = "NOT_ATTEMPTED"
            prefix = ("Replay outcome STALE:" if binding.status == "STALE"
                      else "Replay code binding UNVERIFIABLE:")
            spec.setdefault("known_obstacles", []).append(f"{prefix} {binding.reason}.")
            continue
''' + text[end:]
    assembly.write_text(text)

    runner = ROOT / "scripts/run_provenance_replay.py"
    text = runner.read_text()
    text = replace_once(text, "import hashlib\nimport re\n", "")
    start = text.index("def _scripts_in_just_recipe(")
    end = text.index("@dataclass\nclass StepResult:", start)
    text = text[:start] + text[end:]
    text = replace_once(text, "from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance  # noqa: E402\n",
                        "from microgrowagents.provenance.llm_activity import LLMActivitySpec, verify_concordance  # noqa: E402\n"
                        "from microgrowagents.provenance.replay_code import (  # noqa: E402\n"
                        "    CODE_HASH_SCHEME, command_code_sha256,\n)\n")
    text = replace_once(text, "    code_sha256: Optional[str] = None\n",
                        "    code_sha256: Optional[str] = None\n    code_hash_scheme: str = CODE_HASH_SCHEME\n")
    runner.write_text(text)

    tests = ROOT / "tests/test_provenance_builder_modules.py"
    text = tests.read_text()
    text = replace_once(text, '("Replay outcome STALE:", "Replay FAILED:", "Replay ERROR:")',
                        '("Replay outcome STALE:", "Replay FAILED:", "Replay ERROR:",\n'
                        '                     "Replay code binding UNVERIFIABLE:")')
    tests.write_text(text)


if __name__ == "__main__":
    main()

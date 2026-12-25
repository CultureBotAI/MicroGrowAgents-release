"""Activation receipts of the registered Claude execution sequence (#1329, #1330, #1331).

Every execution-sequence block needs a zero-model-call receipt before its first session.
The first block of a cohort starts from an empty results tree. Block 3 (the
claude-fable-5-1 ladder) runs in the same cohort as block 1, so it starts over block 1's
retained sessions: its receipt records that tree truthfully and accounts for every
session in it instead of claiming the tree is empty (#1329). Every block runs only in the
dedicated config dir registered for its model (#1330). The recorder verifies what a
receipt attests, keeps only non-identity ``claude auth status`` fields and never
overwrites a receipt (#1331). Everything runs against a temporary root; no model is
called and no session is started by the recorder.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/prereg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_claude_program as launcher  # noqa: E402
from claude_fake_cli import write_fake_cli  # noqa: E402
from run_program import _trial_key  # noqa: E402

PREREG = ROOT / "provenance/prereg"
LADDER = PREREG / "agentic_prereg_claude_units_v1.yaml"
FAULT_OPUS = PREREG / "agentic_prereg_claude_faults_opus_v1.yaml"
COMMIT = "0" * 40
OPUS, FABLE = "claude-opus-5-5", "claude-fable-5-1"
SWITCH = {"after_block": 2, "recorded_at": "2026-10-10T00:00:00+00:00",
          "unchanged": ["binary", "flags", "environment_allowlist", "prompts", "budgets"]}
#: Invented identity values a real ``claude auth status --json`` would carry.
IDENTITY = {"email": "invented-person@example.invalid", "orgId": "invented-org-id",
            "orgName": "Invented Org", "accountUuid": "invented-account"}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def first(config: dict, arm: str, group: str = "primary") -> dict:
    return next(t for t in launcher.sequenced_plan(config, "all")
                if t["arm"] == arm and t["model_group"] == group and t["replicate"] == 0)


def _profile(base: Path, name: str) -> Path:
    profile = base / name
    (profile / "projects").mkdir(parents=True)
    (profile / ".claude.json").write_text("{}")
    return profile


@pytest.fixture
def setup(tmp_path):
    """A results root, one clean dedicated profile per model and a policy naming them."""
    opus_dir, fable_dir = _profile(tmp_path, "opus-profile"), _profile(tmp_path, "fable-profile")
    policy = copy.deepcopy(launcher.load_policy())
    policy["auth"]["config_dirs"] = {OPUS: str(opus_dir), FABLE: str(fable_dir)}
    return {"root": tmp_path / "root", "opus": opus_dir.resolve(),
            "fable": fable_dir.resolve(), "policy": policy}


def _receipt(config: dict, order: int, profile: Path, policy: dict, **extra) -> dict:
    block = next(b for b in config["execution_sequence"]["blocks"] if b["order"] == order)
    receipt = {
        "schema_version": 1, "cohort": block["cohort"], "block_order": order,
        "model_group": block["model_group"], "model": block["model"], "tag_commit": COMMIT,
        "claude_config_dir": str(profile.resolve()), "model_calls": 0,
        "inventory_verified": True, "session_tree_empty": True,
        "binary": {"path": str(Path(policy["binary"]["pinned_copy"]).expanduser()),
                   "sha256": policy["binary"]["sha256"],
                   "version_output": policy["binary"]["version_output"]},
        "auth_status_redacted": {"loggedIn": True, "authMethod": "claude.ai",
                                 "apiProvider": "firstParty"},
        "recorded_at": "2026-10-10T00:00:00+00:00",
    }
    receipt.update(extra)
    return receipt


def _write(root: Path, config: dict, receipt: dict) -> None:
    path = launcher.activation_path(config, receipt["block_order"], root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt))


def _register(root: Path, config: dict) -> Path:
    return root / config["paths"]["results"] / "run_register.jsonl"


def _prefix_sha256(path: Path, lines: int) -> str:
    data = b"".join(path.read_bytes().splitlines(keepends=True)[:lines])
    return hashlib.sha256(data).hexdigest()


def _run_block_1(tmp_path: Path, setup: dict, config: dict) -> list[dict]:
    """Two real retained Opus ladder attempts (fake CLI), as block 1 leaves them."""
    fake = write_fake_cli(tmp_path / "bin", {"calls": [["list_evidence", {}]]})
    previous: list[dict] = []
    code = launcher.run_batch(config, [first(config, "L1"), first(config, "L2")], COMMIT,
                              root=setup["root"], executable=fake, config_dir=setup["opus"],
                              previous=previous, register=_register(setup["root"], config),
                              recheck=lambda: None, activation=lambda trial: None)
    assert code == 0, previous
    assert [r["status"] for r in previous] == ["VALID", "VALID"]
    return previous


def _prior(setup: dict, config: dict, records: int) -> dict:
    return {"after_blocks": [1], "register_records": records,
            "register_sha256": _prefix_sha256(_register(setup["root"], config), records),
            "session_dirs": records, "all_accounted": True}


def _check(setup: dict, config: dict, trial: dict, profile: Path) -> dict:
    return launcher.require_activation(config, trial, COMMIT, profile, root=setup["root"],
                                       policy=setup["policy"])


# ---------------------------------------------------------------------------
# #1329: the later block of a cohort activates over the earlier block's sessions.
# ---------------------------------------------------------------------------

def test_block_3_activates_over_block_1s_retained_sessions(tmp_path, setup):
    units = load(LADDER)
    _run_block_1(tmp_path, setup, units)
    receipt = _receipt(units, 3, setup["fable"], setup["policy"], session_tree_empty=False,
                       prior_sessions=_prior(setup, units, 2), account_switch=SWITCH)
    _write(setup["root"], units, receipt)
    assert _check(setup, units, first(units, "L1", "secondary"), setup["fable"]) == receipt


def test_block_3_cannot_attest_an_empty_tree_over_block_1s_attempts(tmp_path, setup):
    units = load(LADDER)
    _run_block_1(tmp_path, setup, units)
    fable = first(units, "L1", "secondary")
    _write(setup["root"], units,
           _receipt(units, 3, setup["fable"], setup["policy"], account_switch=SWITCH))
    with pytest.raises(ValueError, match="session tree"):
        _check(setup, units, fable, setup["fable"])
    claimed_empty = _receipt(units, 3, setup["fable"], setup["policy"], account_switch=SWITCH,
                             prior_sessions=_prior(setup, units, 2))
    _write(setup["root"], units, claimed_empty)
    with pytest.raises(ValueError, match="session tree"):
        _check(setup, units, fable, setup["fable"])


def test_block_3_receipt_must_account_for_every_earlier_attempt(tmp_path, setup):
    units = load(LADDER)
    _run_block_1(tmp_path, setup, units)
    fable = first(units, "L1", "secondary")
    for change in ({"register_records": 1, "session_dirs": 1},
                   {"after_blocks": [2]},
                   {"all_accounted": False},
                   {"session_dirs": 3},
                   {"register_sha256": "0" * 64}):
        prior = {**_prior(setup, units, 2), **change}
        if "register_records" in change:
            prior["register_sha256"] = _prefix_sha256(_register(setup["root"], units), 1)
        _write(setup["root"], units,
               _receipt(units, 3, setup["fable"], setup["policy"], session_tree_empty=False,
                        prior_sessions=prior, account_switch=SWITCH))
        with pytest.raises(ValueError, match="session tree"):
            _check(setup, units, fable, setup["fable"])


def test_block_3_receipt_pins_the_earlier_register_prefix(tmp_path, setup):
    units = load(LADDER)
    rows = _run_block_1(tmp_path, setup, units)
    fable = first(units, "L1", "secondary")
    register = _register(setup["root"], units)
    _write(setup["root"], units,
           _receipt(units, 3, setup["fable"], setup["policy"], session_tree_empty=False,
                    prior_sessions=_prior(setup, units, 2), account_switch=SWITCH))
    # Block 3's own attempts append after the recorded prefix; that keeps passing.
    register.write_text(register.read_text() + json.dumps(
        {**rows[0], "model_group": "secondary", "run_id": "later"}) + "\n")
    _check(setup, units, fable, setup["fable"])
    # Rewriting an earlier block's record breaks the recorded prefix.
    lines = register.read_text().splitlines(keepends=True)
    lines[0] = lines[0].replace('"VALID"', '"REFUSAL"', 1)
    register.write_text("".join(lines))
    with pytest.raises(ValueError, match="session tree"):
        _check(setup, units, fable, setup["fable"])


def test_the_prior_prefix_may_hold_only_the_earlier_blocks_attempts(tmp_path, setup):
    units = load(LADDER)
    rows = _run_block_1(tmp_path, setup, units)
    register = _register(setup["root"], units)
    lines = register.read_text().splitlines(keepends=True)
    lines[1] = json.dumps({**rows[1], "model_group": "secondary"}) + "\n"
    register.write_text("".join(lines))
    _write(setup["root"], units,
           _receipt(units, 3, setup["fable"], setup["policy"], session_tree_empty=False,
                    prior_sessions=_prior(setup, units, 2), account_switch=SWITCH))
    with pytest.raises(ValueError, match="session tree"):
        _check(setup, units, first(units, "L1", "secondary"), setup["fable"])


def test_the_first_block_of_a_cohort_still_requires_an_empty_tree(setup):
    units = load(LADDER)
    opus = first(units, "L1")
    _write(setup["root"], units, _receipt(units, 1, setup["opus"], setup["policy"]))
    _check(setup, units, opus, setup["opus"])
    for extra in ({"session_tree_empty": False},
                  {"prior_sessions": {"after_blocks": [], "register_records": 0,
                                      "register_sha256": hashlib.sha256(b"").hexdigest(),
                                      "session_dirs": 0, "all_accounted": True}}):
        _write(setup["root"], units, _receipt(units, 1, setup["opus"], setup["policy"], **extra))
        with pytest.raises(ValueError, match="session tree"):
            _check(setup, units, opus, setup["opus"])


# ---------------------------------------------------------------------------
# #1330: a block runs only in the dedicated config dir registered for its model.
# ---------------------------------------------------------------------------

def test_activation_binds_each_block_to_its_models_registered_config_dir(setup):
    units = load(LADDER)
    opus, fable = first(units, "L1"), first(units, "L1", "secondary")
    _write(setup["root"], units, _receipt(units, 1, setup["fable"], setup["policy"]))
    with pytest.raises(ValueError, match="registered config dir"):
        _check(setup, units, opus, setup["fable"])
    _write(setup["root"], units, _receipt(units, 3, setup["opus"], setup["policy"],
                                          account_switch=SWITCH))
    with pytest.raises(ValueError, match="registered config dir"):
        _check(setup, units, fable, setup["opus"])


def test_run_mode_refuses_another_models_config_dir_before_any_gate(setup, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a later gate was reached")

    monkeypatch.setattr(launcher, "load_policy", lambda path=None: setup["policy"])
    monkeypatch.setattr(launcher, "check_frozen_protocol", refuse)
    for argv in (["--model-group", "primary", "--claude-config-dir", str(setup["fable"])],
                 ["--model-group", "secondary", "--claude-config-dir", str(setup["opus"])]):
        with pytest.raises(ValueError, match="registered config dir"):
            launcher.main(["--config", str(LADDER), "--run", *argv])
    # The ladder holds both models, so a run must name the one its config dir serves.
    with pytest.raises(ValueError, match="one model"):
        launcher.main(["--config", str(LADDER), "--run",
                       "--claude-config-dir", str(setup["opus"])])
    # A fault cohort has one model; its own dir passes this gate and reaches the next.
    with pytest.raises(AssertionError, match="later gate"):
        launcher.main(["--config", str(FAULT_OPUS), "--run",
                       "--claude-config-dir", str(setup["opus"])])


# ---------------------------------------------------------------------------
# #1331: the recorder verifies what it attests and never overwrites a receipt.
# ---------------------------------------------------------------------------

def _pinned(tmp_path: Path, setup: dict, config: dict, status: dict | None = None) -> Path:
    """A stand-in pinned binary answering ``--version`` and ``auth status --json``."""
    directory = tmp_path / "pinned"
    directory.mkdir(exist_ok=True)
    (directory / "status.json").write_text(json.dumps(
        status if status is not None else {"loggedIn": True, "authMethod": "claude.ai",
                                           "apiProvider": "firstParty",
                                           "subscriptionType": "max", **IDENTITY}))
    binary = directory / "claude"
    binary.write_text(
        "#!/bin/sh\n"
        "case \"$1\" in\n"
        "  --version) echo '2.1.292 (Claude Code)' ;;\n"
        f"  auth) env > '{directory / 'auth_env.txt'}'; cat '{directory / 'status.json'}' ;;\n"
        "  *) echo \"unexpected arguments: $*\" >&2; exit 64 ;;\n"
        "esac\n")
    binary.chmod(0o755)
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    config["execution"].update(cli_pinned_copy=str(binary), cli_sha256=digest)
    setup["policy"]["binary"].update(pinned_copy=str(binary), sha256=digest)
    return binary


def _record(setup: dict, config: dict, order: int, profile: Path, **kwargs) -> Path:
    return launcher.record_activation(config, order, root=setup["root"], config_dir=profile,
                                      policy=setup["policy"], verify_protocol=lambda: COMMIT,
                                      **kwargs)


def test_recorder_writes_a_verified_zero_call_receipt_for_block_1(tmp_path, setup,
                                                                    monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-invented")
    units = load(LADDER)
    _pinned(tmp_path, setup, units)
    path = _record(setup, units, 1, setup["opus"])
    receipt = json.loads(path.read_text())
    assert receipt["session_tree_empty"] is True and "prior_sessions" not in receipt
    assert receipt["model_calls"] == 0 and receipt["inventory_verified"] is True
    assert receipt["claude_config_dir"] == str(setup["opus"])
    assert receipt["auth_status_redacted"] == {"loggedIn": True, "authMethod": "claude.ai",
                                               "apiProvider": "firstParty",
                                               "subscriptionType": "max"}
    assert sorted(receipt["auth_status_redacted_keys"]) == sorted(IDENTITY)
    text = path.read_text()
    assert not any(value in text for value in IDENTITY.values())
    env = (tmp_path / "pinned" / "auth_env.txt").read_text()
    assert f"CLAUDE_CONFIG_DIR={setup['opus']}" in env and "ANTHROPIC_API_KEY" not in env
    # The recorded receipt is the one the launcher accepts before every block-1 session.
    assert _check(setup, units, first(units, "L1"), setup["opus"]) == receipt
    # It is never overwritten.
    with pytest.raises(ValueError, match="already exists"):
        _record(setup, units, 1, setup["opus"])
    assert json.loads(path.read_text()) == receipt


def _settle(setup: dict, config: dict, group: str, status: str = "VALID") -> None:
    """Register every slot of one block as settled, each with a retained session dir."""
    rows: list[dict] = []
    for trial in launcher.filter_plan(launcher.trial_plan(config, "all"), model_group=group):
        run_id = f"run-{group}-{len(rows):03d}"
        work = Path(config["paths"]["results"]) / "sessions" / run_id
        (setup["root"] / work).mkdir(parents=True)
        rows.append({**trial, "trial_key": _trial_key(trial), "status": status,
                     "run_id": run_id, "session_id": f"session-{group}-{len(rows):03d}",
                     "cohort": config["prereg_id"], "work_path": str(work),
                     "prereg_commit": COMMIT, "model": config["models"][group],
                     "artifacts": {}})
        (setup["root"] / work / "record.json").write_text(json.dumps(rows[-1]))
    register = _register(setup["root"], config)
    register.parent.mkdir(parents=True, exist_ok=True)
    with register.open("a") as stream:
        stream.writelines(json.dumps(row) + "\n" for row in rows)


def test_recorder_accounts_for_block_1_when_activating_block_3(tmp_path, setup):
    units, opus_faults = load(LADDER), load(FAULT_OPUS)
    _pinned(tmp_path, setup, units)
    _settle(setup, units, "primary")
    with pytest.raises(ValueError, match="unsettled"):
        _record(setup, units, 3, setup["fable"], account_switch=True)
    _settle(setup, opus_faults, "primary")
    with pytest.raises(ValueError, match="account switch"):
        _record(setup, units, 3, setup["fable"])
    # The switch record claims the binary and every fixed input stayed the same; that
    # needs block 2's receipt on the same tag commit and binary.
    with pytest.raises(ValueError, match="no activation receipt"):
        _record(setup, units, 3, setup["fable"], account_switch=True)
    other_tag = _receipt(opus_faults, 2, setup["opus"], setup["policy"], tag_commit="1" * 40)
    _write(setup["root"], opus_faults, other_tag)
    with pytest.raises(ValueError, match="another tag or binary"):
        _record(setup, units, 3, setup["fable"], account_switch=True)
    _write(setup["root"], opus_faults, _receipt(opus_faults, 2, setup["opus"], setup["policy"]))
    receipt = json.loads(_record(setup, units, 3, setup["fable"],
                                 account_switch=True).read_text())
    assert receipt["session_tree_empty"] is False
    assert receipt["prior_sessions"] == _prior(setup, units, 20)
    assert receipt["account_switch"]["after_block"] == 2
    assert _check(setup, units, first(units, "L1", "secondary"), setup["fable"]) == receipt


@pytest.mark.parametrize("problem", ["unaccounted session", "own block started",
                                     "stray transcript", "logged out", "other model dir",
                                     "switch on block 1"])
def test_recorder_refuses_what_it_cannot_attest(tmp_path, setup, problem):
    units = load(LADDER)
    _pinned(tmp_path, setup, units,
            status={"loggedIn": False} if problem == "logged out" else None)
    order, profile, kwargs = 1, setup["opus"], {}
    if problem == "unaccounted session":
        (setup["root"] / units["paths"]["results"] / "sessions" / "orphan").mkdir(parents=True)
    elif problem == "own block started":
        _settle(setup, units, "primary", status="INVALID_OUTPUT")
    elif problem == "stray transcript":
        project = setup["opus"] / "projects" / "-probe-cwd"
        project.mkdir()
        (project / "11111111-1111-4111-8111-111111111111.jsonl").write_text("{}\n")
    elif problem == "other model dir":
        profile = setup["fable"]
    elif problem == "switch on block 1":
        kwargs = {"account_switch": True}
    with pytest.raises(ValueError):
        _record(setup, units, order, profile, **kwargs)
    assert not launcher.activation_path(units, 1, root=setup["root"]).exists()


def test_recorder_accepts_transcripts_of_registered_earlier_sessions(tmp_path, setup):
    units, opus_faults = load(LADDER), load(FAULT_OPUS)
    _pinned(tmp_path, setup, opus_faults)
    _settle(setup, units, "primary")
    # Block 1's native transcripts stay in the Opus profile; they are registered sessions.
    project = setup["opus"] / "projects" / "-counted-cwd"
    project.mkdir()
    for row in (json.loads(line) for line in
                _register(setup["root"], units).read_text().splitlines()):
        (project / f"{row['session_id']}.jsonl").write_text("{}\n")
    receipt = json.loads(_record(setup, opus_faults, 2, setup["opus"]).read_text())
    assert receipt["session_tree_empty"] is True and "prior_sessions" not in receipt


# ---------------------------------------------------------------------------
# Pre-tag review (#1336): the registered login is pinned, receipts are enforced as
# recorded, the register prefix and the results tree admit no stray entries, and no
# batch can start a session without the activation check.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("change", [{"authMethod": "api_key"}, {"authMethod": "oauth_token"},
                                    {"apiProvider": "bedrock"},
                                    {"apiKeySource": "ANTHROPIC_API_KEY"},
                                    {"configDirectory": "/invented/other-profile"}])
def test_recorder_requires_the_registered_subscription_login(tmp_path, setup, change):
    units = load(LADDER)
    _pinned(tmp_path, setup, units, status={
        "loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
        "subscriptionType": "max", "configDirectory": str(setup["opus"]), **IDENTITY,
        **change})
    with pytest.raises(ValueError, match="registered subscription login|config dir"):
        _record(setup, units, 1, setup["opus"])
    assert not launcher.activation_path(units, 1, root=setup["root"]).exists()


def test_recorder_accepts_the_config_dir_the_cli_reports(tmp_path, setup):
    units = load(LADDER)
    _pinned(tmp_path, setup, units, status={
        "loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
        "subscriptionType": "max", "configDirectory": str(setup["opus"]),
        "projectsDirectory": str(setup["opus"] / "projects"), **IDENTITY})
    receipt = json.loads(_record(setup, units, 1, setup["opus"]).read_text())
    assert "configDirectory" in receipt["auth_status_redacted_keys"]


@pytest.mark.parametrize("auth", [
    {"loggedIn": False, "authMethod": "claude.ai", "apiProvider": "firstParty"},
    {"loggedIn": True, "authMethod": "api_key", "apiProvider": "firstParty"},
    {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "vertex"},
    {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
     "email": IDENTITY["email"]},
    {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty",
     "subscriptionType": {"nested": "invented"}},
])
def test_require_activation_enforces_the_recorded_login(setup, auth):
    units = load(LADDER)
    _write(setup["root"], units, _receipt(units, 1, setup["opus"], setup["policy"],
                                          auth_status_redacted=auth))
    with pytest.raises(ValueError, match="auth status"):
        _check(setup, units, first(units, "L1"), setup["opus"])


def test_a_blank_register_line_cannot_shift_the_prefix_pin(tmp_path, setup):
    units = load(LADDER)
    _run_block_1(tmp_path, setup, units)
    register = _register(setup["root"], units)
    lines = register.read_text().splitlines(keepends=True)
    receipt = _receipt(units, 3, setup["fable"], setup["policy"], session_tree_empty=False,
                       prior_sessions=_prior(setup, units, 2), account_switch=SWITCH)
    _write(setup["root"], units, receipt)
    register.write_text(lines[0] + "\n" + "".join(lines[1:]))
    with pytest.raises(ValueError, match="blank"):
        launcher.register_prefix_sha256(register, 2)
    with pytest.raises(ValueError, match="blank"):
        _check(setup, units, first(units, "L1", "secondary"), setup["fable"])


def test_a_stray_file_in_the_results_tree_is_not_an_empty_tree(tmp_path, setup):
    units = load(LADDER)
    _pinned(tmp_path, setup, units)
    sessions = setup["root"] / units["paths"]["results"] / "sessions"
    sessions.mkdir(parents=True)
    (sessions / "stray-session-record.json").write_text("{}")
    with pytest.raises(ValueError, match="session tree"):
        _record(setup, units, 1, setup["opus"])
    assert not launcher.activation_path(units, 1, root=setup["root"]).exists()


def test_run_batch_has_no_session_without_an_activation_check():
    import inspect

    parameter = inspect.signature(launcher.run_batch).parameters["activation"]
    assert parameter.default is inspect.Parameter.empty


def test_require_activation_refuses_a_recorded_api_key_source(setup):
    units = load(LADDER)
    _write(setup["root"], units, _receipt(units, 1, setup["opus"], setup["policy"],
                                          auth_status_redacted_keys=["apiKeySource", "email"]))
    with pytest.raises(ValueError, match="auth status"):
        _check(setup, units, first(units, "L1"), setup["opus"])


def test_the_recorder_checks_the_same_cohorts_earlier_block_against_its_records(tmp_path,
                                                                                setup):
    units, opus_faults = load(LADDER), load(FAULT_OPUS)
    _pinned(tmp_path, setup, units)
    _settle(setup, units, "primary")
    _settle(setup, opus_faults, "primary")
    _write(setup["root"], opus_faults, _receipt(opus_faults, 2, setup["opus"], setup["policy"]))
    register = _register(setup["root"], units)
    rows = [json.loads(line) for line in register.read_text().splitlines()]
    rows[0]["status"] = "REFUSAL"
    register.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(ValueError, match="retained record"):
        _record(setup, units, 3, setup["fable"], account_switch=True)



# ---------------------------------------------------------------------------
# #1357: the launcher applies registration's receipt rules, from the policy.
# ---------------------------------------------------------------------------

def test_require_activation_refuses_a_receipt_recorded_after_the_blocks_first_attempt(setup):
    units = load(LADDER)
    trial = first(units, "L1")
    _write(setup["root"], units, _receipt(units, 1, setup["opus"], setup["policy"],
                                          recorded_at="2026-10-11T00:00:00+00:00"))
    earlier = {**trial, "status": "VALID", "started_at": "2026-10-10T12:00:00+00:00"}
    other_block = {**first(units, "L1", group="secondary"), "status": "VALID",
                   "started_at": "2026-10-10T12:00:00+00:00"}
    launcher.require_activation(units, trial, COMMIT, setup["opus"], root=setup["root"],
                                policy=setup["policy"], records=[other_block])
    with pytest.raises(ValueError, match="recorded after"):
        launcher.require_activation(units, trial, COMMIT, setup["opus"], root=setup["root"],
                                    policy=setup["policy"], records=[earlier])


def test_the_forbidden_auth_status_keys_come_from_the_policy(setup):
    units = load(LADDER)
    policy = copy.deepcopy(setup["policy"])
    policy["auth"]["status_forbidden_keys"] = [*policy["auth"]["status_forbidden_keys"],
                                               "organizationRole"]
    _write(setup["root"], units, _receipt(units, 1, setup["opus"], policy,
                                          auth_status_redacted_keys=["organizationRole"]))
    with pytest.raises(ValueError, match="auth status"):
        launcher.require_activation(units, first(units, "L1"), COMMIT, setup["opus"],
                                    root=setup["root"], policy=policy)

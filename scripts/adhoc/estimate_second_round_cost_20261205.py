"""Estimate what a second fault round would cost per model, and how many scorable answers it would return.

Purpose: the redesign's cost claims were guesses and its order for cutting models rested on a wrong reading of the model
         tiers. This script rebuilds both from what the first round measured (tokens, recorded list-price cost, and the
         share of attempts that gave a valid answer) and from the prices the model gateway publishes.
Inputs:  --by-status FILE written by estimate_fault_round_tokens_20261205.py; --prices FILE written by
         list_gateway_model_prices_20261205.py; --design DIR with faults_v2.json (cases, arms, runs, unscorable arms).
Outputs: --output FILE (JSON) and a table on stdout. Per model: planned attempts per arm, estimated cost, the basis of
         each figure (measured, or which assumption), expected valid answers if the first round's valid share repeats,
         and cost per expected valid answer. A figure with no measurement behind it says so.
Method:  Claude models: the cost Claude Code recorded per attempt in the first round (list price), all statuses pooled,
         so it already includes attempts that ended in a refusal. Codex model: mean tokens per attempt at the gateway's
         price, every input token at the full input price (the register records no cached share, so this is an upper
         limit). gpt-5.6-sol ran no fault trial: the Codex model's tokens at its own price (assumption).
         Sonnet 4.5 ran no fault trial: L2 from the pooled valid Claude Code attempts' tokens at its price; L0 and L3
         bracketed between the Claude Code attempts of that arm (all refused or invalid: a lower limit) and the Codex
         model's tokens (uncached: an upper limit). Its valid share is unknown.
Serves:  the second-round revision the owner approved on 2026-12-05 (proposal outside the repository). Date: 2026-12-05.
Usage:   uv run python scripts/adhoc/estimate_second_round_cost_20261205.py --by-status FILE --prices FILE --design DIR --output FILE
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

PRICE_KEYS = {"input_tokens": "input_cost_per_token", "output_tokens": "output_cost_per_token",
              "cache_read_input_tokens": "cache_read_input_token_cost", "cache_creation_input_tokens": "cache_creation_input_token_cost"}
GATEWAY_ID = {"gpt-6-astra": "openai/gpt-6-astra", "gpt-5.6-sol": "openai/gpt-5.6-sol", "claude-sonnet-4-5": "amazon/claude-sonnet-4-5"}
CLAUDE = ("claude-opus-5-5", "claude-fable-5-1")


def priced(tokens: dict, price: dict) -> float:
    """Cost of a token profile at a price list."""
    return sum(tokens.get(field, 0) * price.get(key, 0) for field, key in PRICE_KEYS.items())


def pooled_mean(parts: list[dict]) -> dict:
    """Attempt-weighted mean token profile of several groups."""
    attempts = sum(part["attempts"] for part in parts)
    fields = {field for part in parts for field in part["total"]}
    return {field: sum(part["total"].get(field, 0) for part in parts) / attempts for field in fields} if attempts else {}


def main() -> int:
    """Build and save the estimate."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--by-status", type=Path, required=True)
    parser.add_argument("--prices", type=Path, required=True)
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    measured = {(row["model"], row["arm"]): row for row in json.loads(args.by_status.read_text(encoding="utf-8"))}
    prices = {row["id"]: row["costs"] for row in json.loads(args.prices.read_text(encoding="utf-8"))["rows"]}
    design = json.loads((args.design / "faults_v2.json").read_text(encoding="utf-8"))
    runs = design["runs_per_model_arm_case"]
    planned = {arm: runs * sum(arm not in case.get("unscorable_arms", []) for case in design["cases"]) for arm in design["arms"]}

    models: dict[str, dict] = {}
    for model in CLAUDE:
        arms = {}
        for arm, attempts in planned.items():
            row = measured[(model, arm)]
            valid_part = row["by_status"].get("VALID")
            arms[arm] = {"planned_attempts": attempts, "cost_per_attempt": row["cost_usd_list_mean"], "basis": "measured, all statuses, list price",
                         "cost": round(attempts * row["cost_usd_list_mean"], 2), "first_round_valid_share": row["valid_share"],
                         "expected_valid": round(attempts * row["valid_share"], 1),
                         "cost_per_attempt_when_valid": valid_part["cost_usd_list_mean"] if valid_part else "not measured"}
        models[model] = {"arms": arms}

    codex = {arm: measured[("gpt-6-astra", arm)] for arm in planned}
    for model, basis in (("gpt-6-astra", "measured tokens at the gateway price; input uncached (upper limit)"),
                         ("gpt-5.6-sol", "ASSUMED: gpt-6-astra's tokens at this model's gateway price; it ran no fault trial")):
        price = prices[GATEWAY_ID[model]]
        arms = {}
        for arm, attempts in planned.items():
            each = priced(codex[arm]["mean_per_attempt"], price)
            share = codex[arm]["valid_share"] if model == "gpt-6-astra" else None
            arms[arm] = {"planned_attempts": attempts, "cost_per_attempt": round(each, 3), "basis": basis, "cost": round(attempts * each, 2),
                         "first_round_valid_share": share if share is not None else "not measured for fault trials",
                         "expected_valid": round(attempts * share, 1) if share is not None else "not measured"}
        models[model] = {"arms": arms}

    price = prices[GATEWAY_ID["claude-sonnet-4-5"]]
    arms = {}
    for arm, attempts in planned.items():
        valid_parts = [measured[(model, arm)]["by_status"]["VALID"] for model in CLAUDE if "VALID" in measured[(model, arm)]["by_status"]]
        valid_attempts = sum(part["attempts"] for part in valid_parts)
        high = priced(codex[arm]["mean_per_attempt"], price)
        if valid_attempts >= 5:
            each = priced(pooled_mean(valid_parts), price)
            arms[arm] = {"planned_attempts": attempts, "cost_per_attempt": round(each, 3), "cost": round(attempts * each, 2),
                         "basis": f"ASSUMED: tokens of the {valid_attempts} valid Claude Code attempts of this arm at this model's gateway price"}
        else:
            low = priced(pooled_mean([measured[(model, arm)] for model in CLAUDE]), price)
            arms[arm] = {"planned_attempts": attempts, "cost_per_attempt": [round(low, 3), round(high, 3)],
                         "cost": [round(attempts * low, 2), round(attempts * high, 2)],
                         "basis": "ASSUMED bracket: Claude Code attempts of this arm (nearly all refused: lower limit) to gpt-6-astra's tokens "
                                  "uncached (upper limit), at this model's gateway price"}
        arms[arm]["first_round_valid_share"] = "not measured: this model ran no trial"
        arms[arm]["expected_valid"] = "not measured"
    models["claude-sonnet-4-5 (gateway)"] = {"arms": arms}

    for name, model in models.items():
        costs = [arm["cost"] for arm in model["arms"].values()]
        low = sum(cost[0] if isinstance(cost, list) else cost for cost in costs)
        high = sum(cost[1] if isinstance(cost, list) else cost for cost in costs)
        valid = [arm["expected_valid"] for arm in model["arms"].values()]
        model["planned_attempts"] = sum(arm["planned_attempts"] for arm in model["arms"].values())
        model["cost_total"] = round(low, 2) if low == high else [round(low, 2), round(high, 2)]
        model["cost_share_of_L3"] = round((model["arms"]["L3"]["cost"] if not isinstance(model["arms"]["L3"]["cost"], list) else model["arms"]["L3"]["cost"][1]) / high, 2)
        if all(isinstance(v, (int, float)) for v in valid):
            model["expected_valid"] = round(sum(valid), 1)
            model["cost_per_expected_valid"] = round(high / sum(valid), 2) if sum(valid) else "no valid answer expected"
        else:
            model["expected_valid"] = "not measured"
            model["cost_per_expected_valid"] = "not measured"
        print(f"{name:28} attempts {model['planned_attempts']:3}  cost {model['cost_total']!s:18} L3 share {model['cost_share_of_L3']:.2f}  "
              f"expected valid {model['expected_valid']!s:12} cost per expected valid {model['cost_per_expected_valid']}")

    result = {"made_by": "scripts/adhoc/estimate_second_round_cost_20261205.py", "planned_attempts_per_model_by_arm": planned,
              "prices_from": {name: GATEWAY_ID[name] for name in GATEWAY_ID}, "currency": "USD", "models": models}
    args.output.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any


def session_contribution(session: dict[str, Any]) -> float:
    hit = 1.0 if session.get("hit") else 0.0
    reciprocal_rank = float(session.get("reciprocal_rank", 0.0) or 0.0)
    turn = session.get("first_hit_turn")
    scored_turn = 11.0 if turn is None else float(turn)
    efficiency = max(0.0, min(1.0, (11.0 - scored_turn) / 10.0))
    return 0.50 * hit + 0.30 * reciprocal_rank + 0.20 * efficiency


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(len(ordered) - 1, lower + 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def compare(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    bootstrap_iterations: int = 10000,
    seed: int = 20260830,
    gate_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    gate_config = gate_config or {}
    score_config = gate_config.get("paired_score") or {}
    scenario_config = gate_config.get("scenario_protection") or {}
    engineering_config = gate_config.get("engineering") or {}
    confidence = float(score_config.get("confidence", 0.95))
    minimum_ci_lower = float(score_config.get("minimum_ci_lower", 0.0))
    maximum_scenario_drop = float(
        scenario_config.get("maximum_hit_rate_at_10_drop", 0.01)
    )
    baseline_sessions = {item["sample_id"]: item for item in baseline["sessions"]}
    candidate_sessions = {item["sample_id"]: item for item in candidate["sessions"]}
    if baseline_sessions.keys() != candidate_sessions.keys():
        raise ValueError("baseline and candidate must contain identical sample IDs")
    sample_ids = sorted(baseline_sessions)
    deltas = [
        session_contribution(candidate_sessions[sample_id])
        - session_contribution(baseline_sessions[sample_id])
        for sample_id in sample_ids
    ]
    mean_delta = sum(deltas) / max(1, len(deltas))
    rng = random.Random(seed)
    bootstrap = [
        sum(deltas[rng.randrange(len(deltas))] for _ in deltas) / len(deltas)
        for _ in range(bootstrap_iterations)
    ] if deltas else [0.0]

    grouped: dict[str, list[str]] = defaultdict(list)
    for sample_id in sample_ids:
        grouped[str(baseline_sessions[sample_id]["scenario_type"])].append(sample_id)
    scenario_checks: list[dict[str, Any]] = []
    for scenario, identifiers in sorted(grouped.items()):
        baseline_hit = sum(int(baseline_sessions[item]["hit"]) for item in identifiers) / len(identifiers)
        candidate_hit = sum(int(candidate_sessions[item]["hit"]) for item in identifiers) / len(identifiers)
        delta = candidate_hit - baseline_hit
        scenario_checks.append({
            "scenario": scenario,
            "baseline_hit_rate_at_10": round(baseline_hit, 6),
            "candidate_hit_rate_at_10": round(candidate_hit, 6),
            "delta": round(delta, 6),
            "minimum_allowed_delta": -maximum_scenario_drop,
            "passed": delta >= -maximum_scenario_drop - 1e-12,
        })

    baseline_engineering = baseline.get("engineering") or {}
    candidate_engineering = candidate.get("engineering") or {}
    baseline_p95 = float(baseline_engineering.get("p95_latency_ms", 0.0) or 0.0)
    candidate_p95 = float(candidate_engineering.get("p95_latency_ms", 0.0) or 0.0)
    latency_limit = max(
        float(engineering_config.get("minimum_p95_latency_limit_ms", 1000.0)),
        baseline_p95 * float(engineering_config.get("maximum_p95_latency_ratio", 1.25)),
    )
    baseline_errors = float(baseline_engineering.get("exception_rate", 0.0) or 0.0)
    candidate_errors = float(candidate_engineering.get("exception_rate", 0.0) or 0.0)
    baseline_tokens = int((baseline.get("reported_token_usage") or {}).get("total_tokens", 0) or 0)
    candidate_tokens = int((candidate.get("reported_token_usage") or {}).get("total_tokens", 0) or 0)
    maximum_error_increase = float(
        engineering_config.get("maximum_exception_rate_increase", 0.001)
    )
    maximum_token_ratio = float(engineering_config.get("maximum_token_ratio", 1.0))
    token_limit = int(baseline_tokens * maximum_token_ratio)
    engineering_checks = {
        "p95_latency_ms": {
            "baseline": baseline_p95,
            "candidate": candidate_p95,
            "maximum": round(latency_limit, 6),
            "passed": candidate_p95 <= latency_limit,
        },
        "exception_rate": {
            "baseline": baseline_errors,
            "candidate": candidate_errors,
            "maximum": baseline_errors + maximum_error_increase,
            "passed": candidate_errors <= baseline_errors + maximum_error_increase,
        },
        "total_tokens": {
            "baseline": baseline_tokens,
            "candidate": candidate_tokens,
            "maximum": token_limit,
            "passed": candidate_tokens <= token_limit,
        },
    }
    tail = (1.0 - confidence) / 2.0
    lower = percentile(bootstrap, tail)
    upper = percentile(bootstrap, 1.0 - tail)
    ci_passed = lower > minimum_ci_lower
    scenario_passed = all(item["passed"] for item in scenario_checks)
    engineering_passed = all(item["passed"] for item in engineering_checks.values())
    return {
        "accepted": ci_passed and scenario_passed and engineering_passed,
        "paired_technical_score": {
            "sample_count": len(deltas),
            "mean_delta": round(mean_delta, 8),
            "confidence": confidence,
            "ci_lower": round(lower, 8),
            "ci_upper": round(upper, 8),
            "bootstrap_iterations": bootstrap_iterations,
            "seed": seed,
            "minimum_ci_lower": minimum_ci_lower,
            "passed": ci_passed,
        },
        "scenario_hit_rate_checks": scenario_checks,
        "engineering_checks": engineering_checks,
        "state_audit_f1_delta": {
            field: round(
                float((candidate.get("state_audit") or {}).get(field, {}).get("f1", 0.0))
                - float((baseline.get("state_audit") or {}).get(field, {}).get("f1", 0.0)),
                6,
            )
            for field in ("category", "must", "prefer", "exclude", "override", "no_preference")
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Paired dynamic-result bootstrap and safety gate")
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--bootstrap-iterations", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20260830)
    parser.add_argument("--config", default="config/generalization_gate.json")
    args = parser.parse_args()
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    candidate = json.loads(Path(args.candidate).read_text(encoding="utf-8"))
    config_path = Path(args.config)
    gate_config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    score_config = gate_config.get("paired_score") or {}
    bootstrap_iterations = args.bootstrap_iterations
    seed = args.seed
    if args.bootstrap_iterations == 10000:
        bootstrap_iterations = int(score_config.get("bootstrap_iterations", bootstrap_iterations))
    if args.seed == 20260830:
        seed = int(score_config.get("seed", seed))
    report = compare(baseline, candidate, bootstrap_iterations, seed, gate_config)
    report["gate_config"] = str(config_path)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["accepted"] else 2)


if __name__ == "__main__":
    main()

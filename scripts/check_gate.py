from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected an object in {path}")
    return value


def nested_number(payload: dict[str, Any], dotted_path: str) -> float:
    current: Any = payload
    for part in dotted_path.split("."):
        if not isinstance(current, dict) or part not in current:
            raise KeyError(f"Missing metric: {dotted_path}")
        current = current[part]
    if isinstance(current, bool) or not isinstance(current, (int, float)):
        raise TypeError(f"Metric is not numeric: {dotted_path}")
    return float(current)


def threshold_checks(
    result: dict[str, Any],
    minimum: dict[str, float],
    maximum: dict[str, float],
) -> tuple[list[dict[str, Any]], list[str]]:
    checks: list[dict[str, Any]] = []
    failures: list[str] = []
    for metric, threshold in minimum.items():
        actual = nested_number(result, metric)
        passed = actual >= float(threshold)
        checks.append({
            "metric": metric,
            "direction": "minimum",
            "threshold": float(threshold),
            "actual": actual,
            "passed": passed,
        })
        if not passed:
            failures.append(f"{metric}={actual:.6f} is below {float(threshold):.6f}")
    for metric, threshold in maximum.items():
        actual = nested_number(result, metric)
        passed = actual <= float(threshold)
        checks.append({
            "metric": metric,
            "direction": "maximum",
            "threshold": float(threshold),
            "actual": actual,
            "passed": passed,
        })
        if not passed:
            failures.append(f"{metric}={actual:.6f} is above {float(threshold):.6f}")
    return checks, failures


def comparison_checks(
    result: dict[str, Any],
    baseline: dict[str, Any],
    comparison: dict[str, Any],
    allow_equal: bool,
) -> tuple[list[dict[str, Any]], list[str], float]:
    checks: list[dict[str, Any]] = []
    failures: list[str] = []

    for metric, allowed_drop in comparison.get("higher_is_better_allowed_drop", {}).items():
        actual = nested_number(result, metric)
        reference = nested_number(baseline, metric)
        delta = actual - reference
        passed = delta >= -float(allowed_drop)
        checks.append({
            "metric": metric,
            "direction": "higher_is_better",
            "baseline": reference,
            "actual": actual,
            "delta": delta,
            "allowed_regression": float(allowed_drop),
            "passed": passed,
        })
        if not passed:
            failures.append(
                f"{metric} regressed by {-delta:.6f}; allowed drop is {float(allowed_drop):.6f}"
            )

    for metric, allowed_increase in comparison.get("lower_is_better_allowed_increase", {}).items():
        actual = nested_number(result, metric)
        reference = nested_number(baseline, metric)
        delta = actual - reference
        passed = delta <= float(allowed_increase)
        checks.append({
            "metric": metric,
            "direction": "lower_is_better",
            "baseline": reference,
            "actual": actual,
            "delta": delta,
            "allowed_regression": float(allowed_increase),
            "passed": passed,
        })
        if not passed:
            failures.append(
                f"{metric} increased by {delta:.6f}; allowed increase is {float(allowed_increase):.6f}"
            )

    primary_metric = str(comparison["primary_metric"])
    primary_delta = nested_number(result, primary_metric) - nested_number(baseline, primary_metric)
    minimum_improvement = float(comparison.get("minimum_primary_improvement", 0.0))
    improvement_passed = allow_equal or primary_delta >= minimum_improvement
    checks.append({
        "metric": primary_metric,
        "direction": "primary_improvement",
        "delta": primary_delta,
        "minimum_improvement": minimum_improvement,
        "allow_equal": allow_equal,
        "passed": improvement_passed,
    })
    if not improvement_passed:
        failures.append(
            f"{primary_metric} improved by {primary_delta:.6f}; "
            f"required improvement is {minimum_improvement:.6f}"
        )
    return checks, failures, primary_delta


def evaluate_gate(
    result: dict[str, Any],
    config: dict[str, Any],
    baseline: dict[str, Any] | None = None,
    allow_equal: bool = False,
) -> dict[str, Any]:
    acceptance = config["acceptance"]
    acceptance_checks, failures = threshold_checks(
        result,
        acceptance.get("minimum", {}),
        acceptance.get("maximum", {}),
    )

    comparisons: list[dict[str, Any]] = []
    primary_delta: float | None = None
    if baseline is not None:
        comparisons, comparison_failures, primary_delta = comparison_checks(
            result,
            baseline,
            config["comparison"],
            allow_equal,
        )
        failures.extend(comparison_failures)

    target = config["target"]
    target_checks, target_failures = threshold_checks(
        result,
        target.get("minimum", {}),
        target.get("maximum", {}),
    )

    return {
        "accepted": not failures,
        "target_reached": not target_failures,
        "allow_equal": allow_equal,
        "primary_delta": primary_delta,
        "failures": failures,
        "acceptance_checks": acceptance_checks,
        "comparison_checks": comparisons,
        "target_checks": target_checks,
        "target_gaps": target_failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate one iteration against score gates")
    parser.add_argument("--result", required=True)
    parser.add_argument("--baseline")
    parser.add_argument(
        "--config",
        default=str(ROOT / "config" / "evaluation_gate.json"),
    )
    parser.add_argument("--report")
    parser.add_argument("--allow-equal", action="store_true")
    args = parser.parse_args()

    result = load_json(args.result)
    baseline = load_json(args.baseline) if args.baseline else None
    config = load_json(args.config)
    report = evaluate_gate(result, config, baseline, args.allow_equal)
    report["result_file"] = str(Path(args.result))
    report["baseline_file"] = str(Path(args.baseline)) if args.baseline else None

    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    raise SystemExit(0 if report["accepted"] else 2)


if __name__ == "__main__":
    main()

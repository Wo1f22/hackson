from __future__ import annotations

import unittest

from scripts.check_gate import evaluate_gate, nested_number
from scripts.iteration import build_parser, slugify
from scripts.run_eval import iteration_label, safe_suffix


def gate_config() -> dict:
    return {
        "acceptance": {
            "minimum": {"score": 0.7},
            "maximum": {"turns": 5.0},
        },
        "comparison": {
            "primary_metric": "score",
            "minimum_primary_improvement": 0.01,
            "higher_is_better_allowed_drop": {"score": 0.02},
            "lower_is_better_allowed_increase": {"turns": 0.2},
        },
        "target": {
            "minimum": {"score": 0.9},
            "maximum": {"turns": 3.0},
        },
    }


class GateTest(unittest.TestCase):
    def test_nested_number_reads_scenario_metric(self) -> None:
        payload = {"scenario_metrics": {"override": {"mrr": 0.5}}}
        self.assertEqual(
            nested_number(payload, "scenario_metrics.override.mrr"),
            0.5,
        )

    def test_equal_infrastructure_result_requires_explicit_allow_equal(self) -> None:
        baseline = {"score": 0.8, "turns": 4.0}
        ordinary = evaluate_gate(baseline, gate_config(), baseline, allow_equal=False)
        infrastructure = evaluate_gate(baseline, gate_config(), baseline, allow_equal=True)
        self.assertFalse(ordinary["accepted"])
        self.assertTrue(infrastructure["accepted"])

    def test_regression_is_rejected_even_when_equal_is_allowed(self) -> None:
        baseline = {"score": 0.8, "turns": 4.0}
        result = {"score": 0.75, "turns": 4.0}
        report = evaluate_gate(result, gate_config(), baseline, allow_equal=True)
        self.assertFalse(report["accepted"])
        self.assertTrue(any("regressed" in message for message in report["failures"]))


class IterationInputTest(unittest.TestCase):
    def test_slug_and_result_names_are_normalized(self) -> None:
        self.assertEqual(slugify("Intent Override Memory"), "intent-override-memory")
        self.assertEqual(iteration_label("2"), "002")
        self.assertEqual(safe_suffix("LLM Judge"), "llm-judge")

    def test_finish_accepts_explicit_decision_report(self) -> None:
        args = build_parser().parse_args([
            "finish", "--iteration", "20", "--decision-report", "gate.json",
        ])
        self.assertEqual(args.decision_report, "gate.json")


if __name__ == "__main__":
    unittest.main()

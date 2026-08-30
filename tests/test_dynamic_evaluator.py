from __future__ import annotations

import json
import unittest
from pathlib import Path

from evaluator.dynamic_evaluator import DynamicConversation, StateAudit, evaluate_dynamic
from scripts.generate_dynamic_sets import BALANCED_MIX, OFFICIAL_MIX, scenario_counts
from scripts.compare_dynamic_results import compare, session_contribution


ROOT = Path(__file__).resolve().parents[1]


def sample(scenario: str = "buying") -> dict:
    return {
        "sample_id": "dynamic_test_0001",
        "scenario_type": scenario,
        "user_profile": {"preference_tags": []},
        "ground_truth": {"parent_asin": "A"},
        "dynamic": {
            "category": "running shoes",
            "target_constraints": [
                {
                    "attribute": "material", "value": "leather", "polarity": "must",
                    "category_scope": "running shoes",
                },
                {
                    "attribute": "color", "value": "black", "polarity": "prefer",
                    "category_scope": "running shoes",
                },
            ],
            "initial_constraints": [{
                "attribute": "material", "value": "leather", "polarity": "must",
                "category_scope": "running shoes",
            }],
            "override": None,
            "template_variant": 0,
            "stress": False,
        },
    }


class EchoAgent:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def reset(self, session_id: str, user_profile: dict) -> None:
        self.profile = user_profile

    def respond(self, session_id: str, user_message: str, turn: int, top_k: int) -> dict:
        self.messages.append(user_message)
        return {
            "message": "ok",
            "ask_attribute": "color",
            "recommendations": [{"parent_asin": "A"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
        }


class DynamicEvaluationTest(unittest.TestCase):
    def test_session_contribution_matches_official_components(self) -> None:
        value = session_contribution({
            "hit": True, "reciprocal_rank": 0.5, "first_hit_turn": 2,
        })
        self.assertAlmostEqual(value, 0.5 + 0.15 + 0.18)

    def test_paired_gate_accepts_uniform_improvement(self) -> None:
        baseline_sessions = [
            {
                "sample_id": f"S{index}", "scenario_type": "buying", "hit": False,
                "reciprocal_rank": 0.0, "first_hit_turn": None,
            }
            for index in range(20)
        ]
        candidate_sessions = [
            {
                **item, "hit": True, "reciprocal_rank": 1.0, "first_hit_turn": 1,
            }
            for item in baseline_sessions
        ]
        shell = {
            "engineering": {"p95_latency_ms": 10, "exception_rate": 0},
            "reported_token_usage": {"total_tokens": 0},
            "state_audit": {},
        }
        report = compare(
            {**shell, "sessions": baseline_sessions},
            {**shell, "sessions": candidate_sessions},
            bootstrap_iterations=100,
        )
        self.assertTrue(report["accepted"])
    def test_scenario_mixes_are_exact(self) -> None:
        self.assertEqual(scenario_counts(900, OFFICIAL_MIX), {
            "buying": 360, "browsing": 360, "intent_override": 135, "boundary": 45,
        })
        self.assertEqual(scenario_counts(400, BALANCED_MIX), {
            "buying": 100, "browsing": 100, "intent_override": 100, "boundary": 100,
        })

    def test_state_audit_reports_each_field_independently(self) -> None:
        audit = StateAudit()
        audit.update(
            {
                "category": ["category:running shoes"],
                "must": ["material:leather"],
                "prefer": ["color:black"],
                "exclude": ["color:white"],
                "override": ["true"],
                "no_preference": ["brand"],
            },
            {
                "category": ["category:running shoes"],
                "must": ["material:leather"],
                "prefer": [],
                "exclude": ["color:white"],
                "override": ["true"],
                "no_preference": ["brand"],
            },
        )
        summary = audit.summary()
        self.assertEqual(summary["must"]["recall"], 1.0)
        self.assertEqual(summary["prefer"]["recall"], 0.0)
        self.assertEqual(summary["override"]["f1"], 1.0)

    def test_dynamic_evaluator_never_passes_target_or_scenario_to_agent(self) -> None:
        agent = EchoAgent()
        result = evaluate_dynamic(agent, [sample()], {"A"})
        self.assertEqual(result["hit_rate_at_10"], 1.0)
        self.assertEqual(result["engineering"]["exception_count"], 0)
        self.assertEqual(len(agent.messages), 1)
        self.assertNotIn("buying", agent.messages[0].lower())
        self.assertNotIn("parent_asin", agent.messages[0].lower())

    def test_reply_templates_do_not_duplicate_preference_phrases(self) -> None:
        conversation = DynamicConversation(sample("browsing"))
        conversation.initial()
        message, _ = conversation.reply("color")
        self.assertNotIn("prefer I prefer", message)
        self.assertIn("color", message.lower())

    def test_generated_sets_are_disjoint_from_public_targets(self) -> None:
        public_targets = {
            json.loads(line)["ground_truth"]["parent_asin"]
            for line in (ROOT / "data" / "public_set.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        generated: list[set[str]] = []
        for name in ("comparison_v2.jsonl", "stress_v2.jsonl"):
            targets = {
                json.loads(line)["ground_truth"]["parent_asin"]
                for line in (ROOT / "experiments" / "datasets" / name).read_text(encoding="utf-8").splitlines()
                if line.strip()
            }
            self.assertFalse(public_targets & targets)
            generated.append(targets)
        self.assertFalse(generated[0] & generated[1])

    def test_participant_agent_sources_do_not_read_evaluator_labels(self) -> None:
        forbidden = ("ground_truth", "scenario_type", "public_set", "experiments/results")
        for directory in (ROOT / "shopping_agent", ROOT / "starter"):
            for path in directory.glob("*.py"):
                source = path.read_text(encoding="utf-8").lower()
                for marker in forbidden:
                    self.assertNotIn(marker, source, f"{path} reads forbidden marker {marker}")


if __name__ == "__main__":
    unittest.main()

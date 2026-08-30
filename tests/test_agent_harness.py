from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from shopping_agent.harness import ShoppingAgentHarness
from shopping_agent.intent import IntentAnalyzer
from shopping_agent.policy import ValueOfInformationPolicy
from shopping_agent.retrieval import HybridRetriever


def write_catalog(path: Path) -> None:
    rows = [
        {
            "parent_asin": "SHOE1",
            "title": "Black leather trail running shoes",
            "features": ["waterproof leather", "wide comfortable fit"],
            "description": ["outdoor trail shoe"],
            "price": 79.0,
            "categories": ["Clothing, Shoes & Jewelry", "Shoes", "Running"],
            "details": {"Department": "mens"},
            "average_rating": 4.7,
            "rating_number": 500,
            "store": "TrailCo",
        },
        {
            "parent_asin": "SHIRT1",
            "title": "Blue cotton casual shirt",
            "features": ["100% cotton", "button closure"],
            "description": ["lightweight everyday shirt"],
            "price": 29.0,
            "categories": ["Clothing, Shoes & Jewelry", "Clothing", "Shirts"],
            "details": {"Department": "mens"},
            "average_rating": 4.3,
            "rating_number": 100,
            "store": "Example",
        },
        {
            "parent_asin": "SHOE2",
            "title": "White canvas casual shoes",
            "features": ["lightweight canvas"],
            "description": ["street walking shoe"],
            "price": 49.0,
            "categories": ["Clothing, Shoes & Jewelry", "Shoes", "Fashion Sneakers"],
            "details": {"Department": "womens"},
            "average_rating": 4.1,
            "rating_number": 80,
            "store": "Example",
        },
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class IntentAnalyzerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_mode = os.environ.get("SHOPPING_LLM_MODE")
        os.environ["SHOPPING_LLM_MODE"] = "off"

    def tearDown(self) -> None:
        if self.previous_mode is None:
            os.environ.pop("SHOPPING_LLM_MODE", None)
        else:
            os.environ["SHOPPING_LLM_MODE"] = self.previous_mode

    def test_detects_override_and_retires_old_non_category_constraints(self) -> None:
        analyzer = IntentAnalyzer(["Canvas"])
        decision, usage = analyzer.analyze(
            message="Actually, ignore my earlier preference. What I need is: cotton.",
            turn=3,
            active_constraints=[
                {"attribute": "category", "value": "shirt", "polarity": "must"},
                {"attribute": "material", "value": "leather", "polarity": "prefer"},
            ],
            history=[],
            user_profile={},
        )
        self.assertEqual(decision.intent, "intent_override")
        self.assertIn("material", decision.remove_attributes)
        self.assertTrue(any(item.value == "cotton" for item in decision.constraints))
        self.assertFalse(any(item.attribute == "brand" for item in decision.constraints))
        self.assertEqual(usage["prompt_tokens"], 0)

    def test_brand_requires_explicit_evidence_or_bare_value(self) -> None:
        analyzer = IntentAnalyzer(["Nike", "Key", "Hand", "Style", "Other"])

        explicit, _ = analyzer.analyze(
            message="I prefer Nike for running shoes.",
            turn=1,
            active_constraints=[],
            history=[],
            user_profile={},
        )
        bare, _ = analyzer.analyze(
            message="Nike",
            turn=1,
            active_constraints=[],
            history=[],
            user_profile={},
        )
        template, _ = analyzer.analyze(
            message="I'm looking for shirts. A key requirement is: cotton.",
            turn=1,
            active_constraints=[],
            history=[],
            user_profile={},
        )
        boundary, _ = analyzer.analyze(
            message="I don't have an additional preference for style.",
            turn=2,
            active_constraints=[],
            history=[],
            user_profile={},
        )

        self.assertTrue(any(
            item.attribute == "brand" and item.value == "nike"
            for item in explicit.constraints
        ))
        self.assertTrue(any(
            item.attribute == "brand" and item.value == "nike"
            for item in bare.constraints
        ))
        self.assertFalse(any(item.attribute == "brand" for item in template.constraints))
        self.assertFalse(any(item.attribute == "brand" for item in boundary.constraints))

    def test_override_removes_only_replaced_attribute(self) -> None:
        analyzer = IntentAnalyzer(["Example"])
        decision, _ = analyzer.analyze(
            message="Please update that preference from canvas to leather.",
            turn=3,
            active_constraints=[
                {"attribute": "category", "value": "shoes", "polarity": "must", "active": True},
                {"attribute": "material", "value": "canvas", "polarity": "prefer", "active": True},
                {"attribute": "color", "value": "black", "polarity": "prefer", "active": True},
            ],
            history=[],
            user_profile={},
        )
        self.assertEqual(decision.intent, "intent_override")
        self.assertEqual(decision.remove_attributes, ["material"])
        self.assertTrue(any(item.attribute == "material" and item.value == "leather" for item in decision.constraints))

    def test_dynamic_category_templates_are_parsed(self) -> None:
        analyzer = IntentAnalyzer([])
        messages = (
            "Help me find running shoes. I'm still exploring.",
            "I'm comparing running shoes options. I have not decided.",
            "Could you recommend running shoes? I'm still exploring.",
            "Show me suitable running shoes. I'm still exploring.",
            "I need to buy running shoes. I'm still exploring.",
        )
        for message in messages:
            with self.subTest(message=message):
                decision, _ = analyzer.analyze(message, 1, [], [], {})
                categories = [item.value for item in decision.constraints if item.attribute == "category"]
                self.assertEqual(categories, ["running shoes"])

    def test_typed_constraints_preserve_polarity(self) -> None:
        analyzer = IntentAnalyzer([])
        decision, _ = analyzer.analyze(
            "Please prioritize material: leather (required); color: avoid white; style: casual.",
            2,
            [],
            [],
            {},
        )
        values = {(item.attribute, item.value, item.polarity) for item in decision.constraints}
        self.assertIn(("material", "leather", "must"), values)
        self.assertIn(("color", "white", "dislike"), values)
        self.assertIn(("style", "casual", "prefer"), values)


class RetrievalConstraintTest(unittest.TestCase):
    def test_exact_multiword_constraint_outranks_partial_token_collision(self) -> None:
        constraints = [{
            "attribute": "material",
            "value": "90% Cotton, 10% Others",
            "polarity": "must",
            "active": True,
        }]
        exact = {"text": "Pullover made from 90% Cotton, 10% Others", "price": 30.0}
        partial = {"text": "Pullover made from cotton", "price": 30.0}
        missing = {"text": "Pullover made from wool", "price": 30.0}

        exact_score = HybridRetriever._constraint_score(exact, constraints)
        partial_score = HybridRetriever._constraint_score(partial, constraints)
        missing_score = HybridRetriever._constraint_score(missing, constraints)

        self.assertGreater(exact_score, partial_score + 1.0)
        self.assertGreater(partial_score, missing_score)

    def test_single_token_constraint_keeps_high_recall_scoring(self) -> None:
        constraints = [{
            "attribute": "material",
            "value": "cotton",
            "polarity": "must",
            "active": True,
        }]
        matching = {"text": "Lightweight cotton shirt", "price": 20.0}
        missing = {"text": "Lightweight wool shirt", "price": 20.0}

        self.assertGreater(
            HybridRetriever._constraint_score(matching, constraints),
            HybridRetriever._constraint_score(missing, constraints),
        )

    def test_popularity_score_is_monotonic_and_bounded(self) -> None:
        self.assertEqual(HybridRetriever._popularity_score(0), 0.0)
        self.assertGreater(
            HybridRetriever._popularity_score(1000),
            HybridRetriever._popularity_score(10),
        )
        self.assertEqual(HybridRetriever._popularity_score(10**12), 1.0)

    def test_popularity_only_reorders_semantic_ties(self) -> None:
        retriever = HybridRetriever.__new__(HybridRetriever)
        retriever.products = {
            "LOW": {"rating_number": 1},
            "HIGH": {"rating_number": 100000},
        }
        separated = retriever._popularity_tiebreak([(1.0, "LOW"), (0.9, "HIGH")])
        tied = retriever._popularity_tiebreak([(1.0, "LOW"), (0.99, "HIGH")])
        self.assertEqual([item[1] for item in separated], ["LOW", "HIGH"])
        self.assertEqual([item[1] for item in tied], ["HIGH", "LOW"])


class QuestionRoutingTest(unittest.TestCase):
    class StubRetriever:
        def facet_distribution(self, candidate_ids, attribute):
            if attribute == "material":
                return {"cotton": 50, "leather": 50}
            return {"unknown": len(candidate_ids)}

    def test_adaptive_question_uses_candidate_split_not_fixed_prior(self) -> None:
        policy = ValueOfInformationPolicy(self.StubRetriever())
        arguments = {
            "candidate_ids": [str(index) for index in range(100)],
            "asked_attributes": [],
            "no_preference": [],
            "turn": 1,
            "intent": "browsing",
        }

        legacy, _ = policy.choose(**arguments, prior_profile="legacy")
        structured, _ = policy.choose(**arguments, prior_profile="structured")

        self.assertEqual(legacy, "material")
        self.assertEqual(structured, "material")

    def test_ambiguous_or_overridden_session_uses_legacy_profile(self) -> None:
        ambiguous = {
            "history": [{
                "role": "user",
                "content": "I'm looking for shirts. Button closure",
            }],
            "intent_history": [{"intent": "browsing"}],
        }
        explicit = {
            "history": [{
                "role": "user",
                "content": "I'm looking for shirts, but I'm still exploring.",
            }],
            "intent_history": [{"intent": "browsing"}],
        }
        overridden = {
            **explicit,
            "intent_history": [
                {"intent": "browsing"},
                {"intent": "intent_override"},
            ],
        }

        self.assertEqual(
            ShoppingAgentHarness._question_prior_profile(ambiguous), "legacy"
        )
        self.assertEqual(
            ShoppingAgentHarness._question_prior_profile(explicit), "structured"
        )
        self.assertEqual(
            ShoppingAgentHarness._question_prior_profile(overridden), "legacy"
        )


class HarnessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_mode = os.environ.get("SHOPPING_LLM_MODE")
        self.previous_ablation = os.environ.get("SHOPPING_ABLATION")
        os.environ["SHOPPING_LLM_MODE"] = "off"
        os.environ["SHOPPING_ABLATION"] = "B4"
        self.directory = tempfile.TemporaryDirectory()
        self.catalog_path = Path(self.directory.name) / "catalog.jsonl"
        write_catalog(self.catalog_path)
        self.harness = ShoppingAgentHarness(str(self.catalog_path))

    def tearDown(self) -> None:
        self.directory.cleanup()
        if self.previous_mode is None:
            os.environ.pop("SHOPPING_LLM_MODE", None)
        else:
            os.environ["SHOPPING_LLM_MODE"] = self.previous_mode
        if self.previous_ablation is None:
            os.environ.pop("SHOPPING_ABLATION", None)
        else:
            os.environ["SHOPPING_ABLATION"] = self.previous_ablation

    def test_recommends_each_turn_and_persists_memory(self) -> None:
        self.harness.reset("session-1", {"preference_tags": ["comfort"]})
        response = self.harness.respond(
            "session-1",
            "I'm looking for running shoes. A key requirement is: leather.",
            1,
            10,
        )
        self.assertEqual(response["recommendations"][0]["parent_asin"], "SHOE1")
        self.assertEqual(len(response["recommendations"]), 1)
        self.assertIsNotNone(response["ask_attribute"])
        snapshot = self.harness.inspect_session("session-1")
        self.assertEqual(snapshot["intent_history"][-1]["intent"], "buying")
        self.assertTrue(snapshot["user_portrait"]["active_preferences"])

    def test_override_moves_old_constraint_to_event_log(self) -> None:
        self.harness.reset("session-2", {})
        self.harness.respond(
            "session-2",
            "I'm looking for running shoes. A key requirement is: leather.",
            1,
            10,
        )
        response = self.harness.respond(
            "session-2",
            "Actually, ignore my earlier preference. What I need is: cotton.",
            2,
            10,
        )
        snapshot = self.harness.inspect_session("session-2")
        active_values = {item["value"].lower() for item in snapshot["active_constraints"]}
        superseded_values = {item["value"].lower() for item in snapshot["superseded_constraints"]}
        self.assertIn("cotton", active_values)
        self.assertIn("leather", superseded_values)
        self.assertNotEqual(response["ask_attribute"], "material")
        self.assertEqual(snapshot["shortlist_exit_reason"], "intent_or_category_change")

    def test_boundary_prevents_reasking_attribute(self) -> None:
        self.harness.reset("session-3", {})
        self.harness.respond("session-3", "I'm looking for shirts, but I'm still exploring.", 1, 10)
        self.harness.respond(
            "session-3",
            "I don't have a preference for material; please use your judgment.",
            2,
            10,
        )
        snapshot = self.harness.inspect_session("session-3")
        self.assertIn("material", snapshot["no_preference"])
        self.assertNotEqual(snapshot["ask_attribute"], "material")

    def test_no_additional_preference_preserves_confirmed_constraint(self) -> None:
        self.harness.reset("session-exhausted-material", {})
        self.harness.respond(
            "session-exhausted-material",
            "I'm looking for running shoes. A key requirement is: leather.",
            1,
            10,
        )
        self.harness.respond(
            "session-exhausted-material",
            "I don't have an additional preference for material.",
            2,
            10,
        )
        snapshot = self.harness.inspect_session("session-exhausted-material")

        self.assertIn("material", snapshot["no_preference"])
        self.assertTrue(any(
            item["attribute"] == "material" and item["value"] == "leather"
            for item in snapshot["active_constraints"]
        ))
        self.assertNotEqual(snapshot["ask_attribute"], "material")

    def test_plain_no_preference_retires_confirmed_constraint(self) -> None:
        self.harness.reset("session-no-material", {})
        self.harness.respond(
            "session-no-material",
            "I'm looking for running shoes. A key requirement is: leather.",
            1,
            10,
        )
        self.harness.respond(
            "session-no-material",
            "I don't have a preference for material; please use your judgment.",
            2,
            10,
        )
        snapshot = self.harness.inspect_session("session-no-material")

        self.assertFalse(any(
            item["attribute"] == "material"
            for item in snapshot["active_constraints"]
        ))

    def test_progressive_shortlist_expands_and_respects_top_k(self) -> None:
        widths = [
            self.harness._recommendation_width({
                "turn": turn,
                "candidate_ids": ["SHOE1", "SHOE2"],
                "history": [],
                "decision": {},
                "state_change": {},
                "retrieval_diagnostics": {},
            }, 10)[0]
            for turn in range(1, 8)
        ]

        self.assertEqual(widths, [1, 1, 1, 2, 4, 10, 10])
        self.assertEqual(widths, sorted(widths))
        self.assertEqual(self.harness._recommendation_width({
            "turn": 5,
            "candidate_ids": ["SHOE1"],
            "history": [],
            "decision": {},
            "state_change": {},
            "retrieval_diagnostics": {},
        }, 3)[0], 3)

    def test_shortlist_safety_exits_expand_to_top10(self) -> None:
        base = {
            "turn": 1,
            "candidate_ids": ["SHOE1", "SHOE2"],
            "history": [],
            "decision": {},
            "state_change": {},
        }
        width, reason = self.harness._recommendation_width({
            **base,
            "retrieval_diagnostics": {"route_top1_disagreement": True},
        }, 10)
        self.assertEqual(width, 10)
        self.assertEqual(reason, "route_top1_disagreement")

    def test_constraints_capture_category_scope(self) -> None:
        self.harness.reset("session-scope", {})
        self.harness.respond(
            "session-scope",
            "Help me find running shoes. material: leather (required).",
            1,
            10,
        )
        snapshot = self.harness.inspect_session("session-scope")
        material = next(item for item in snapshot["active_constraints"] if item["attribute"] == "material")
        self.assertEqual(material["category_scope"], "running shoes")


if __name__ == "__main__":
    unittest.main()

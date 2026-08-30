from __future__ import annotations

import math

from shopping_agent.retrieval import HybridRetriever


QUESTION_TEXT = {
    "category": "Which product category should I focus on?",
    "material": "Do you have a preferred material?",
    "color": "Do you have a preferred color?",
    "size": "Are there any size or fit requirements?",
    "style": "What style or fit would you prefer?",
    "brand": "Do you have a preferred brand?",
    "budget": "What budget range should I stay within?",
    "feature": "Which feature matters most for your choice?",
    "use_case": "What will you mainly use the product for?",
    "other": "What is the next most important requirement?",
}


class ValueOfInformationPolicy:
    """Chooses one question by estimated candidate-space reduction per remaining turn."""

    ATTRIBUTES = (
        "feature", "material", "color", "use_case", "style", "budget", "size", "brand",
    )
    LEGACY_ANSWERABILITY_PRIOR = {
        "feature": 1.25,
        "material": 1.05,
        "color": 0.95,
        "use_case": 0.90,
        "style": 0.82,
        "budget": 0.72,
        "size": 0.62,
        "brand": 0.50,
    }
    STRUCTURED_ANSWERABILITY_PRIOR = {
        **LEGACY_ANSWERABILITY_PRIOR,
        "feature": 0.85,
        "material": 1.30,
    }
    ADAPTIVE_ANSWERABILITY = {
        "material": 1.00,
        "color": 0.96,
        "use_case": 0.90,
        "style": 0.86,
        "budget": 0.80,
        "size": 0.74,
        "brand": 0.68,
        "feature": 0.62,
    }

    def __init__(self, retriever: HybridRetriever) -> None:
        self.retriever = retriever

    def choose(
        self,
        candidate_ids: list[str],
        asked_attributes: list[str],
        no_preference: list[str],
        turn: int,
        intent: str,
        prior_profile: str = "legacy",
        active_attributes: list[str] | None = None,
    ) -> tuple[str | None, dict[str, float]]:
        if turn >= 10:
            return None, {}
        blocked = set(asked_attributes) | set(no_preference)
        remaining_turns = max(1, 10 - turn)
        active = set(active_attributes or [])
        utilities: dict[str, float] = {}
        for attribute in self.ATTRIBUTES:
            if attribute in blocked:
                continue
            distribution = self.retriever.facet_distribution(candidate_ids, attribute)
            total = sum(distribution.values())
            known = sum(count for value, count in distribution.items() if value != "unknown")
            coverage = known / max(1, total)
            split = self._split_quality(distribution)
            cardinality = len([value for value in distribution if value != "unknown"])
            cardinality_penalty = 1.0 / math.sqrt(max(1.0, cardinality / 8.0))
            urgency = 1.0 + 0.10 * (1.0 - remaining_turns / 9.0)
            browsing_bonus = 1.08 if intent == "browsing" and attribute in {"feature", "use_case"} else 1.0
            already_known_discount = 0.65 if attribute in active else 1.0
            utilities[attribute] = (
                coverage * split * cardinality_penalty
                * self.ADAPTIVE_ANSWERABILITY[attribute]
                * urgency * browsing_bonus * already_known_discount
            )
        if not utilities:
            return None, {}
        selected = max(utilities, key=lambda name: (utilities[name], -self.ATTRIBUTES.index(name)))
        # One extra round costs roughly 0.02 in the official technical score.
        # Skip low-information questions and expose the current Top 10 instead.
        if utilities[selected] <= 0.02:
            return None, utilities
        return selected, utilities

    def choose_legacy(
        self,
        asked_attributes: list[str],
        no_preference: list[str],
        turn: int,
    ) -> tuple[str | None, dict[str, float]]:
        """Pre-B2 baseline: fixed sequence retained only for the ablation."""
        if turn >= 10:
            return None, {}
        blocked = set(asked_attributes) | set(no_preference)
        order = ("material", "color", "feature", "use_case", "style", "budget", "size", "brand")
        attribute = next((name for name in order if name not in blocked), None)
        return attribute, ({attribute: 1.0} if attribute else {})

    @staticmethod
    def _split_quality(distribution: dict[str, int]) -> float:
        counts = [count for value, count in distribution.items() if value != "unknown" and count]
        total = sum(counts)
        if total <= 1 or len(counts) <= 1:
            return 0.0
        probabilities = [count / total for count in counts]
        gini = 1.0 - sum(probability * probability for probability in probabilities)
        maximum = 1.0 - 1.0 / len(probabilities)
        return max(0.0, min(1.0, gini / maximum))

    @staticmethod
    def _normalized_entropy(distribution: dict[str, int]) -> float:
        total = sum(distribution.values())
        if total <= 1:
            return 0.2
        probabilities = [count / total for value, count in distribution.items() if value != "unknown" and count]
        if len(probabilities) <= 1:
            return 0.25
        entropy = -sum(probability * math.log(probability) for probability in probabilities)
        return max(0.2, min(1.0, entropy / math.log(len(probabilities))))

    @staticmethod
    def message(attribute: str | None, intent: str, candidate_count: int) -> str:
        if attribute is None:
            return "Here are my strongest matches based on everything you shared."
        prefix = "I have a focused shortlist. " if candidate_count <= 25 else "I can narrow these options further. "
        if intent == "intent_override":
            prefix = "I updated the search to reflect your new direction. "
        return prefix + QUESTION_TEXT.get(attribute, QUESTION_TEXT["other"])

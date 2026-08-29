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
    ) -> tuple[str | None, dict[str, float]]:
        if turn >= 10:
            return None, {}
        blocked = set(asked_attributes) | set(no_preference)
        remaining_turns = max(1, 10 - turn)
        priors = (
            self.STRUCTURED_ANSWERABILITY_PRIOR
            if prior_profile == "structured"
            else self.LEGACY_ANSWERABILITY_PRIOR
        )
        utilities: dict[str, float] = {}
        for attribute in self.ATTRIBUTES:
            if attribute in blocked:
                continue
            if attribute == "feature":
                entropy = 1.0
            else:
                distribution = self.retriever.facet_distribution(candidate_ids, attribute)
                entropy = self._normalized_entropy(distribution)
            urgency = 1.0 + 0.18 * (1.0 - remaining_turns / 9.0)
            browsing_bonus = 1.12 if intent == "browsing" and attribute in {"feature", "use_case"} else 1.0
            utilities[attribute] = entropy * priors[attribute] * urgency * browsing_bonus
        if not utilities:
            return "other", {}
        selected = max(utilities, key=lambda name: (utilities[name], -self.ATTRIBUTES.index(name)))
        return selected, utilities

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

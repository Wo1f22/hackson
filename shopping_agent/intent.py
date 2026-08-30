from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from typing import Any

from shopping_agent.schemas import ConstraintDelta, IntentDecision


MATERIALS = (
    "cotton", "polyester", "nylon", "leather", "wool", "spandex", "silk",
    "rayon", "fabric", "denim", "suede", "canvas", "rubber",
)
COLORS = (
    "black", "white", "blue", "red", "pink", "green", "brown", "gray",
    "grey", "purple", "yellow", "orange", "beige", "gold", "silver",
)
OVERRIDE_MARKERS = (
    "actually", "instead", "changed my mind", "change my mind", "rather than",
    "ignore my earlier", "forget my earlier", "what i need is", "what i need now is",
    "replace ", "update that preference", "switch from", "new direction",
)
BOUNDARY_PATTERNS = (
    r"(?:do not|don't|dont) have (?:an? |any )?(?:additional )?preference for (?P<attribute>[a-z_]+)",
    r"no preference for (?P<attribute>[a-z_]+)",
    r"no preference (?:on|about) (?P<attribute>[a-z_]+)",
    r"(?P<attribute>brand|color|material|style|size) (?:does not|doesn't|doesnt) matter",
    r"(?:do not|don't|dont) care about (?P<attribute>[a-z_]+)",
)
ALLOWED_ATTRIBUTES = {
    "category", "material", "color", "size", "style", "brand", "budget",
    "feature", "use_case", "other",
}


INTENT_PROMPT = """
You are the intent-understanding node of a shopping agent. The caller supplies the
latest message, compact conversation memory, and currently active constraints.

Return a strict IntentDecision. Classify the latest turn as buying, browsing,
intent_override, boundary, or unknown. Extract only constraints supported by the
latest message. A target product category or an explicit requirement is `must`;
positive negotiable preferences are `prefer`; rejected values are `dislike`.

When the user changes their mind, use intent_override, list the attributes made
obsolete in remove_attributes, and never keep contradicted values in the rewritten
query. When the user has no preference for an attribute, use boundary and add the
attribute to no_preference. Treat the anonymized profile only as a weak prior.
Keep rewritten_query short and retrieval-oriented. Do not invent product IDs.
""".strip()


def _clean(value: str, limit: int = 240) -> str:
    return re.sub(r"\s+", " ", value).strip(" \t\r\n.,;:-")[:limit]


def _contains_negation(message: str, value: str) -> bool:
    escaped = re.escape(value.lower())
    patterns = (
        rf"(?:no|not|avoid|without)\s+(?:\w+\s+){{0,2}}{escaped}",
        rf"(?:do not|don't|dont)\s+(?:want|like|need)?\s*(?:\w+\s+){{0,2}}{escaped}",
        rf"anything but\s+(?:\w+\s+){{0,2}}{escaped}",
    )
    return any(re.search(pattern, message) for pattern in patterns)


def classify_attribute(value: str) -> str:
    lowered = value.lower()
    if "budget" in lowered or re.search(r"(?:\$|under|below|less than|up to)\s*\d", lowered):
        return "budget"
    if any(material in lowered for material in MATERIALS):
        return "material"
    if any(re.search(rf"\b{re.escape(color)}\b", lowered) for color in COLORS):
        return "color"
    if any(word in lowered for word in ("size", "sizing", "wide", "narrow", "width")):
        return "size"
    if any(word in lowered for word in ("style", "fit", "sleeve", "neck", "formal", "casual")):
        return "style"
    if any(word in lowered for word in ("hiking", "running", "gym", "winter", "outdoor", "work", "wedding")):
        return "use_case"
    return "feature"


class IntentAnalyzer:
    """Rule-first analyzer with a provider-native structured-output fallback."""

    def __init__(self, known_brands: Iterable[str] = ()) -> None:
        self.known_brands = {
            _clean(brand).lower() for brand in known_brands if 2 < len(_clean(brand)) <= 60
        }
        self.llm_mode = os.getenv("SHOPPING_LLM_MODE", "auto").strip().lower()
        self.llm_threshold = float(os.getenv("SHOPPING_LLM_THRESHOLD", "0.68"))
        self.model = os.getenv("SHOPPING_LLM_MODEL", "").strip()
        self._client: Any | None = None

    def analyze(
        self,
        message: str,
        turn: int,
        active_constraints: list[dict[str, Any]],
        history: list[dict[str, Any]],
        user_profile: dict[str, Any],
    ) -> tuple[IntentDecision, dict[str, int]]:
        rule_result = self._rule_analyze(message, turn, active_constraints)
        if not self._should_call_llm(rule_result):
            return rule_result, {"prompt_tokens": 0, "completion_tokens": 0}
        try:
            return self._llm_analyze(
                message, turn, active_constraints, history, user_profile, rule_result
            )
        except Exception:
            return rule_result, {"prompt_tokens": 0, "completion_tokens": 0}

    def _should_call_llm(self, decision: IntentDecision) -> bool:
        if self.llm_mode == "off":
            return False
        if not os.getenv("OPENAI_API_KEY") or not self.model:
            return False
        if self.llm_mode == "always":
            return True
        return decision.confidence < self.llm_threshold or decision.intent == "unknown"

    def _rule_analyze(
        self,
        message: str,
        turn: int,
        active_constraints: list[dict[str, Any]],
    ) -> IntentDecision:
        lowered = message.lower()
        is_override = any(marker in lowered for marker in OVERRIDE_MARKERS)
        no_preference: list[str] = []
        for pattern in BOUNDARY_PATTERNS:
            match = re.search(pattern, lowered)
            if match:
                attribute = match.group("attribute").replace("product_category", "category")
                no_preference.append(attribute if attribute in ALLOWED_ATTRIBUTES else "other")

        constraints: list[ConstraintDelta] = []
        seen: set[tuple[str, str]] = set()
        category_match = None
        category_patterns = (
            r"(?:looking for|shopping for|searching for|need to buy|need|want)\s+"
            r"(?:an?\s+|some\s+)?(?P<value>.+?)(?=\.|\?|,|;|\s+but\b|\s+with\b|\s+now\b|$)",
            r"(?:help me find|show me(?: suitable)?|could you recommend|recommend)\s+"
            r"(?:an?\s+|some\s+)?(?P<value>.+?)(?=\.|\?|,|;|\s+but\b|\s+with\b|$)",
            r"(?:i(?:'m| am)\s+)?(?:comparing|compare)\s+"
            r"(?P<value>.+?)(?=\s+options\b|\.|\?|,|;|$)",
        )
        for pattern in category_patterns:
            category_match = re.search(pattern, message, re.IGNORECASE)
            if category_match:
                break
        if category_match and (not is_override or "switch from" in lowered):
            value = _clean(category_match.group("value"))
            if value and len(value.split()) <= 12:
                self._append_constraint(
                    constraints, seen, "category", value, "must", 0.86,
                    category_match.group(0),
                )

        typed_matches = list(re.finditer(
            r"\b(?P<attribute>material|color|size|style|brand|budget|feature|use[ _]case)\s*:\s*"
            r"(?P<value>[^;.]+)",
            message,
            re.IGNORECASE,
        ))
        for typed in typed_matches:
            attribute = typed.group("attribute").lower().replace(" ", "_")
            raw_value = _clean(typed.group("value"))
            clause_start = max(
                message.rfind(";", 0, typed.start()),
                message.rfind(".", 0, typed.start()),
            )
            local_context = message[clause_start + 1:typed.end()].lower()
            required = bool(re.search(
                r"\(required\)|\b(?:must|prioritize|required|non-negotiable)\b",
                local_context,
                re.I,
            ))
            value = _clean(re.sub(r"\(required\)", "", raw_value, flags=re.I))
            if re.match(r"(?:avoid|not)\s+", value, re.I):
                polarity = "dislike"
                value = _clean(re.sub(r"^(?:avoid|not)\s+", "", value, flags=re.I))
            elif required:
                polarity = "must"
            else:
                polarity = "prefer"
            self._append_constraint(
                constraints, seen, attribute, value, polarity, 0.95, typed.group(0),
            )

        explicit_match = re.search(
            r"(?:key requirement is|what matters is|what i need(?: now)? is|"
            r"must (?:include|have)|non-negotiable(?: requirement)? is|please prioritize|"
            r"my answer is|make this part of the search|the relevant detail is)\s*:?\s*"
            r"(?P<value>.+)$",
            message,
            re.IGNORECASE,
        )
        if explicit_match and not typed_matches:
            value = _clean(explicit_match.group("value"))
            polarity = "must" if re.search(
                r"\b(?:key requirement|what matters|what i need|must|non-negotiable|prioritize|required)\b",
                explicit_match.group(0), re.I,
            ) else "prefer"
            self._append_constraint(
                constraints, seen, classify_attribute(value), value, polarity, 0.94,
                explicit_match.group("value"),
            )

        if is_override and not any(item.attribute != "category" for item in constraints):
            replacement = re.search(
                r"(?:replace\s+.+?\s+with|instead of\s+.+?,?\s*(?:i need)?|"
                r"update that preference from\s+.+?\s+to)\s+(?P<value>.+?)(?=\.|;|$)",
                message,
                re.IGNORECASE,
            )
            if replacement:
                value = _clean(replacement.group("value"))
                self._append_constraint(
                    constraints, seen, classify_attribute(value), value, "must", 0.92,
                    replacement.group(0),
                )

        for material in MATERIALS:
            if re.search(rf"\b{re.escape(material)}\b", lowered):
                polarity = "dislike" if _contains_negation(lowered, material) else "prefer"
                self._append_constraint(
                    constraints, seen, "material", material, polarity, 0.91, material,
                )
        for color in COLORS:
            if re.search(rf"\b{re.escape(color)}\b", lowered):
                polarity = "dislike" if _contains_negation(lowered, color) else "prefer"
                self._append_constraint(
                    constraints, seen, "color", color, polarity, 0.90, color,
                )

        budget_match = re.search(
            r"(?:under|below|less than|up to|budget(?: around| of)?|<=?)\s*\$?\s*(?P<amount>\d+(?:\.\d+)?)",
            lowered,
        )
        if budget_match:
            self._append_constraint(
                constraints, seen, "budget", budget_match.group("amount"), "must", 0.96,
                budget_match.group(0),
            )

        brand_tokens = re.findall(r"[A-Za-z0-9&']+", message.lower())
        candidate_phrases = {
            " ".join(brand_tokens[start:start + width])
            for start in range(len(brand_tokens))
            for width in range(1, min(4, len(brand_tokens) - start) + 1)
        }
        blocked_brand_values = {
            item.value.lower() for item in constraints
        } | set(MATERIALS) | set(COLORS)
        for phrase in sorted(candidate_phrases, key=len, reverse=True):
            if (
                phrase in self.known_brands
                and phrase not in blocked_brand_values
                and self._has_brand_evidence(lowered, phrase)
            ):
                polarity = "dislike" if _contains_negation(lowered, phrase) else "prefer"
                self._append_constraint(
                    constraints, seen, "brand", phrase, polarity, 0.88, phrase,
                )
                break

        has_specific = any(item.attribute != "category" for item in constraints)
        if is_override:
            intent, route, confidence = "intent_override", "buying", 0.96
        elif no_preference:
            intent = "boundary"
            route = "buying" if active_constraints else "browsing"
            confidence = 0.94
        elif "still exploring" in lowered or "just browsing" in lowered:
            intent, route, confidence = "browsing", "browsing", 0.91
        elif has_specific or "key requirement" in lowered:
            intent, route, confidence = "buying", "buying", 0.84
        elif category_match:
            intent, route, confidence = "browsing", "browsing", 0.72
        else:
            intent = "unknown"
            route = "buying" if active_constraints else "browsing"
            confidence = 0.56

        remove_attributes: list[str] = []
        if is_override:
            active_attributes = {
                str(item.get("attribute")) for item in active_constraints if item.get("active", True)
            }
            new_attributes = {item.attribute for item in constraints}
            remove_attributes = sorted(active_attributes & new_attributes)

        query_parts = [
            item.value for item in constraints if item.polarity in {"must", "prefer"}
        ] or [_clean(message)]
        return IntentDecision(
            intent=intent,
            route=route,
            confidence=confidence,
            constraints=constraints,
            remove_attributes=remove_attributes,
            no_preference=list(dict.fromkeys(no_preference)),
            rewritten_query=" ".join(part for part in query_parts if part),
            rationale=f"rule-first decision on turn {turn}",
        )

    @staticmethod
    def _has_brand_evidence(message: str, phrase: str) -> bool:
        compact = _clean(message).lower()
        if compact == phrase:
            return True
        if ":" in message and _clean(message.rsplit(":", 1)[-1]).lower() == phrase:
            return True
        escaped = re.escape(phrase)
        patterns = (
            rf"\bbrand(?:\s+(?:is|of))?\s*:?\s+(?:the\s+)?{escaped}(?=$|\W)",
            rf"\b(?:made\s+by|from|prefer|like)\s+(?:the\s+)?{escaped}(?=$|\W)",
            rf"(?<!\w){escaped}\s+brand\b",
        )
        return any(re.search(pattern, message) for pattern in patterns)

    @staticmethod
    def _append_constraint(
        output: list[ConstraintDelta],
        seen: set[tuple[str, str]],
        attribute: str,
        value: str,
        polarity: str,
        confidence: float,
        evidence: str,
    ) -> None:
        key = (attribute, value.lower())
        if not value or key in seen or attribute not in ALLOWED_ATTRIBUTES:
            return
        seen.add(key)
        output.append(ConstraintDelta(
            attribute=attribute,
            value=value,
            polarity=polarity,
            confidence=confidence,
            evidence=_clean(evidence, 300),
        ))

    def _llm_analyze(
        self,
        message: str,
        turn: int,
        active_constraints: list[dict[str, Any]],
        history: list[dict[str, Any]],
        user_profile: dict[str, Any],
        rule_result: IntentDecision,
    ) -> tuple[IntentDecision, dict[str, int]]:
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI()
        payload = {
            "turn": turn,
            "latest_message": message,
            "recent_history": history[-4:],
            "active_constraints": active_constraints,
            "anonymized_profile": user_profile,
            "rule_candidate": rule_result.model_dump(),
        }
        response = self._client.responses.parse(
            model=self.model,
            instructions=INTENT_PROMPT,
            input=json.dumps(payload, ensure_ascii=False),
            text_format=IntentDecision,
        )
        decision = response.output_parsed
        if decision is None:
            raise RuntimeError("structured intent response was empty")
        usage = getattr(response, "usage", None)
        return decision, {
            "prompt_tokens": int(getattr(usage, "input_tokens", 0) or 0),
            "completion_tokens": int(getattr(usage, "output_tokens", 0) or 0),
        }

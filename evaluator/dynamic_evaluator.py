from __future__ import annotations

import json
import math
import re
import statistics
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any, TextIO

from evaluator.local_evaluator import MAX_TURNS, TOP_K, catalog_index, metric_summary, normalize_recommendations


FIELDS = ("category", "must", "prefer", "exclude", "override", "no_preference")
INITIAL_TEMPLATES = (
    "I'm looking for {category}. {details}",
    "Help me find {category}. {details}",
    "I'm comparing {category} options. {details}",
    "Could you recommend {category}? {details}",
    "I need to buy {category}. {details}",
    "Show me suitable {category}. {details}",
)
REPLY_TEMPLATES = (
    "For that, what matters is: {details}.",
    "My answer is {details}.",
    "Please prioritize {details}.",
    "I would prefer {details}.",
    "Make this part of the search: {details}.",
    "The relevant detail is {details}.",
)
NO_PREFERENCE_TEMPLATES = (
    "I don't have an additional preference for {attribute}.",
    "No preference on {attribute}; use your judgment.",
    "{attribute} does not matter to me.",
)
OVERRIDE_TEMPLATES = (
    "Actually, replace {old} with {new}.",
    "I've changed my mind: instead of {old}, I need {new}.",
    "Forget the earlier {old}; what I need now is {new}.",
    "Please update that preference from {old} to {new}.",
)


def _norm(value: object) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(value).lower()))


def _state_item(item: dict[str, Any]) -> str:
    return f"{item.get('attribute', '')}:{_norm(item.get('value', ''))}"


def _render_constraint(item: dict[str, Any]) -> str:
    value = str(item["value"])
    polarity = item.get("polarity")
    if polarity == "must":
        return f"it must include {value}"
    if polarity == "dislike":
        return f"please avoid {value}"
    return f"I prefer {value}"


def _render_answer(item: dict[str, Any]) -> str:
    attribute = str(item["attribute"]).replace("_", " ")
    value = str(item["value"])
    if item.get("polarity") == "dislike":
        return f"{attribute}: avoid {value}"
    if item.get("polarity") == "must":
        return f"{attribute}: {value} (required)"
    return f"{attribute}: {value}"


class IntendedState:
    def __init__(self) -> None:
        self.active: list[dict[str, Any]] = []
        self.no_preference: list[str] = []
        self.override_this_turn = False

    def apply(self, event: dict[str, Any]) -> None:
        self.override_this_turn = bool(event.get("override"))
        remove = set(event.get("remove_attributes") or [])
        if remove:
            self.active = [item for item in self.active if item.get("attribute") not in remove]
        for item in event.get("constraints") or []:
            attribute = str(item["attribute"])
            value = _norm(item["value"])
            polarity = str(item.get("polarity", "prefer"))
            self.active = [
                old for old in self.active
                if not (
                    old.get("attribute") == attribute
                    and (
                        _norm(old.get("value")) == value
                        or (polarity == "must" and old.get("polarity") == "must")
                    )
                )
            ]
            self.active.append(dict(item))
        for attribute in event.get("no_preference") or []:
            if attribute not in self.no_preference:
                self.no_preference.append(attribute)

    def snapshot(self) -> dict[str, Any]:
        return state_view(self.active, self.no_preference, self.override_this_turn)


def state_view(
    active: list[dict[str, Any]],
    no_preference: list[str],
    override_this_turn: bool,
) -> dict[str, Any]:
    return {
        "category": sorted(_state_item(item) for item in active if item.get("attribute") == "category"),
        "must": sorted(
            _state_item(item) for item in active
            if item.get("attribute") != "category" and item.get("polarity") == "must"
        ),
        "prefer": sorted(
            _state_item(item) for item in active
            if item.get("attribute") != "category" and item.get("polarity") == "prefer"
        ),
        "exclude": sorted(_state_item(item) for item in active if item.get("polarity") == "dislike"),
        "override": ["true"] if override_this_turn else [],
        "no_preference": sorted(str(item) for item in no_preference),
        "constraints": [dict(item) for item in active],
    }


def inspect_agent_state(agent: Any, session_id: str) -> dict[str, Any]:
    harness = getattr(agent, "harness", None)
    if harness is None or not hasattr(harness, "inspect_session"):
        return state_view([], [], False)
    snapshot = harness.inspect_session(session_id)
    decision = dict(snapshot.get("decision") or {})
    return state_view(
        [dict(item) for item in snapshot.get("active_constraints") or [] if item.get("active", True)],
        [str(item) for item in snapshot.get("no_preference") or []],
        decision.get("intent") == "intent_override",
    )


def _item_match(left: str, right: str) -> bool:
    left_attr, _, left_value = left.partition(":")
    right_attr, _, right_value = right.partition(":")
    if left_attr != right_attr:
        return False
    if left_value == right_value:
        return True
    left_terms = set(left_value.split())
    right_terms = set(right_value.split())
    if not left_terms or not right_terms:
        return False
    return len(left_terms & right_terms) / min(len(left_terms), len(right_terms)) >= 0.8


class StateAudit:
    def __init__(self) -> None:
        self.counts = {name: {"tp": 0, "fp": 0, "fn": 0, "exact": 0, "turns": 0} for name in FIELDS}

    def update(self, intended: dict[str, Any], actual: dict[str, Any]) -> None:
        for field in FIELDS:
            expected = list(intended.get(field) or [])
            observed = list(actual.get(field) or [])
            unmatched = list(observed)
            matched = 0
            for item in expected:
                found = next((index for index, other in enumerate(unmatched) if _item_match(item, other)), None)
                if found is not None:
                    matched += 1
                    unmatched.pop(found)
            counts = self.counts[field]
            counts["tp"] += matched
            counts["fn"] += len(expected) - matched
            counts["fp"] += len(unmatched)
            counts["exact"] += int(matched == len(expected) and not unmatched)
            counts["turns"] += 1

    def summary(self) -> dict[str, dict[str, float | int]]:
        result: dict[str, dict[str, float | int]] = {}
        for field, counts in self.counts.items():
            precision = counts["tp"] / max(1, counts["tp"] + counts["fp"])
            recall = counts["tp"] / max(1, counts["tp"] + counts["fn"])
            f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
            result[field] = {
                **counts,
                "precision": round(precision, 6),
                "recall": round(recall, 6),
                "f1": round(f1, 6),
                "exact_turn_rate": round(counts["exact"] / max(1, counts["turns"]), 6),
            }
        return result


class DynamicConversation:
    def __init__(self, sample: dict[str, Any]) -> None:
        self.sample = sample
        self.spec = dict(sample["dynamic"])
        self.state = IntendedState()
        self.disclosed: set[tuple[str, str, str]] = set()
        self.boundary_used = False

    @staticmethod
    def _key(item: dict[str, Any]) -> tuple[str, str, str]:
        return (str(item["attribute"]), _norm(item["value"]), str(item.get("polarity", "prefer")))

    def _event(self, constraints: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
        for item in constraints:
            self.disclosed.add(self._key(item))
        return {"constraints": constraints, **extra}

    def initial(self) -> tuple[str, dict[str, Any]]:
        category = str(self.spec["category"])
        category_item = {
            "attribute": "category", "value": category, "polarity": "must",
            "category_scope": category.lower(),
        }
        constraints = [category_item, *[dict(item) for item in self.spec.get("initial_constraints") or []]]
        if any(item.get("attribute") == "category" for item in constraints[1:]):
            constraints = constraints[1:]
            category = str(constraints[0]["value"])
        details = " ".join(_render_constraint(item) + "." for item in constraints if item["attribute"] != "category")
        if not details:
            details = "I'm still exploring and have not decided on the details."
        variant = int(self.spec.get("template_variant", 0)) % len(INITIAL_TEMPLATES)
        return INITIAL_TEMPLATES[variant].format(category=category, details=details), self._event(constraints)

    def override_due(self, next_turn: int) -> bool:
        override = self.spec.get("override") or {}
        return bool(override) and next_turn == int(override.get("turn", 3))

    def override_message(self) -> tuple[str, dict[str, Any]]:
        override = dict(self.spec["override"])
        new_item = dict(override["new_constraint"])
        old = str(override["old_value"])
        new = str(new_item["value"])
        if override.get("category_switch"):
            message = f"Actually, switch from {old} to {new}. I need {new} now."
        else:
            variant = int(self.spec.get("template_variant", 0)) % len(OVERRIDE_TEMPLATES)
            message = OVERRIDE_TEMPLATES[variant].format(old=old, new=new)
        return message, self._event(
            [new_item], override=True, remove_attributes=[str(override["attribute"])],
        )

    def reply(self, ask_attribute: object) -> tuple[str, dict[str, Any]]:
        attribute = str(ask_attribute) if isinstance(ask_attribute, str) else "other"
        scenario = str(self.sample["scenario_type"])
        if scenario == "boundary" and not self.boundary_used and attribute != "other":
            self.boundary_used = True
            variant = int(self.spec.get("template_variant", 0)) % len(NO_PREFERENCE_TEMPLATES)
            return NO_PREFERENCE_TEMPLATES[variant].format(attribute=attribute), {
                "constraints": [], "no_preference": [attribute],
            }
        available = [
            dict(item) for item in self.spec.get("target_constraints") or []
            if self._key(item) not in self.disclosed
            and (attribute == "other" or item.get("attribute") == attribute)
        ]
        if not available:
            if attribute == "other":
                return "Those are not right yet; ask about a concrete attribute.", {"constraints": []}
            variant = int(self.spec.get("template_variant", 0)) % len(NO_PREFERENCE_TEMPLATES)
            return NO_PREFERENCE_TEMPLATES[variant].format(attribute=attribute), {
                "constraints": [], "no_preference": [attribute],
            }
        chosen = available[:2]
        details = "; ".join(_render_answer(item) for item in chosen)
        variant = int(self.spec.get("template_variant", 0)) % len(REPLY_TEMPLATES)
        return REPLY_TEMPLATES[variant].format(details=details), self._event(chosen)


def _percentile(values: list[float], quantile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(quantile * len(ordered)) - 1))
    return ordered[index]


def evaluate_dynamic(
    agent: Any,
    samples: list[dict[str, Any]],
    catalog_ids: set[str],
    trace_handle: TextIO | None = None,
) -> dict[str, Any]:
    sessions: list[dict[str, Any]] = []
    audit = StateAudit()
    latencies: list[float] = []
    scenario_latencies: dict[str, list[float]] = defaultdict(list)
    prompt_tokens = 0
    completion_tokens = 0
    exception_count = 0
    turn_count = 0

    for sample in samples:
        session_id = f"dynamic_{uuid.uuid4().hex}"
        agent.reset(session_id, dict(sample.get("user_profile") or {}))
        conversation = DynamicConversation(sample)
        user_message, event = conversation.initial()
        hit_turn: int | None = None
        best_rank: int | None = None
        override_applied = sample["scenario_type"] != "intent_override"

        for turn in range(1, MAX_TURNS + 1):
            conversation.state.apply(event)
            intended = conversation.state.snapshot()
            started = time.perf_counter()
            error: str | None = None
            try:
                response = agent.respond(session_id, user_message, turn, TOP_K)
            except Exception as exc:  # evaluator must convert failures into misses
                exception_count += 1
                error = f"{type(exc).__name__}: {exc}"
                response = {"message": "", "ask_attribute": None, "recommendations": []}
            latency = time.perf_counter() - started
            latencies.append(latency)
            scenario_latencies[str(sample["scenario_type"])].append(latency)
            turn_count += 1
            if not isinstance(response, dict) or not isinstance(response.get("message"), str):
                exception_count += 1
                error = error or "invalid response"
                response = {"message": "", "ask_attribute": None, "recommendations": []}
            usage = response.get("usage") or {}
            if isinstance(usage, dict):
                prompt_tokens += max(0, int(usage.get("prompt_tokens", 0) or 0))
                completion_tokens += max(0, int(usage.get("completion_tokens", 0) or 0))
            ranked = normalize_recommendations(response.get("recommendations"), catalog_ids)
            actual = inspect_agent_state(agent, session_id)
            audit.update(intended, actual)
            if trace_handle is not None:
                trace_handle.write(json.dumps({
                    "sample_id": sample["sample_id"],
                    "scenario_type": sample["scenario_type"],
                    "turn": turn,
                    "user_message": user_message,
                    "intended_state": intended,
                    "agent_state": actual,
                    "ask_attribute": response.get("ask_attribute"),
                    "recommendation_count": len(ranked),
                    "latency_ms": round(latency * 1000, 6),
                    "error": error,
                }, ensure_ascii=False) + "\n")
            target = str(sample["ground_truth"]["parent_asin"])
            if override_applied and target in ranked:
                best_rank = ranked.index(target) + 1
                hit_turn = turn
                break
            if turn == MAX_TURNS:
                break
            if not override_applied and conversation.override_due(turn + 1):
                override_applied = True
                user_message, event = conversation.override_message()
            else:
                user_message, event = conversation.reply(response.get("ask_attribute"))

        sessions.append({
            "sample_id": sample["sample_id"],
            "scenario_type": sample["scenario_type"],
            "hit": hit_turn is not None,
            "first_hit_turn": hit_turn,
            "best_rank": best_rank,
            "reciprocal_rank": 0.0 if best_rank is None else 1.0 / best_rank,
        })

    overall = metric_summary(sessions)
    efficiency = max(0.0, min(1.0, (11.0 - float(overall["mttc"])) / 10.0))
    technical_score = 0.50 * overall["hit_rate_at_10"] + 0.30 * overall["mrr"] + 0.20 * efficiency
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for session in sessions:
        grouped[str(session["scenario_type"])].append(session)
    return {
        **overall,
        "efficiency": round(efficiency, 6),
        "recommended_technical_score": round(technical_score, 6),
        "reported_token_usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
        "engineering": {
            "turn_count": turn_count,
            "exception_count": exception_count,
            "exception_rate": round(exception_count / max(1, turn_count), 8),
            "mean_latency_ms": round(statistics.fmean(latencies) * 1000, 6) if latencies else 0.0,
            "p95_latency_ms": round(_percentile(latencies, 0.95) * 1000, 6),
            "scenario_p95_latency_ms": {
                name: round(_percentile(values, 0.95) * 1000, 6)
                for name, values in sorted(scenario_latencies.items())
            },
        },
        "state_audit": audit.summary(),
        "scenario_metrics": {name: metric_summary(grouped[name]) for name in sorted(grouped)},
        "sessions": sessions,
    }


def load_dynamic(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]

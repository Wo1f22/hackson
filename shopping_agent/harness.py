from __future__ import annotations

from typing import Any
from typing_extensions import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from shopping_agent.config import HarnessFeatures
from shopping_agent.intent import IntentAnalyzer
from shopping_agent.policy import ValueOfInformationPolicy
from shopping_agent.retrieval import HybridRetriever


class ShoppingState(TypedDict, total=False):
    event: str
    session_id: str
    user_profile: dict[str, Any]
    current_message: str
    turn: int
    top_k: int
    history: list[dict[str, Any]]
    intent_history: list[dict[str, Any]]
    active_constraints: list[dict[str, Any]]
    superseded_constraints: list[dict[str, Any]]
    no_preference: list[str]
    asked_attributes: list[str]
    user_portrait: dict[str, Any]
    decision: dict[str, Any]
    candidate_ids: list[str]
    candidate_scores: dict[str, float]
    retrieval_diagnostics: dict[str, Any]
    state_change: dict[str, Any]
    question_utilities: dict[str, float]
    ask_attribute: str | None
    assistant_message: str
    recommendations: list[dict[str, str]]
    recommendation_width: int
    shortlist_exit_reason: str | None
    usage: dict[str, int]


class ShoppingAgentHarness:
    """Scoring-aligned, checkpointed control plane for one shopping agent."""

    def __init__(self, catalog_path: str) -> None:
        self.features = HarnessFeatures.from_environment()
        self.retriever = HybridRetriever(catalog_path)
        self.intent_analyzer = IntentAnalyzer(self.retriever.brands)
        self.question_policy = ValueOfInformationPolicy(self.retriever)
        self.checkpointer = InMemorySaver()
        self.graph = self._build_graph()
        self._initialized_sessions: set[str] = set()

    def _build_graph(self):
        builder = StateGraph(ShoppingState)
        builder.add_node("initialize", self._initialize)
        builder.add_node("understand", self._understand)
        builder.add_node("update_memory", self._update_memory)
        builder.add_node("retrieve", self._retrieve)
        builder.add_node("plan_question", self._plan_question)
        builder.add_node("compose", self._compose)
        builder.add_conditional_edges(
            START,
            lambda state: "initialize" if state.get("event") == "reset" else "understand",
            {"initialize": "initialize", "understand": "understand"},
        )
        builder.add_edge("initialize", END)
        builder.add_edge("understand", "update_memory")
        builder.add_edge("update_memory", "retrieve")
        builder.add_edge("retrieve", "plan_question")
        builder.add_edge("plan_question", "compose")
        builder.add_edge("compose", END)
        return builder.compile(checkpointer=self.checkpointer)

    @staticmethod
    def _initialize(state: ShoppingState) -> dict[str, Any]:
        profile = dict(state.get("user_profile") or {})
        return {
            "history": [],
            "intent_history": [],
            "active_constraints": [],
            "superseded_constraints": [],
            "no_preference": [],
            "asked_attributes": [],
            "user_portrait": {
                "profile_summary": profile.get("summary", ""),
                "preference_tags": list(profile.get("preference_tags") or []),
                "active_preferences": {},
            },
            "decision": {},
            "candidate_ids": [],
            "candidate_scores": {},
            "retrieval_diagnostics": {},
            "state_change": {},
            "question_utilities": {},
            "ask_attribute": None,
            "assistant_message": "",
            "recommendations": [],
            "recommendation_width": 0,
            "shortlist_exit_reason": None,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
        }

    def _understand(self, state: ShoppingState) -> dict[str, Any]:
        decision, usage = self.intent_analyzer.analyze(
            message=state["current_message"],
            turn=int(state["turn"]),
            active_constraints=list(state.get("active_constraints") or []),
            history=list(state.get("history") or []),
            user_profile=dict(state.get("user_profile") or {}),
        )
        return {"decision": decision.model_dump(), "usage": usage}

    def _update_memory(self, state: ShoppingState) -> dict[str, Any]:
        decision = dict(state["decision"])
        active = [dict(item) for item in state.get("active_constraints") or []]
        superseded = [dict(item) for item in state.get("superseded_constraints") or []]
        remove_attributes = set(decision.get("remove_attributes") or [])
        old_category_scopes = {
            str(item.get("value", "")).lower()
            for item in active
            if item.get("attribute") == "category" and item.get("active", True)
        }
        new_no_preference = list(decision.get("no_preference") or [])
        no_preference = list(dict.fromkeys([
            *(state.get("no_preference") or []),
            *new_no_preference,
        ]))
        message = str(state.get("current_message") or "").lower()
        exhausted_attributes = {
            attribute
            for attribute in new_no_preference
            if f"additional preference for {attribute}" in message
        }
        # "No additional preference" closes the question without contradicting
        # evidence already supplied for that attribute. A plain "no preference"
        # still retires any stale constraint as before.
        remove_attributes.update(set(new_no_preference) - exhausted_attributes)
        new_constraint_attributes = {
            str(item.get("attribute")) for item in decision.get("constraints") or []
        }
        no_preference = [
            attribute for attribute in no_preference
            if attribute not in new_constraint_attributes
        ]
        still_active: list[dict[str, Any]] = []
        for item in active:
            scoped_category_switch = (
                self.features.override_recovery
                and "category" in remove_attributes
                and str(item.get("category_scope", "")).lower() in old_category_scopes
            )
            if item.get("attribute") in remove_attributes or scoped_category_switch:
                item["active"] = False
                item["superseded_turn"] = int(state["turn"])
                superseded.append(item)
            else:
                still_active.append(item)
        active = still_active

        for raw in decision.get("constraints") or []:
            item = dict(raw)
            item["source_turn"] = int(state["turn"])
            item["active"] = True
            attribute = str(item.get("attribute"))
            value = str(item.get("value", "")).lower()
            current_category = next(
                (
                    str(existing.get("value", "")).lower()
                    for existing in reversed(active)
                    if existing.get("attribute") == "category"
                ),
                None,
            )
            item["category_scope"] = (
                value if attribute == "category"
                else item.get("category_scope") or current_category
            )
            kept: list[dict[str, Any]] = []
            for old in active:
                same_attribute = old.get("attribute") == attribute
                same_value = str(old.get("value", "")).lower() == value
                if same_attribute and same_value:
                    old["active"] = False
                    old["superseded_turn"] = int(state["turn"])
                    superseded.append(old)
                    continue
                kept.append(old)
            active = kept + [item]

        new_categories = {
            str(item.get("value", "")).lower()
            for item in active
            if item.get("attribute") == "category" and item.get("active", True)
        }
        category_changed = bool(old_category_scopes and new_categories != old_category_scopes)
        override_detected = decision.get("intent") == "intent_override"
        asked_attributes = list(state.get("asked_attributes") or [])
        if self.features.override_recovery and (override_detected or category_changed):
            asked_attributes = [item for item in asked_attributes if item not in remove_attributes]

        history = [*(state.get("history") or []), {
            "turn": int(state["turn"]),
            "role": "user",
            "content": state["current_message"],
        }]
        intent_history = [*(state.get("intent_history") or []), {
            "turn": int(state["turn"]),
            "intent": decision.get("intent", "unknown"),
            "confidence": decision.get("confidence", 0.0),
        }]
        portrait_preferences: dict[str, list[str]] = {}
        for item in active:
            if item.get("polarity") in {"must", "prefer"}:
                portrait_preferences.setdefault(str(item["attribute"]), []).append(str(item["value"]))
        portrait = dict(state.get("user_portrait") or {})
        portrait["active_preferences"] = portrait_preferences
        portrait["last_intent"] = decision.get("intent", "unknown")
        return {
            "active_constraints": active,
            "superseded_constraints": superseded,
            "no_preference": no_preference,
            "history": history,
            "intent_history": intent_history,
            "user_portrait": portrait,
            "asked_attributes": asked_attributes,
            "state_change": {
                "override": override_detected,
                "category_changed": category_changed,
                "removed_attributes": sorted(remove_attributes),
            },
            **({
                "candidate_ids": [],
                "candidate_scores": {},
                "recommendations": [],
            } if self.features.override_recovery and (override_detected or category_changed) else {}),
        }

    def _retrieve(self, state: ShoppingState) -> dict[str, Any]:
        decision = state["decision"]
        candidate_ids, scores = self.retriever.search(
            message=state["current_message"],
            active_constraints=list(state.get("active_constraints") or []),
            user_profile=dict(state.get("user_profile") or {}),
            route=str(decision.get("route", "browsing")),
            limit=max(200, int(state.get("top_k", 10)) * 20),
            popularity_tiebreak=self.features.popularity_tiebreak,
        )
        return {
            "candidate_ids": candidate_ids,
            "candidate_scores": scores,
            "retrieval_diagnostics": dict(self.retriever.last_diagnostics),
        }

    def _plan_question(self, state: ShoppingState) -> dict[str, Any]:
        decision = state["decision"]
        intent = str(decision.get("intent", "unknown"))
        if self.features.adaptive_question:
            attribute, utilities = self.question_policy.choose(
                candidate_ids=list(state.get("candidate_ids") or []),
                asked_attributes=list(state.get("asked_attributes") or []),
                no_preference=list(state.get("no_preference") or []),
                turn=int(state["turn"]),
                intent=intent,
                active_attributes=[
                    str(item.get("attribute"))
                    for item in state.get("active_constraints") or []
                    if item.get("active", True)
                ],
            )
        else:
            attribute, utilities = self.question_policy.choose_legacy(
                asked_attributes=list(state.get("asked_attributes") or []),
                no_preference=list(state.get("no_preference") or []),
                turn=int(state["turn"]),
            )
        asked = list(state.get("asked_attributes") or [])
        if attribute and attribute not in asked:
            asked.append(attribute)
        return {"ask_attribute": attribute, "asked_attributes": asked, "question_utilities": utilities}

    @staticmethod
    def _question_prior_profile(state: ShoppingState) -> str:
        """Use calibrated priors only for sessions with an unambiguous start."""
        intent_history = list(state.get("intent_history") or [])
        if any(item.get("intent") == "intent_override" for item in intent_history):
            return "legacy"
        first_user_message = next(
            (
                str(item.get("content", "")).lower()
                for item in state.get("history") or []
                if item.get("role") == "user"
            ),
            "",
        )
        safe_start_markers = ("key requirement is", "still exploring", "just browsing")
        if any(marker in first_user_message for marker in safe_start_markers):
            return "structured"
        return "legacy"

    def _compose(self, state: ShoppingState) -> dict[str, Any]:
        candidate_ids = list(state.get("candidate_ids") or [])
        top_k = max(1, min(int(state.get("top_k", 10)), 10))
        width, exit_reason = self._recommendation_width(state, top_k)
        recommendations = [{"parent_asin": parent_asin} for parent_asin in candidate_ids[:width]]
        intent = str(state["decision"].get("intent", "unknown"))
        message = self.question_policy.message(state.get("ask_attribute"), intent, len(candidate_ids))
        history = [*(state.get("history") or []), {
            "turn": int(state["turn"]),
            "role": "assistant",
            "content": message,
            "ask_attribute": state.get("ask_attribute"),
            "recommended_ids": candidate_ids[:width],
        }]
        return {
            "assistant_message": message,
            "recommendations": recommendations,
            "history": history,
            "recommendation_width": width,
            "shortlist_exit_reason": exit_reason,
        }

    def _recommendation_width(self, state: ShoppingState, top_k: int) -> tuple[int, str | None]:
        """Apply the staged shortlist with explicit recall-preserving exits."""
        if not self.features.shortlist:
            return top_k, "shortlist_disabled"
        turn = int(state.get("turn", 1))
        staged_width = {1: 1, 2: 1, 3: 1, 4: 2, 5: 4}.get(turn, top_k)
        diagnostics = dict(state.get("retrieval_diagnostics") or {})
        change = dict(state.get("state_change") or {})
        decision = dict(state.get("decision") or {})
        if self.features.override_recovery and (change.get("override") or change.get("category_changed")):
            return top_k, "intent_or_category_change"
        if diagnostics.get("hard_constraint_conflict"):
            return top_k, "hard_constraint_conflict"
        if diagnostics.get("route_top1_disagreement"):
            return top_k, "route_top1_disagreement"
        if decision.get("no_preference"):
            return top_k, "no_more_preference"
        current_top = next(iter(state.get("candidate_ids") or []), None)
        prior_top = [
            (item.get("recommended_ids") or [None])[0]
            for item in state.get("history") or []
            if item.get("role") == "assistant" and item.get("recommended_ids")
        ][-2:]
        if current_top and len(prior_top) == 2 and all(item == current_top for item in prior_top):
            return top_k, "repeated_top1_miss"
        return max(1, min(top_k, staged_width)), None

    def reset(self, session_id: str, user_profile: dict[str, Any]) -> None:
        config = {"configurable": {"thread_id": session_id}}
        self.graph.invoke({
            "event": "reset",
            "session_id": session_id,
            "user_profile": dict(user_profile),
        }, config=config)
        self._initialized_sessions.add(session_id)

    def respond(self, session_id: str, user_message: str, turn: int, top_k: int) -> dict[str, Any]:
        if session_id not in self._initialized_sessions:
            raise RuntimeError("reset must be called before respond")
        config = {"configurable": {"thread_id": session_id}}
        state = self.graph.invoke({
            "event": "turn",
            "session_id": session_id,
            "current_message": user_message,
            "turn": turn,
            "top_k": top_k,
        }, config=config)
        return {
            "message": str(state.get("assistant_message", "")),
            "ask_attribute": state.get("ask_attribute"),
            "recommendations": list(state.get("recommendations") or []),
            "usage": dict(state.get("usage") or {"prompt_tokens": 0, "completion_tokens": 0}),
        }

    def inspect_session(self, session_id: str) -> dict[str, Any]:
        """Read-only observability hook for demos and debugging."""
        config = {"configurable": {"thread_id": session_id}}
        return dict(self.graph.get_state(config).values)

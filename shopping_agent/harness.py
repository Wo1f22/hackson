from __future__ import annotations

from typing import Any
from typing_extensions import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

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
    question_utilities: dict[str, float]
    ask_attribute: str | None
    assistant_message: str
    recommendations: list[dict[str, str]]
    usage: dict[str, int]


class ShoppingAgentHarness:
    """Scoring-aligned, checkpointed control plane for one shopping agent."""

    def __init__(self, catalog_path: str) -> None:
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
            "question_utilities": {},
            "ask_attribute": None,
            "assistant_message": "",
            "recommendations": [],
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

    @staticmethod
    def _update_memory(state: ShoppingState) -> dict[str, Any]:
        decision = dict(state["decision"])
        active = [dict(item) for item in state.get("active_constraints") or []]
        superseded = [dict(item) for item in state.get("superseded_constraints") or []]
        remove_attributes = set(decision.get("remove_attributes") or [])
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
        still_active: list[dict[str, Any]] = []
        for item in active:
            if item.get("attribute") in remove_attributes:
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
            kept: list[dict[str, Any]] = []
            for old in active:
                same_attribute = old.get("attribute") == attribute
                same_value = str(old.get("value", "")).lower() == value
                if same_attribute and same_value:
                    continue
                if same_attribute and item.get("polarity") == "must" and old.get("polarity") == "must":
                    old["active"] = False
                    old["superseded_turn"] = int(state["turn"])
                    superseded.append(old)
                else:
                    kept.append(old)
            active = kept + [item]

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
        }

    def _retrieve(self, state: ShoppingState) -> dict[str, Any]:
        decision = state["decision"]
        candidate_ids, scores = self.retriever.search(
            message=state["current_message"],
            active_constraints=list(state.get("active_constraints") or []),
            user_profile=dict(state.get("user_profile") or {}),
            route=str(decision.get("route", "browsing")),
            limit=max(200, int(state.get("top_k", 10)) * 20),
            popularity_weight=self._popularity_weight(state),
        )
        return {"candidate_ids": candidate_ids, "candidate_scores": scores}

    def _popularity_weight(self, state: ShoppingState) -> float:
        """Keep ambiguous pre-override routes neutral; calibrate after intent is explicit."""
        if any(
            item.get("intent") == "intent_override"
            for item in state.get("intent_history") or []
        ):
            return 8.0
        return 4.0 if self._question_prior_profile(state) == "structured" else 0.0

    def _plan_question(self, state: ShoppingState) -> dict[str, Any]:
        decision = state["decision"]
        intent = str(decision.get("intent", "unknown"))
        override_attributes = [
            str(item.get("attribute"))
            for item in decision.get("constraints") or []
            if item.get("attribute") not in {None, "category", "other"}
            and item.get("polarity") in {"must", "prefer"}
            and item.get("attribute") not in set(state.get("no_preference") or [])
        ]
        if intent == "intent_override" and override_attributes and int(state["turn"]) < 10:
            # A changed intent invalidates the information value of old questions.
            # Ask once more about the newly changed facet to expose additional
            # constraints that share that attribute (e.g. cotton + cotton blend).
            attribute = override_attributes[0]
            utilities = {attribute: 2.0}
        else:
            attribute, utilities = self.question_policy.choose(
                candidate_ids=list(state.get("candidate_ids") or []),
                asked_attributes=list(state.get("asked_attributes") or []),
                no_preference=list(state.get("no_preference") or []),
                turn=int(state["turn"]),
                intent=intent,
                prior_profile=self._question_prior_profile(state),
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
        width = self._recommendation_width(int(state.get("turn", 1)), top_k)
        recommendations = [{"parent_asin": parent_asin} for parent_asin in candidate_ids[:width]]
        intent = str(state["decision"].get("intent", "unknown"))
        message = self.question_policy.message(state.get("ask_attribute"), intent, len(candidate_ids))
        history = [*(state.get("history") or []), {
            "turn": int(state["turn"]),
            "role": "assistant",
            "content": message,
            "ask_attribute": state.get("ask_attribute"),
            "recommended_ids": candidate_ids[:top_k],
        }]
        return {"assistant_message": message, "recommendations": recommendations, "history": history}

    @staticmethod
    def _recommendation_width(turn: int, top_k: int) -> int:
        """Expand the shortlist as evidence accumulates, then restore full recall."""
        staged_width = {1: 1, 2: 1, 3: 1, 4: 2, 5: 4}.get(turn, top_k)
        return max(1, min(top_k, staged_width))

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

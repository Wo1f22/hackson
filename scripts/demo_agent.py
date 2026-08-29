from __future__ import annotations

import json

from starter.agent import Agent


def compact_state(state: dict) -> dict:
    return {
        "intent": state.get("decision", {}).get("intent"),
        "active_constraints": state.get("active_constraints", []),
        "superseded_constraints": state.get("superseded_constraints", []),
        "user_portrait": state.get("user_portrait", {}),
        "ask_attribute": state.get("ask_attribute"),
        "top_recommendations": state.get("recommendations", [])[:3],
        "question_utilities": state.get("question_utilities", {}),
    }


def main() -> None:
    agent = Agent("data/catalog.jsonl")
    session_id = "demo-session"
    agent.reset(session_id, {
        "preference_tags": ["comfort", "durability"],
        "summary": "The shopper usually values comfort and durability.",
    })
    messages = [
        "I'm looking for men's belts, but I'm still exploring.",
        "For that, what matters is: leather.",
        "Actually, ignore my earlier preference. What I need is: canvas.",
    ]
    for turn, message in enumerate(messages, start=1):
        response = agent.respond(session_id, message, turn, 10)
        state = agent.harness.inspect_session(session_id)
        print(f"\nTURN {turn}\nUSER: {message}\nAGENT: {response['message']}")
        print(json.dumps(compact_state(state), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

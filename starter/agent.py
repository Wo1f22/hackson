from __future__ import annotations

from pathlib import Path

from shopping_agent.harness import ShoppingAgentHarness


class Agent:
    """Official competition adapter around the checkpointed Agent Harness."""

    def __init__(self, catalog_path: str | Path = "data/catalog.jsonl") -> None:
        self.harness = ShoppingAgentHarness(str(catalog_path))

    def reset(self, session_id: str, user_profile: dict) -> None:
        self.harness.reset(session_id, user_profile)

    def respond(
        self,
        session_id: str,
        user_message: str,
        turn: int,
        top_k: int,
    ) -> dict:
        return self.harness.respond(session_id, user_message, turn, top_k)

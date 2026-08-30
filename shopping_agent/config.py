from __future__ import annotations

import os
from dataclasses import dataclass


LEVELS = {"B0": 0, "B1": 1, "B2": 2, "B3": 3, "B4": 4}


@dataclass(frozen=True)
class HarnessFeatures:
    """Pre-registered nested ablation stack used by dynamic and public evaluation."""

    name: str
    shortlist: bool
    adaptive_question: bool
    override_recovery: bool
    popularity_tiebreak: bool

    @classmethod
    def from_environment(cls) -> "HarnessFeatures":
        raw = os.getenv("SHOPPING_ABLATION", "B2").strip().upper()
        if raw in {"CURRENT", "BEST"}:
            raw = "B2"
        if raw not in LEVELS:
            raise ValueError(f"SHOPPING_ABLATION must be B0..B4, got {raw!r}")
        level = LEVELS[raw]
        return cls(
            name=raw,
            shortlist=level >= 1,
            adaptive_question=level >= 2,
            override_recovery=level >= 3,
            popularity_tiebreak=level >= 4,
        )

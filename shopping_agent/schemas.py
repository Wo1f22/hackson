from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


AttributeName = Literal[
    "category",
    "material",
    "color",
    "size",
    "style",
    "brand",
    "budget",
    "feature",
    "use_case",
    "other",
]
Polarity = Literal["must", "prefer", "dislike", "other"]
IntentName = Literal["buying", "browsing", "intent_override", "boundary", "unknown"]


class ConstraintDelta(BaseModel):
    """One preference event extracted from the latest user turn."""

    attribute: AttributeName
    value: str = Field(min_length=1, max_length=240)
    polarity: Polarity = "prefer"
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    evidence: str = Field(default="", max_length=300)
    category_scope: str | None = Field(default=None, max_length=240)


class IntentDecision(BaseModel):
    """Strict result produced by either rules or a structured-output model."""

    intent: IntentName
    route: Literal["buying", "browsing"]
    confidence: float = Field(ge=0.0, le=1.0)
    constraints: list[ConstraintDelta] = Field(default_factory=list)
    remove_attributes: list[AttributeName] = Field(default_factory=list)
    no_preference: list[AttributeName] = Field(default_factory=list)
    rewritten_query: str = Field(default="", max_length=600)
    rationale: str = Field(default="", max_length=300)

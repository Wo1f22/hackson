from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from shopping_agent.intent import COLORS, MATERIALS


TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "i", "in", "is", "it", "me", "my", "of", "on", "or", "please", "some",
    "that", "the", "this", "to", "want", "with", "would", "you", "looking",
    "what", "matters", "key", "requirement", "still", "exploring", "not", "have",
}


def flatten(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        return " ".join(f"{key} {item}" for key, item in value.items())
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return str(value)


def terms(text: str, limit: int = 60) -> list[str]:
    return list(dict.fromkeys(
        token.lower()
        for token in TOKEN_RE.findall(text)
        if len(token) > 1 and token.lower() not in STOPWORDS
    ))[:limit]


def normalized_phrase(text: str) -> str:
    """Normalize punctuation without discarding informative numbers."""
    return " ".join(TOKEN_RE.findall(text.lower()))


class HybridRetriever:
    """In-memory multi-route FTS retrieval plus scoring-aligned reranking."""

    def __init__(self, catalog_path: str | Path) -> None:
        self.catalog_path = Path(catalog_path)
        self.connection = sqlite3.connect(":memory:", check_same_thread=False)
        self.products: dict[str, dict[str, Any]] = {}
        self.brands: set[str] = set()
        self.last_diagnostics: dict[str, Any] = {}
        self._build_index()

    def _build_index(self) -> None:
        cursor = self.connection.cursor()
        cursor.execute(
            "CREATE VIRTUAL TABLE products USING fts5("
            "parent_asin UNINDEXED, title, categories, features, details, store, description, "
            "tokenize='unicode61 remove_diacritics 2')"
        )
        batch: list[tuple[str, str, str, str, str, str, str]] = []
        with self.catalog_path.open(encoding="utf-8") as handle:
            for line in handle:
                product = json.loads(line)
                parent_asin = str(product["parent_asin"])
                title = flatten(product.get("title"))
                categories = flatten(product.get("categories"))
                features = flatten(product.get("features"))
                details = flatten(product.get("details"))
                store = flatten(product.get("store"))
                description = flatten(product.get("description"))
                full_text = " ".join((title, categories, features, details, store, description))
                self.products[parent_asin] = {
                    "parent_asin": parent_asin,
                    "title": title,
                    "categories": categories,
                    "features": features,
                    "details": details,
                    "store": store,
                    "description": description,
                    "text": full_text,
                    "price": product.get("price"),
                    "average_rating": product.get("average_rating") or 0,
                    "rating_number": product.get("rating_number") or 0,
                    "facets": self._facets(product, full_text),
                }
                if store:
                    self.brands.add(store)
                batch.append((parent_asin, title, categories, features, details, store, description))
                if len(batch) >= 1000:
                    cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)", batch)
                    batch.clear()
        if batch:
            cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)", batch)
        self.connection.commit()

    @staticmethod
    def _facets(product: dict[str, Any], full_text: str) -> dict[str, str]:
        lowered = full_text.lower()
        material = next((item for item in MATERIALS if re.search(rf"\b{item}\b", lowered)), "unknown")
        color = next((item for item in COLORS if re.search(rf"\b{item}\b", lowered)), "unknown")
        categories = product.get("categories") or []
        category = str(categories[-1]).lower() if categories else "unknown"
        price = product.get("price")
        if isinstance(price, (int, float)):
            base = int(float(price) // 25) * 25
            budget = f"{base}-{base + 24}"
        else:
            budget = "unknown"
        feature_terms = terms(flatten(product.get("features")), 8)
        feature = " ".join(feature_terms[:2]) if feature_terms else "unknown"
        return {
            "category": category,
            "material": material,
            "color": color,
            "brand": str(product.get("store") or "unknown").lower(),
            "budget": budget,
            "style": "formal" if "formal" in lowered else "casual" if "casual" in lowered else "unknown",
            "use_case": next(
                (word for word in ("running", "hiking", "winter", "outdoor", "gym", "work", "wedding") if word in lowered),
                "unknown",
            ),
            "feature": feature,
        }

    def search(
        self,
        message: str,
        active_constraints: list[dict[str, Any]],
        user_profile: dict[str, Any],
        route: str,
        limit: int = 200,
        popularity_tiebreak: bool = False,
    ) -> tuple[list[str], dict[str, float]]:
        positive = [
            item for item in active_constraints
            if item.get("polarity") in {"must", "prefer"} and item.get("active", True)
        ]
        category_values = [
            str(item["value"]) for item in positive if item.get("attribute") == "category"
        ]
        constraint_values = [
            str(item["value"]) for item in positive if item.get("attribute") != "category"
        ]
        profile_tags = user_profile.get("preference_tags") or []

        routes = [message]
        if category_values or constraint_values:
            routes.append(" ".join(category_values + constraint_values))
        if category_values:
            routes.append(" ".join(category_values + terms(message, 25)))
        if route == "browsing" and profile_tags:
            routes.append(" ".join(category_values + [str(tag) for tag in profile_tags]))

        fused: dict[str, float] = defaultdict(float)
        route_top1s: list[str] = []
        for route_text in dict.fromkeys(text for text in routes if text.strip()):
            ranked = self._fts(route_text, max(limit, 300), operator="OR")
            if ranked:
                route_top1s.append(ranked[0])
            for rank, parent_asin in enumerate(ranked, start=1):
                fused[parent_asin] += 1.0 / (55.0 + rank)
            # The AND route has high precision for long constraints copied from
            # catalog features, while the OR route preserves recall for paraphrases.
            precise = self._fts(route_text, max(80, limit // 2), operator="AND")
            if precise:
                route_top1s.append(precise[0])
            for rank, parent_asin in enumerate(precise, start=1):
                fused[parent_asin] += 1.35 / (40.0 + rank)
        if not fused:
            self.last_diagnostics = {
                "route_top1s": [], "route_top1_disagreement": False,
                "hard_constraint_conflict": bool(positive),
            }
            return [], {}

        reranked: list[tuple[float, str]] = []
        for parent_asin, rrf_score in fused.items():
            product = self.products[parent_asin]
            score = 16.0 * rrf_score
            score += self._constraint_score(product, active_constraints)
            score += self._lexical_score(product, message, category_values, constraint_values)
            score += min(float(product["average_rating"]) / 5.0, 1.0) * 0.015
            reranked.append((score, parent_asin))
        reranked.sort(key=lambda item: (-item[0], item[1]))
        if popularity_tiebreak:
            reranked = self._popularity_tiebreak(reranked)
        ids = [parent_asin for _, parent_asin in reranked[:limit]]
        scores = {
            parent_asin: score + (
                0.005 * self._popularity_score(self.products[parent_asin]["rating_number"])
                if popularity_tiebreak else 0.0
            )
            for score, parent_asin in reranked[:limit]
        }
        hard_constraints = [
            item for item in active_constraints
            if item.get("active", True) and item.get("polarity") == "must"
        ]
        hard_conflict = bool(hard_constraints) and not any(
            all(self._matches_constraint(self.products[parent_asin], item) for item in hard_constraints)
            for parent_asin in ids[:50]
        )
        self.last_diagnostics = {
            "route_top1s": route_top1s,
            "route_top1_disagreement": len(set(route_top1s)) > 1,
            "hard_constraint_conflict": hard_conflict,
            "popularity_tiebreak": popularity_tiebreak,
        }
        return ids, scores

    def _popularity_tiebreak(
        self,
        reranked: list[tuple[float, str]],
        epsilon: float = 0.02,
    ) -> list[tuple[float, str]]:
        """Use log popularity only inside a narrow semantic-score tie group."""
        output: list[tuple[float, str]] = []
        index = 0
        while index < len(reranked):
            anchor = reranked[index][0]
            end = index + 1
            while end < len(reranked) and anchor - reranked[end][0] <= epsilon:
                end += 1
            group = reranked[index:end]
            group.sort(key=lambda item: (
                -self._popularity_score(self.products[item[1]]["rating_number"]),
                -item[0],
                item[1],
            ))
            output.extend(group)
            index = end
        return output

    @staticmethod
    def _popularity_score(rating_number: object) -> float:
        try:
            value = max(0.0, float(rating_number))
        except (TypeError, ValueError):
            value = 0.0
        return min(math.log1p(value) / 12.0, 1.0)

    @staticmethod
    def _matches_constraint(product: dict[str, Any], item: dict[str, Any]) -> bool:
        value = str(item.get("value", "")).lower().strip()
        if not value:
            return True
        if item.get("attribute") == "budget":
            try:
                return float(product.get("price")) <= float(value)
            except (TypeError, ValueError):
                return False
        document = normalized_phrase(str(product.get("text", "")))
        normalized_value = normalized_phrase(value)
        if normalized_value and normalized_value in document:
            return True
        value_terms = set(terms(value))
        document_terms = set(terms(str(product.get("text", "")), 500))
        return bool(value_terms) and len(value_terms & document_terms) / len(value_terms) >= 0.8

    def _fts(self, text: str, limit: int, operator: str = "OR") -> list[str]:
        query_terms = terms(text, 18 if operator == "AND" else 60)
        if not query_terms:
            return []
        expression = f" {operator} ".join(f'"{term}"' for term in query_terms)
        rows = self.connection.execute(
            "SELECT parent_asin FROM products WHERE products MATCH ? "
            "ORDER BY bm25(products, 0.0, 7.5, 5.5, 3.5, 3.0, 2.5, 1.0) LIMIT ?",
            (expression, limit),
        ).fetchall()
        return [str(row[0]) for row in rows]

    @staticmethod
    def _lexical_score(
        product: dict[str, Any],
        message: str,
        categories: list[str],
        constraints: list[str],
    ) -> float:
        document_terms = set(terms(product["text"], 500))
        title_terms = set(terms(product["title"], 100))
        category_terms = set(terms(product["categories"], 100))
        query_terms = set(terms(" ".join([message, *categories, *constraints]), 100))
        if not query_terms:
            return 0.0
        coverage = len(query_terms & document_terms) / len(query_terms)
        title_overlap = len(query_terms & title_terms) / len(query_terms)
        category_overlap = len(query_terms & category_terms) / len(query_terms)
        return coverage * 1.6 + title_overlap * 1.2 + category_overlap * 0.9

    @staticmethod
    def _constraint_score(product: dict[str, Any], constraints: list[dict[str, Any]]) -> float:
        lowered = product["text"].lower()
        document_terms = set(terms(lowered, 500))
        normalized_document = normalized_phrase(lowered)
        score = 0.0
        for item in constraints:
            if not item.get("active", True):
                continue
            value = str(item.get("value", "")).lower().strip()
            attribute = str(item.get("attribute", ""))
            polarity = str(item.get("polarity", "other"))
            if not value:
                continue
            value_terms = set(terms(value))
            overlap = value_terms & document_terms
            coverage = len(overlap) / len(value_terms) if value_terms else 0.0
            exact_phrase = bool(
                len(value_terms) >= 2
                and normalized_phrase(value) in normalized_document
            )
            matched = value in lowered or bool(overlap)
            if attribute == "budget":
                try:
                    price = float(product.get("price"))
                    matched = price <= float(value)
                except (TypeError, ValueError):
                    matched = False
            if polarity == "must":
                score += 1.4 if matched else -0.45
                if matched and len(value_terms) >= 2:
                    score += 0.45 * coverage
                    if exact_phrase:
                        score += min(1.4, 0.55 + 0.18 * len(value_terms))
            elif polarity == "prefer":
                score += 0.75 if matched else 0.0
                if matched and len(value_terms) >= 2:
                    score += 0.25 * coverage
                    if exact_phrase:
                        score += min(0.8, 0.3 + 0.1 * len(value_terms))
            elif polarity == "dislike":
                score += -2.0 if matched else 0.15
        return score

    def facet_distribution(self, candidate_ids: list[str], attribute: str) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for parent_asin in candidate_ids[:100]:
            product = self.products.get(parent_asin)
            if product:
                counts[product["facets"].get(attribute, "unknown")] += 1
        return dict(counts)

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluator.local_evaluator import coarse_category, load_jsonl, searchable_text
MATERIALS = (
    "cotton", "polyester", "nylon", "leather", "wool", "spandex", "silk",
    "rayon", "denim", "suede", "canvas", "rubber",
)
COLORS = (
    "black", "white", "blue", "red", "pink", "green", "brown", "gray",
    "purple", "yellow", "orange", "beige", "gold", "silver",
)
USE_CASES = ("running", "hiking", "winter", "outdoor", "gym", "work", "wedding")
STYLES = ("formal", "casual", "classic", "vintage", "slim", "relaxed")
OFFICIAL_MIX = {"buying": 0.40, "browsing": 0.40, "intent_override": 0.15, "boundary": 0.05}
BALANCED_MIX = {"buying": 0.25, "browsing": 0.25, "intent_override": 0.25, "boundary": 0.25}


def _clean(value: object, limit: int = 120) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip(" \t\r\n.,;:-")[:limit]


def _stable_order(seed: str, value: str) -> str:
    return hashlib.sha256(f"{seed}\0{value}".encode("utf-8")).hexdigest()


def scenario_counts(size: int, mix: dict[str, float]) -> dict[str, int]:
    raw = {name: size * weight for name, weight in mix.items()}
    counts = {name: int(value) for name, value in raw.items()}
    remaining = size - sum(counts.values())
    order = sorted(mix, key=lambda name: (-(raw[name] - counts[name]), name))
    for name in order[:remaining]:
        counts[name] += 1
    return counts


def _first_match(values: tuple[str, ...], text: str) -> str | None:
    lowered = text.lower()
    return next((value for value in values if re.search(rf"\b{re.escape(value)}\b", lowered)), None)


def _constraint(attribute: str, value: object, polarity: str, category: str) -> dict[str, str]:
    return {
        "attribute": attribute,
        "value": _clean(value),
        "polarity": polarity,
        "category_scope": category.lower(),
    }


def product_constraints(product: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    category = _clean(coarse_category([str(item) for item in product.get("categories") or []]), 100)
    text = searchable_text(product)
    constraints: list[dict[str, str]] = []
    material = _first_match(MATERIALS, text)
    color = _first_match(COLORS, text)
    use_case = _first_match(USE_CASES, text)
    style = _first_match(STYLES, text)
    if material:
        constraints.append(_constraint("material", material, "must", category))
    if color:
        constraints.append(_constraint("color", color, "prefer", category))
    if use_case:
        constraints.append(_constraint("use_case", use_case, "prefer", category))
    if style:
        constraints.append(_constraint("style", style, "prefer", category))

    store = _clean(product.get("store"), 60)
    if store and store.lower() not in {"unknown", "none"} and len(store.split()) <= 6:
        constraints.append(_constraint("brand", store, "prefer", category))

    feature_values: list[str] = []
    for value in product.get("features") or []:
        cleaned = _clean(value, 100)
        if 3 <= len(cleaned) <= 100 and 2 <= len(cleaned.split()) <= 14:
            feature_values.append(cleaned)
    if feature_values:
        constraints.append(_constraint("feature", feature_values[0], "prefer", category))

    price = product.get("price")
    if isinstance(price, (int, float)) and 1 <= float(price) <= 5000:
        constraints.append(_constraint("budget", f"{float(price) * 1.10:.2f}", "must", category))

    unique: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in constraints:
        key = (item["attribute"], item["value"].lower())
        if item["value"] and key not in seen:
            seen.add(key)
            unique.append(item)
    return category, unique


def alternate_value(attribute: str, current: str, target_text: str) -> str | None:
    pools = {"material": MATERIALS, "color": COLORS, "style": STYLES, "use_case": USE_CASES}
    for value in pools.get(attribute, ()):
        if value != current.lower() and not re.search(rf"\b{re.escape(value)}\b", target_text.lower()):
            return value
    return None


def _profile(rng: random.Random, constraints: list[dict[str, str]]) -> dict[str, Any]:
    tags = [item["value"] for item in constraints if item["polarity"] == "prefer"][:2]
    rng.shuffle(tags)
    return {
        "summary": "An anonymized shopper profile with weak historical preferences.",
        "preference_tags": tags,
        "purchase_frequency_bucket": rng.choice(["low", "medium", "high"]),
        "average_rating_bucket": rng.choice(["3.5-4.0", "4.0-4.5", "4.5-5.0"]),
    }


def build_sample(
    product: dict[str, Any],
    scenario: str,
    sample_id: str,
    rng: random.Random,
    stress: bool,
) -> dict[str, Any]:
    category, positives = product_constraints(product)
    text = searchable_text(product)
    hard = [dict(item) for item in positives if item["polarity"] == "must"]
    prefer = [dict(item) for item in positives if item["polarity"] == "prefer"]
    if not hard and prefer:
        promoted = dict(prefer.pop(0))
        promoted["polarity"] = "must"
        hard.append(promoted)

    replacement = next(
        (
            item for item in [*hard, *prefer]
            if alternate_value(item["attribute"], item["value"], text)
        ),
        None,
    )
    initial_constraints: list[dict[str, str]] = []
    exclude: list[dict[str, str]] = []
    override: dict[str, Any] | None = None

    if scenario == "buying" and hard:
        initial_constraints.append(dict(hard[0]))
    if scenario == "intent_override" and replacement is not None:
        old_value = alternate_value(replacement["attribute"], replacement["value"], text)
        old = _constraint(replacement["attribute"], old_value, "prefer", category)
        persistent = next(
            (dict(item) for item in prefer if item["attribute"] != replacement["attribute"]),
            None,
        )
        initial_constraints.append(old)
        if persistent:
            initial_constraints.append(persistent)
        override = {
            "turn": rng.choice([3, 4]),
            "attribute": replacement["attribute"],
            "old_value": old["value"],
            "new_constraint": dict(replacement),
            "category_switch": False,
        }
        if stress and int(sample_id.rsplit("_", 1)[-1]) % 5 == 0:
            old_category = "fashion accessories" if "accessor" not in category.lower() else "running shoes"
            initial_constraints = [_constraint("category", old_category, "must", old_category)]
            override = {
                "turn": rng.choice([3, 4]),
                "attribute": "category",
                "old_value": old_category,
                "new_constraint": _constraint("category", category, "must", category),
                "category_switch": True,
            }

    if int(sample_id.rsplit("_", 1)[-1]) % 3 == 0:
        base = next((item for item in positives if item["attribute"] in {"material", "color"}), None)
        if base:
            negative = alternate_value(base["attribute"], base["value"], text)
            if negative:
                exclude.append(_constraint(base["attribute"], negative, "dislike", category))
                if scenario == "buying":
                    initial_constraints.append(dict(exclude[0]))

    target_constraints = [*hard, *prefer, *exclude]
    return {
        "sample_id": sample_id,
        "scenario_type": scenario,
        "user_profile": _profile(rng, positives),
        "ground_truth": {"parent_asin": str(product["parent_asin"])},
        "dynamic": {
            "category": category,
            "target_constraints": target_constraints,
            "initial_constraints": initial_constraints,
            "override": override,
            "template_variant": rng.randrange(6),
            "stress": stress,
        },
    }


def _load_candidates(catalog_path: Path, excluded: set[str], seed: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    with catalog_path.open(encoding="utf-8") as handle:
        for line in handle:
            product = json.loads(line)
            parent_asin = str(product.get("parent_asin", ""))
            if not parent_asin or parent_asin in excluded:
                continue
            category, constraints = product_constraints(product)
            replacement_ok = any(
                alternate_value(item["attribute"], item["value"], searchable_text(product))
                for item in constraints
            )
            if category and len(constraints) >= 3 and replacement_ok:
                candidates.append(product)
    return sorted(candidates, key=lambda item: _stable_order(seed, str(item["parent_asin"])))


def generate_set(
    candidates: list[dict[str, Any]],
    size: int,
    mix: dict[str, float],
    prefix: str,
    seed: str,
    used: set[str],
    stress: bool,
) -> list[dict[str, Any]]:
    available = [item for item in candidates if str(item["parent_asin"]) not in used]
    if len(available) < size:
        raise RuntimeError(f"only {len(available)} eligible products remain; need {size}")
    counts = scenario_counts(size, mix)
    scenarios = [name for name, count in counts.items() for _ in range(count)]
    rng = random.Random(seed)
    rng.shuffle(scenarios)
    selected = available[:size]
    samples: list[dict[str, Any]] = []
    for index, (product, scenario) in enumerate(zip(selected, scenarios), start=1):
        sample_id = f"{prefix}_{index:04d}"
        samples.append(build_sample(product, scenario, sample_id, rng, stress))
        used.add(str(product["parent_asin"]))
    return samples


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate disjoint dynamic comparison v2 datasets")
    parser.add_argument("--catalog", default=str(ROOT / "data" / "catalog.jsonl"))
    parser.add_argument("--public", default=str(ROOT / "data" / "public_set.jsonl"))
    parser.add_argument("--output-dir", default=str(ROOT / "experiments" / "datasets"))
    parser.add_argument("--seed", default="dynamic-comparison-v2-2026-08-30")
    parser.add_argument("--comparison-size", type=int, default=900)
    parser.add_argument("--stress-size", type=int, default=400)
    parser.add_argument("--comparison-name", default="comparison_v2")
    parser.add_argument("--stress-name", default="stress_v2")
    parser.add_argument("--manifest-name", default="dynamic_v2_manifest.json")
    parser.add_argument("--exclude-dataset", action="append", default=[])
    args = parser.parse_args()

    catalog_path = Path(args.catalog).resolve()
    public_path = Path(args.public).resolve()
    output_dir = Path(args.output_dir).resolve()
    public_targets = {
        str(row["ground_truth"]["parent_asin"])
        for row in load_jsonl(public_path)
    }
    excluded_targets = set(public_targets)
    excluded_datasets: list[dict[str, Any]] = []
    for excluded_path in args.exclude_dataset:
        resolved_excluded_path = Path(excluded_path).resolve()
        excluded_rows = load_jsonl(resolved_excluded_path)
        excluded_targets.update(
            str(row["ground_truth"]["parent_asin"])
            for row in excluded_rows
        )
        excluded_datasets.append({
            "path": str(resolved_excluded_path.relative_to(ROOT)),
            "sha256": sha256_file(resolved_excluded_path),
            "sample_count": len(excluded_rows),
        })
    candidates = _load_candidates(catalog_path, excluded_targets, args.seed)
    used: set[str] = set()
    comparison = generate_set(
        candidates, args.comparison_size, OFFICIAL_MIX, args.comparison_name,
        f"{args.seed}:comparison", used, False,
    )
    stress = generate_set(
        candidates, args.stress_size, BALANCED_MIX, args.stress_name,
        f"{args.seed}:stress", used, True,
    )
    comparison_path = output_dir / f"{args.comparison_name}.jsonl"
    stress_path = output_dir / f"{args.stress_name}.jsonl"
    write_jsonl(comparison_path, comparison)
    write_jsonl(stress_path, stress)
    manifest = {
        "generator": "scripts/generate_dynamic_sets.py",
        "seed": args.seed,
        "catalog_sha256": sha256_file(catalog_path),
        "public_set_sha256": sha256_file(public_path),
        "public_target_overlap": 0,
        "cross_set_target_overlap": 0,
        "excluded_datasets": excluded_datasets,
        "datasets": {
            args.comparison_name: {
                "path": str(comparison_path.relative_to(ROOT)),
                "sha256": sha256_file(comparison_path),
                "sample_count": len(comparison),
                "scenario_counts": dict(Counter(item["scenario_type"] for item in comparison)),
            },
            args.stress_name: {
                "path": str(stress_path.relative_to(ROOT)),
                "sha256": sha256_file(stress_path),
                "sample_count": len(stress),
                "scenario_counts": dict(Counter(item["scenario_type"] for item in stress)),
            },
        },
    }
    manifest_path = output_dir / args.manifest_name
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

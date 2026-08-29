from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluator.local_evaluator import catalog_index, evaluate, load_jsonl
from starter.agent import Agent


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_value(*args: str) -> str | None:
    completed = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    value = completed.stdout.strip()
    return value if completed.returncode == 0 and value else None


def iteration_label(value: str) -> str:
    if not re.fullmatch(r"\d{1,3}", value):
        raise argparse.ArgumentTypeError("iteration must be an integer from 1 to 999")
    number = int(value)
    if not 1 <= number <= 999:
        raise argparse.ArgumentTypeError("iteration must be an integer from 1 to 999")
    return f"{number:03d}"


def safe_suffix(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9-]+", "-", value.lower()).strip("-")
    if value and not cleaned:
        raise argparse.ArgumentTypeError("suffix must contain a letter or number")
    return cleaned


def public_summary(result: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in result.items()
        if key not in {"sessions"}
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one reproducible shopping-agent evaluation")
    parser.add_argument("--iteration", required=True, type=iteration_label)
    parser.add_argument("--mode", choices=("off", "auto", "always"), default="off")
    parser.add_argument("--suffix", default="", type=safe_suffix)
    parser.add_argument("--catalog", default=str(ROOT / "data" / "catalog.jsonl"))
    parser.add_argument("--dataset", default=str(ROOT / "data" / "public_set.jsonl"))
    parser.add_argument("--output")
    args = parser.parse_args()

    catalog_path = Path(args.catalog).resolve()
    dataset_path = Path(args.dataset).resolve()
    if not catalog_path.is_file():
        parser.error(f"catalog not found: {catalog_path}")
    if not dataset_path.is_file():
        parser.error(f"dataset not found: {dataset_path}")

    result_name = f"iter-{args.iteration}"
    if args.suffix:
        result_name += f"-{args.suffix}"
    output_path = (
        Path(args.output).resolve()
        if args.output
        else ROOT / "experiments" / "results" / f"{result_name}.json"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    os.environ["SHOPPING_LLM_MODE"] = args.mode
    started_at = datetime.now(timezone.utc)
    started_clock = time.perf_counter()
    samples = load_jsonl(dataset_path)
    catalog_ids, categories, products = catalog_index(catalog_path)
    result = evaluate(
        Agent(catalog_path),
        samples,
        catalog_ids,
        categories,
        products,
    )
    elapsed = time.perf_counter() - started_clock

    misses = [
        item["sample_id"]
        for item in result.get("sessions", [])
        if not item.get("hit")
    ]
    result["run_metadata"] = {
        "iteration": args.iteration,
        "suffix": args.suffix or None,
        "started_at_utc": started_at.isoformat(),
        "elapsed_seconds": round(elapsed, 6),
        "git_branch": git_value("branch", "--show-current"),
        "git_commit": git_value("rev-parse", "HEAD"),
        "git_dirty": bool(git_value("status", "--porcelain")),
        "llm_mode": args.mode,
        "intent_model": os.environ.get("SHOPPING_LLM_MODEL") or None,
        "agent_model": os.environ.get("SHOPPING_AGENT_MODEL") or None,
        "judge_model": os.environ.get("SHOPPING_JUDGE_MODEL") or None,
        "dataset": str(dataset_path),
        "dataset_sha256": sha256_file(dataset_path),
        "catalog": str(catalog_path),
        "catalog_sha256": sha256_file(catalog_path),
        "miss_count": len(misses),
        "miss_sample_ids": misses,
    }

    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    summary = public_summary(result)
    summary["result_file"] = str(output_path)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

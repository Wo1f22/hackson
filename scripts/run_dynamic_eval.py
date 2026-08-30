from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluator.dynamic_evaluator import evaluate_dynamic, load_dynamic
from evaluator.local_evaluator import catalog_index
from scripts.run_eval import git_value, sha256_file
from starter.agent import Agent


def main() -> None:
    parser = argparse.ArgumentParser(description="Run dynamic v2 evaluation with state and engineering audit")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--catalog", default=str(ROOT / "data" / "catalog.jsonl"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--trace")
    parser.add_argument("--mode", choices=("off", "auto", "always"), default="off")
    parser.add_argument("--ablation", default=os.getenv("SHOPPING_ABLATION", "current"))
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    dataset_path = Path(args.dataset).resolve()
    catalog_path = Path(args.catalog).resolve()
    output_path = Path(args.output).resolve()
    trace_path = Path(args.trace).resolve() if args.trace else output_path.with_suffix(".trace.jsonl")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    os.environ["SHOPPING_LLM_MODE"] = args.mode
    os.environ["SHOPPING_ABLATION"] = args.ablation

    samples = load_dynamic(dataset_path)
    if args.limit is not None:
        samples = samples[:max(0, args.limit)]
    catalog_ids, _, _ = catalog_index(catalog_path)
    started_at = datetime.now(timezone.utc)
    started_clock = time.perf_counter()
    with trace_path.open("w", encoding="utf-8") as trace_handle:
        result = evaluate_dynamic(Agent(catalog_path), samples, catalog_ids, trace_handle)
    elapsed = time.perf_counter() - started_clock
    result["run_metadata"] = {
        "started_at_utc": started_at.isoformat(),
        "elapsed_seconds": round(elapsed, 6),
        "git_branch": git_value("branch", "--show-current"),
        "git_commit": git_value("rev-parse", "HEAD"),
        "git_dirty": bool(git_value("status", "--porcelain")),
        "llm_mode": args.mode,
        "ablation": args.ablation,
        "sample_limit": args.limit,
        "dataset": str(dataset_path),
        "dataset_sha256": sha256_file(dataset_path),
        "catalog": str(catalog_path),
        "catalog_sha256": sha256_file(catalog_path),
        "trace": str(trace_path),
        "trace_sha256": sha256_file(trace_path),
    }
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {key: value for key, value in result.items() if key != "sessions"}
    summary["result_file"] = str(output_path)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

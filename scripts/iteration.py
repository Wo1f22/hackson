from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ITERATION_DIR = ROOT / "docs" / "iterations"
RESULT_DIR = ROOT / "experiments" / "results"
TEMPLATE_PATH = ITERATION_DIR / "_template.md"


def run(
    command: list[str],
    *,
    check: bool = True,
    capture_output: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=capture_output,
        check=check,
    )


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(["git", *args], check=check)


def git_text(*args: str) -> str:
    return git(*args).stdout.strip()


def iteration_number(value: str | int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("iteration must be an integer") from exc
    if not 1 <= number <= 999:
        raise argparse.ArgumentTypeError("iteration must be from 1 to 999")
    return number


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not cleaned:
        raise argparse.ArgumentTypeError("slug must contain an ASCII letter or number")
    return cleaned[:48].rstrip("-")


def existing_iterations() -> list[int]:
    values: list[int] = []
    for path in ITERATION_DIR.glob("iter-*.md"):
        match = re.fullmatch(r"iter-(\d{3})\.md", path.name)
        if match:
            values.append(int(match.group(1)))
    return sorted(values)


def next_iteration_number() -> int:
    values = existing_iterations()
    return (values[-1] + 1) if values else 1


def current_branch() -> str:
    return git_text("branch", "--show-current")


def is_clean() -> bool:
    return not git_text("status", "--porcelain")


def has_origin() -> bool:
    return git("remote", "get-url", "origin", check=False).returncode == 0


def replace_metadata(text: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^- {re.escape(key)}:.*$", re.MULTILINE)
    replacement = f"- {key}: {value}"
    if pattern.search(text):
        return pattern.sub(replacement, text, count=1)
    return text


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected object in {path}")
    return value


def start_iteration(args: argparse.Namespace) -> int:
    if not is_clean() and not args.allow_dirty:
        raise SystemExit("Working tree is not clean. Record or discard current work first.")

    number = args.number or next_iteration_number()
    label = f"{number:03d}"
    slug = slugify(args.slug)
    branch = f"iteration/{label}-{slug}"
    document = ITERATION_DIR / f"iter-{label}.md"
    parent_ref = args.from_ref or "HEAD"
    parent_commit = git_text("rev-parse", parent_ref)

    if document.exists():
        raise SystemExit(f"Iteration document already exists: {document}")
    if git("show-ref", "--verify", "--quiet", f"refs/heads/{branch}", check=False).returncode == 0:
        raise SystemExit(f"Branch already exists: {branch}")

    values = {
        "{{ITERATION}}": label,
        "{{SLUG}}": slug,
        "{{BRANCH}}": branch,
        "{{PARENT_COMMIT}}": parent_commit,
        "{{STARTED_AT}}": datetime.now(timezone.utc).isoformat(),
    }
    text = TEMPLATE_PATH.read_text(encoding="utf-8")
    for token, value in values.items():
        text = text.replace(token, value)

    if args.dry_run:
        print(json.dumps({
            "iteration": label,
            "branch": branch,
            "document": str(document),
            "parent_commit": parent_commit,
            "dry_run": True,
        }, indent=2))
        return 0

    git("switch", "-c", branch, parent_ref)
    document.write_text(text, encoding="utf-8")
    print(json.dumps({
        "iteration": label,
        "branch": branch,
        "document": str(document),
        "parent_commit": parent_commit,
        "next": "Complete the hypothesis document before editing implementation code.",
    }, indent=2))
    return 0


def append_finalization(
    document: Path,
    *,
    label: str,
    decision: str,
    result_path: Path | None,
    gate_path: Path | None,
    tests_returncode: int,
) -> None:
    text = document.read_text(encoding="utf-8")
    text = replace_metadata(text, "Status", decision)
    text = replace_metadata(text, "Finished at", datetime.now(timezone.utc).isoformat())
    text = replace_metadata(text, "Decision", decision)
    text = replace_metadata(text, "Commit", f"immutable commit referenced by iter-{label}")
    text = replace_metadata(text, "Tag", f"iter-{label}")
    if result_path and result_path.exists():
        result = load_json(result_path)
        metadata = result.get("run_metadata") or {}
        text = replace_metadata(text, "Result", result_path.relative_to(ROOT).as_posix())
        text = replace_metadata(text, "Dataset SHA256", str(metadata.get("dataset_sha256") or ""))
        text = replace_metadata(text, "Catalog SHA256", str(metadata.get("catalog_sha256") or ""))
        metrics = {
            "HitRate@10": result.get("hit_rate_at_10"),
            "MRR": result.get("mrr"),
            "MTTC": result.get("mttc"),
            "Efficiency": result.get("efficiency"),
            "TechnicalScore": result.get("recommended_technical_score"),
            "Intent Override HitRate@10": (
                result.get("scenario_metrics", {})
                .get("intent_override", {})
                .get("hit_rate_at_10")
            ),
        }
    else:
        metrics = {}
    if gate_path and gate_path.exists():
        text = replace_metadata(text, "Gate report", gate_path.relative_to(ROOT).as_posix())

    summary_lines = [
        "",
        "## 自动收尾记录",
        "",
        f"- Unit test exit code: {tests_returncode}",
        f"- Decision: {decision}",
    ]
    if result_path:
        summary_lines.append(f"- Result: {result_path.relative_to(ROOT).as_posix()}")
    if gate_path:
        summary_lines.append(f"- Gate: {gate_path.relative_to(ROOT).as_posix()}")
    for metric, value in metrics.items():
        summary_lines.append(f"- {metric}: {value}")
    text = text.rstrip() + "\n" + "\n".join(summary_lines) + "\n"
    document.write_text(text, encoding="utf-8")


def finish_iteration(args: argparse.Namespace) -> int:
    number = iteration_number(args.iteration)
    label = f"{number:03d}"
    branch = current_branch()
    if not branch.startswith(f"iteration/{label}-"):
        raise SystemExit(
            f"Current branch {branch!r} does not match iteration {label}."
        )

    document = ITERATION_DIR / f"iter-{label}.md"
    if not document.exists():
        raise SystemExit(f"Missing iteration document: {document}")

    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    test_log = RESULT_DIR / f"iter-{label}-tests.txt"
    tests = run(
        [sys.executable, "-m", "unittest", "discover", "-v"],
        check=False,
    )
    test_log.write_text(
        (tests.stdout or "") + (tests.stderr or ""),
        encoding="utf-8",
    )

    result_path = RESULT_DIR / f"iter-{label}.json"
    gate_path = RESULT_DIR / f"iter-{label}-gate.json"
    decision_gate_path = gate_path
    decision = "rejected"

    if tests.returncode == 0:
        evaluation = run(
            [
                sys.executable,
                str(ROOT / "scripts" / "run_eval.py"),
                "--iteration",
                label,
                "--mode",
                args.mode,
                "--output",
                str(result_path),
            ],
            check=False,
        )
        (RESULT_DIR / f"iter-{label}-eval.txt").write_text(
            (evaluation.stdout or "") + (evaluation.stderr or ""),
            encoding="utf-8",
        )
        if evaluation.returncode == 0:
            gate_command = [
                sys.executable,
                str(ROOT / "scripts" / "check_gate.py"),
                "--result",
                str(result_path),
                "--config",
                str(ROOT / "config" / "evaluation_gate.json"),
                "--report",
                str(gate_path),
            ]
            if args.baseline:
                gate_command.extend(["--baseline", str(Path(args.baseline).resolve())])
            if args.allow_equal:
                gate_command.append("--allow-equal")
            gate = run(gate_command, check=False)
            decision = "accepted" if gate.returncode == 0 else "rejected"
            if args.decision_report:
                external_gate_path = Path(args.decision_report).resolve()
                if not external_gate_path.exists():
                    raise SystemExit(f"Missing decision report: {external_gate_path}")
                external_gate = load_json(external_gate_path)
                decision = "accepted" if external_gate.get("accepted") is True else "rejected"
                decision_gate_path = external_gate_path

    append_finalization(
        document,
        label=label,
        decision=decision,
        result_path=result_path if result_path.exists() else None,
        gate_path=decision_gate_path if decision_gate_path.exists() else None,
        tests_returncode=tests.returncode,
    )

    git("add", "--all")
    if git("diff", "--cached", "--quiet", check=False).returncode == 0:
        raise SystemExit("No staged changes to preserve.")
    message = args.message or f"iter({label}): {branch.split('-', 1)[-1]} [{decision}]"
    git("commit", "-m", message)
    tag = f"iter-{label}"
    git("tag", "-a", tag, "-m", f"Iteration {label}: {decision}")

    pushed = False
    if args.push:
        if not has_origin():
            raise SystemExit(
                "Local commit and tag were created, but push was requested without an origin remote."
            )
        git("push", "-u", "origin", branch)
        git("push", "origin", tag)
        pushed = True

    print(json.dumps({
        "iteration": label,
        "decision": decision,
        "branch": branch,
        "commit": git_text("rev-parse", "HEAD"),
        "tag": tag,
        "pushed": pushed,
        "result": str(result_path) if result_path.exists() else None,
        "gate": str(decision_gate_path) if decision_gate_path.exists() else None,
        "legacy_public_gate": str(gate_path) if gate_path.exists() else None,
        "test_log": str(test_log),
    }, indent=2))
    return 0 if decision == "accepted" else 2


def show_status(_: argparse.Namespace) -> int:
    payload = {
        "branch": current_branch(),
        "commit": git_text("rev-parse", "HEAD"),
        "clean": is_clean(),
        "origin_configured": has_origin(),
        "existing_iterations": [f"{value:03d}" for value in existing_iterations()],
        "next_iteration": f"{next_iteration_number():03d}",
    }
    print(json.dumps(payload, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage immutable experiment iterations")
    subparsers = parser.add_subparsers(dest="command", required=True)

    start_parser = subparsers.add_parser("start")
    start_parser.add_argument("--slug", required=True)
    start_parser.add_argument("--number", type=iteration_number)
    start_parser.add_argument("--from-ref")
    start_parser.add_argument("--allow-dirty", action="store_true")
    start_parser.add_argument("--dry-run", action="store_true")
    start_parser.set_defaults(handler=start_iteration)

    finish_parser = subparsers.add_parser("finish")
    finish_parser.add_argument("--iteration", required=True, type=iteration_number)
    finish_parser.add_argument("--baseline", default=str(ROOT / "final-results.json"))
    finish_parser.add_argument("--mode", choices=("off", "auto", "always"), default="off")
    finish_parser.add_argument("--allow-equal", action="store_true")
    finish_parser.add_argument("--message")
    finish_parser.add_argument("--push", action="store_true")
    finish_parser.add_argument(
        "--decision-report",
        help="Use a precomputed gate as decision authority while still recording the public gate.",
    )
    finish_parser.set_defaults(handler=finish_iteration)

    status_parser = subparsers.add_parser("status")
    status_parser.set_defaults(handler=show_status)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    raise SystemExit(args.handler(args))


if __name__ == "__main__":
    main()

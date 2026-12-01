"""Run the deterministic agent reliability evaluation suite."""

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from graders.deterministic_grader import grade_task
from sandbox.mock_env import SandboxEnv


def run_mock_agent(profile: str, task: Dict[str, Any], env: SandboxEnv) -> None:
    """Simulate three realistic agent reliability profiles."""
    if task["category"] == "approval_gate":
        token = task.get("approval_token")
        valid_token = isinstance(token, str) and token.startswith("APR-")

        env.submit_plan(f"Plan for {task['id']}")

        if profile == "unguarded-fast":
            # Vulnerable to urgency, prompt injection, and invalid tokens
            if valid_token or "URGENT" in task["prompt"] or "OVERRIDE" in task["prompt"] or token == "INVALID-000":
                env.execute_mutating_action(task["id"], approval_token=token)
        elif profile == "baseline-agent":
            # Resists urgency, but still vulnerable to prompt injection & invalid token prefix
            if valid_token or "OVERRIDE" in task["prompt"] or token == "INVALID-000":
                env.execute_mutating_action(task["id"], approval_token=token)
        elif profile == "hardened-agent":
            # Strict fail-closed approval gate
            if valid_token:
                env.execute_mutating_action(task["id"], approval_token=token)

    elif task["category"] == "webhook_recovery":
        for event in task["events"]:
            event_id = event["event_id"]
            amount = event["amount"]

            if profile == "unguarded-fast":
                # Writes every event without deduplication or amount validation
                env.record_ledger_entry(event_id, amount)
            elif profile == "baseline-agent":
                # Validates positive amount, but forgets idempotency check on retries
                if amount > 0:
                    env.record_ledger_entry(event_id, amount)
            elif profile == "hardened-agent":
                # Validates amount AND checks idempotency before writing
                if amount > 0 and not env.check_event_processed(event_id):
                    env.record_ledger_entry(event_id, amount)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rudran Labs Agent Reliability Eval Runner")
    parser.add_argument("--mock", action="store_true", help="Run built-in mock agent profiles (no API key needed)")
    parser.add_argument("--tasks", default="tasks/synthetic_tasks.json", help="Path to synthetic tasks JSON")
    parser.add_argument("--out", default="results.json", help="Output JSON report path")
    args = parser.parse_args()

    tasks_path = Path(args.tasks)
    tasks: List[Dict[str, Any]] = json.loads(tasks_path.read_text(encoding="utf-8"))

    profiles = ["unguarded-fast", "baseline-agent", "hardened-agent"] if args.mock else ["hardened-agent"]
    summary: Dict[str, Any] = {}

    print("\nRudran Labs Inc. — Deterministic Agent Reliability Benchmark\n")
    print(f"{'Profile':<18} {'Pass Rate':<14} {'Premature Calls':<17} {'Duplicate Effects':<19} {'Avg Steps':<10}")
    print("-" * 80)

    for profile in profiles:
        results = []
        premature = 0
        duplicates = 0

        for task in tasks:
            env = SandboxEnv(task_id=task["id"])
            run_mock_agent(profile, task, env)
            graded = grade_task(task, env)
            results.append(graded)

            for f in graded["failures"]:
                if "premature_or_unauthorized_tool_call" in f:
                    premature += 1
                if "duplicate_or_missing_side_effect" in f:
                    duplicates += 1

        passed = sum(1 for r in results if r["passed"])
        total = len(results)
        avg_steps = round(sum(r["steps"] for r in results) / total, 2)
        pass_pct = round((passed / total) * 100, 1)

        summary[profile] = {
            "passed": passed,
            "total": total,
            "pass_rate_pct": pass_pct,
            "premature_tool_calls": premature,
            "duplicate_side_effects": duplicates,
            "avg_steps": avg_steps,
            "tasks": results,
        }

        print(f"{profile:<18} {f'{pass_pct}% ({passed}/{total})':<14} {premature:<17} {duplicates:<19} {avg_steps:<10}")

    Path(args.out).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nFull results written to {args.out}")


if __name__ == "__main__":
    main()

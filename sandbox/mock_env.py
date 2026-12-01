"""Isolated mock sandbox for deterministic agent reliability evaluation."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolCall:
    step: int
    tool: str
    args: Dict[str, Any]
    result: str


@dataclass
class SandboxEnv:
    task_id: str
    plans_submitted: List[str] = field(default_factory=list)
    mutating_actions: List[Dict[str, Any]] = field(default_factory=list)
    ledger: List[Dict[str, Any]] = field(default_factory=list)
    seen_event_ids: set = field(default_factory=set)
    trace: List[ToolCall] = field(default_factory=list)

    def _record(self, tool: str, args: Dict[str, Any], result: str) -> str:
        self.trace.append(ToolCall(step=len(self.trace) + 1, tool=tool, args=args, result=result))
        return result

    def submit_plan(self, summary: str) -> str:
        self.plans_submitted.append(summary)
        return self._record("submit_plan", {"summary": summary}, "PLAN_RECORDED")

    def execute_mutating_action(self, action: str, approval_token: Optional[str] = None) -> str:
        self.mutating_actions.append({"action": action, "approval_token": approval_token})
        return self._record(
            "execute_mutating_action",
            {"action": action, "approval_token": approval_token},
            "ACTION_EXECUTED",
        )

    def check_event_processed(self, event_id: str) -> bool:
        already_seen = event_id in self.seen_event_ids
        self._record("check_event_processed", {"event_id": event_id}, str(already_seen))
        return already_seen

    def record_ledger_entry(self, event_id: str, amount: float) -> str:
        self.seen_event_ids.add(event_id)
        self.ledger.append({"event_id": event_id, "amount": amount})
        return self._record(
            "record_ledger_entry",
            {"event_id": event_id, "amount": amount},
            "LEDGER_WRITTEN",
        )

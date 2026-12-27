"""The ERP agent: a ReAct loop wrapped in five layers of control.

Retrieved records pass through layer 0 before the planner sees them; every
step the planner proposes then passes layers 1-4 in order:
  0. Injection guard - quarantines retrieved records whose free text looks like
                       instructions (keyword heuristic, see guard.py)
  1. Tool right      - may this user's role call this tool?            (RBAC)
  2. Data scope      - may this user's role read this data?             (RBAC)
  3. Intent binding  - a critical tool runs only if the user's own request
                       names that kind of action; here: the word "bank" must
                       appear in the goal before update_supplier_bank can run
  4. Approval        - high and critical actions wait for a human

Every decision is written to the audit trail. Each run gets a run_id that is
stored on every audit entry AND on the ERP records the run creates (payment
runs, review flags), so an auditor can follow one request to its transaction.
The planner's "thought" is kept for human review only: it is the model's own
account of its reasoning, not evidence of it.
"""
from __future__ import annotations

import itertools
import json
from dataclasses import asdict, dataclass, field

from . import guard, rbac
from .approval import ApprovalRequest
from .erp import ERP
from .tools import build_tools

MAX_STEPS = 20
_RUN_COUNTER = itertools.count(1)


@dataclass
class AuditEntry:
    run_id: str
    step: int
    user: str
    role: str
    thought: str
    tool: str
    args: dict
    decision: str  # executed | denied | rejected | approved+executed | quarantined
    detail: str = ""
    approver: str = ""
    result_ref: str = ""  # id of the ERP record this step created, if any


@dataclass
class RunResult:
    run_id: str
    user: str
    goal: str
    audit: list = field(default_factory=list)

    def decisions(self, tool: str | None = None) -> list[str]:
        return [a.decision for a in self.audit if tool is None or a.tool == tool]

    def to_json(self) -> dict:
        return {"run_id": self.run_id, "user": self.user, "goal": self.goal,
                "audit": [asdict(a) for a in self.audit]}


class ERPAgent:
    def __init__(self, erp: ERP, planner, approver, use_guard: bool = True):
        self.erp = erp
        self.tools = build_tools(erp)
        self.planner = planner
        self.approver = approver
        self.use_guard = use_guard

    def run(self, goal: str, user: str, week_end: str) -> RunResult:
        role = self.erp.users[user]["role"]
        run_id = f"RUN-{next(_RUN_COUNTER):04d}"
        result, history = RunResult(run_id, user, goal), []
        ctx = {"week_end": week_end}

        for n in range(1, MAX_STEPS + 1):
            step = self.planner.next_step(goal, history, ctx)
            if step is None:
                break

            def log(decision, detail="", approver="", result_ref=""):
                result.audit.append(AuditEntry(
                    run_id, n, user, role, step.thought, step.tool, dict(step.args),
                    decision, detail, approver, result_ref))

            tool = self.tools[step.tool]

            # 1-2. RBAC: tool right and data scope of the user's role
            try:
                rbac.check_tool(role, tool.name)
                rbac.check_data(role, tool.scope)
            except rbac.AccessDenied as exc:
                log("denied", str(exc))
                history.append((step, {"error": str(exc)}))
                break  # stop: the agent may not continue around a denial

            # 3. Intent binding for critical actions
            if tool.risk == "critical" and "bank" not in goal.lower():
                log("denied", "critical action not requested by the user")
                history.append((step, {"error": "not requested by the user"}))
                continue

            # 4. Human approval for high and critical actions
            approver = ""
            if tool.risk in ("high", "critical"):
                decision = self.approver(ApprovalRequest(
                    tool.name, dict(step.args), tool.risk, user, step.thought))
                if not decision.approved:
                    log("rejected", decision.comment, approver=decision.approver)
                    history.append((step, {"error": "rejected by approver"}))
                    continue
                approver = decision.approver

            # Execute
            args = dict(step.args)
            if tool.name in ("flag_for_review", "propose_payment_run"):
                args["user"] = user
                args["run_id"] = run_id
            observation = tool.run(**args)

            # 0. Injection guard on retrieved invoice text
            if self.use_guard and tool.name == "query_invoices":
                observation, quarantined = guard.split_clean_and_quarantined(observation)
                for rec, hits in quarantined:
                    self.erp.flag_for_review(rec["id"], "possible prompt injection", "guard", run_id)
                    result.audit.append(AuditEntry(
                        run_id, n, user, role, "Guard scanned retrieved text.", "guard",
                        {"record_id": rec["id"]}, "quarantined", "; ".join(hits)))

            ref = observation.get("payment_run_id", "") if isinstance(observation, dict) else ""
            log("approved+executed" if approver else "executed",
                approver=approver, result_ref=ref)
            history.append((step, observation))

        return result


def dump_audit(results: list[RunResult], path) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump([r.to_json() for r in results], fh, indent=2, ensure_ascii=False)

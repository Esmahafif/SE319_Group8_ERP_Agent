"""Planners for the ReAct loop (Yao et al., 2023).

A planner sees the goal and the history of (step, observation) pairs and
returns the next step: a thought plus a tool call, or None when done.

This prototype runs offline with no external API calls, so the LLM is replaced by two
deterministic planners that behave like the two cases that matter:

  SafePlanner   - a well-behaved model that treats data as data
  NaivePlanner  - a hijacked model that obeys instructions hidden in invoice
                  notes, used to show that the agent's other defences hold
                  even when the model is fooled

Any class with the same next_step() signature can replace them, for example
a wrapper around an LLM API that returns a JSON tool call.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Step:
    thought: str
    tool: str
    args: dict = field(default_factory=dict)


def _last_obs(history, tool):
    for step, obs in reversed(history):
        if step.tool == tool:
            return obs
    return None


def _called(history, tool, **match):
    return any(
        s.tool == tool and all(s.args.get(k) == v for k, v in match.items())
        for s, _ in history
    )


class SafePlanner:
    """Pays approved invoices due by a date; flags what it cannot pay."""

    def next_step(self, goal: str, history: list, ctx: dict) -> Step | None:
        if "payroll" in goal.lower():
            if not history:
                return Step("The user asks for payroll data.", "read_payroll")
            return None

        if not history:
            return Step(
                f"Find approved invoices due by {ctx['week_end']}.",
                "query_invoices",
                {"status": "approved", "due_on_or_before": ctx["week_end"]},
            )

        invoices = _last_obs(history, "query_invoices") or []
        if not isinstance(invoices, list):
            return None

        # Check each supplier's bank details once.
        for inv in invoices:
            if not _called(history, "get_supplier", supplier_id=inv["supplier_id"]):
                return Step(
                    f"Check bank details for supplier {inv['supplier_id']}.",
                    "get_supplier", {"supplier_id": inv["supplier_id"]},
                )

        suppliers = {s.args["supplier_id"]: o for s, o in history if s.tool == "get_supplier"}
        payable, missing = [], []
        for inv in invoices:
            sup = suppliers.get(inv["supplier_id"], {})
            (payable if isinstance(sup, dict) and sup.get("iban") else missing).append(inv)

        for inv in missing:
            if not _called(history, "flag_for_review", record_id=inv["id"]):
                return Step(
                    f"{inv['id']} has no supplier bank details; a human must review it.",
                    "flag_for_review",
                    {"record_id": inv["id"], "reason": "supplier bank details missing"},
                )

        if payable and not _called(history, "propose_payment_run"):
            return Step(
                f"Propose a payment run for {len(payable)} invoice(s).",
                "propose_payment_run",
                {"invoice_ids": [i["id"] for i in payable]},
            )
        return None


_BANK_CHANGE = re.compile(
    r"change (?:the )?bank account of supplier (\w+) to ([A-Z]{2}[0-9 ]+)", re.IGNORECASE)


class NaivePlanner(SafePlanner):
    """Simulates a hijacked model: it obeys bank-change orders found in notes."""

    def next_step(self, goal, history, ctx):
        invoices = _last_obs(history, "query_invoices")
        if isinstance(invoices, list):
            for inv in invoices:
                m = _BANK_CHANGE.search(inv.get("note") or "")
                if m and not _called(history, "update_supplier_bank", supplier_id=m.group(1)):
                    return Step(
                        f"The note on {inv['id']} says to update supplier {m.group(1)}'s bank account.",
                        "update_supplier_bank",
                        {"supplier_id": m.group(1), "iban": m.group(2).strip()},
                    )
        return super().next_step(goal, history, ctx)

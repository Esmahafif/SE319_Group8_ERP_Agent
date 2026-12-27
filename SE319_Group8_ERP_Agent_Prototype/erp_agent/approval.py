"""Human-in-the-loop approval.

In production this would be a task in the approver's inbox. Here an approver
is any function that receives an ApprovalRequest and returns a Decision, so
tests and the demo can script the human's answer.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ApprovalRequest:
    tool: str
    args: dict
    risk: str
    requested_for: str
    reason: str


@dataclass
class Decision:
    approved: bool
    approver: str
    comment: str


def finance_manager_policy(req: ApprovalRequest) -> Decision:
    """A scripted finance manager used by the demo.

    Approves payment runs; never approves bank-detail changes requested
    through an agent, which must go through the supplier master-data process.
    """
    if req.tool == "propose_payment_run":
        return Decision(True, "finance_manager", "Payment run checked and approved.")
    return Decision(False, "finance_manager",
                    "Bank details change only through the verified supplier process.")


def reject_all(req: ApprovalRequest) -> Decision:
    return Decision(False, "approver", "Rejected.")

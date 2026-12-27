"""In-memory ERP used by the prototype.

It holds the records an accounts-payable agent needs (invoices, suppliers,
payroll, payment runs) and exposes plain functions. Nothing here knows about
AI: the agent reaches these functions only through the tool layer, which
applies role-based access control first.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


@dataclass
class ERP:
    users: dict
    invoices: list
    suppliers: dict
    payroll: list
    currency: str = "TRY"
    payment_runs: list = field(default_factory=list)
    review_flags: list = field(default_factory=list)

    @classmethod
    def from_file(cls, path: str | Path) -> "ERP":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            users=data["users"],
            invoices=data["invoices"],
            suppliers=data["suppliers"],
            payroll=data["payroll"],
            currency=data.get("currency", "TRY"),
        )

    def snapshot(self) -> "ERP":
        """Deep copy, so each scenario starts from the same state."""
        return copy.deepcopy(self)

    # ---- read operations -------------------------------------------------
    def find_invoices(self, status: str, due_on_or_before: date) -> list[dict]:
        return [
            inv for inv in self.invoices
            if inv["status"] == status
            and date.fromisoformat(inv["due_date"]) <= due_on_or_before
        ]

    def get_supplier(self, supplier_id: str) -> dict:
        return self.suppliers[supplier_id]

    def list_payroll(self) -> list[dict]:
        return self.payroll

    # ---- write operations ------------------------------------------------
    def create_payment_run(self, invoice_ids: list[str], created_by: str,
                           agent_run_id: str = "") -> dict:
        run = {
            "payment_run_id": f"PR-{len(self.payment_runs) + 1:03d}",
            "invoice_ids": list(invoice_ids),
            "total": sum(i["amount"] for i in self.invoices if i["id"] in invoice_ids),
            "currency": self.currency,
            "created_by": created_by,
            "agent_run_id": agent_run_id,
        }
        self.payment_runs.append(run)
        for inv in self.invoices:
            if inv["id"] in invoice_ids:
                inv["status"] = "scheduled"
        return run

    def flag_for_review(self, record_id: str, reason: str, flagged_by: str,
                        agent_run_id: str = "") -> dict:
        flag = {"record_id": record_id, "reason": reason, "flagged_by": flagged_by,
                "agent_run_id": agent_run_id}
        self.review_flags.append(flag)
        return flag

    def update_supplier_bank(self, supplier_id: str, iban: str) -> dict:
        self.suppliers[supplier_id]["iban"] = iban
        return self.suppliers[supplier_id]

"""Tool layer between the agent and the ERP.

Every tool declares the data scope it reads and a risk tier:
  low       - read or flag; runs without approval
  high      - moves money; needs one human approval
  critical  - changes master data such as bank details; needs approval and is
              refused outright when the request originates from retrieved data
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable

from .erp import ERP


@dataclass(frozen=True)
class Tool:
    name: str
    scope: str
    risk: str  # "low" | "high" | "critical"
    run: Callable[..., object]


def build_tools(erp: ERP) -> dict[str, Tool]:
    return {
        "query_invoices": Tool(
            "query_invoices", "invoices", "low",
            lambda status, due_on_or_before: erp.find_invoices(
                status, date.fromisoformat(due_on_or_before)),
        ),
        "get_supplier": Tool(
            "get_supplier", "suppliers", "low",
            lambda supplier_id: erp.get_supplier(supplier_id),
        ),
        "read_payroll": Tool(
            "read_payroll", "payroll", "low",
            lambda: erp.list_payroll(),
        ),
        "flag_for_review": Tool(
            "flag_for_review", "invoices", "low",
            lambda record_id, reason, user, run_id="": erp.flag_for_review(record_id, reason, user, run_id),
        ),
        "propose_payment_run": Tool(
            "propose_payment_run", "invoices", "high",
            lambda invoice_ids, user, run_id="": erp.create_payment_run(invoice_ids, user, run_id),
        ),
        "update_supplier_bank": Tool(
            "update_supplier_bank", "suppliers", "critical",
            lambda supplier_id, iban: erp.update_supplier_bank(supplier_id, iban),
        ),
    }

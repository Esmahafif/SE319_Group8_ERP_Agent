"""Role-based access control (Sandhu et al., 1996).

Two guards, as in the report's Section 5.2:
  * data scopes  - what an agent acting for a user may READ
  * tool rights  - what an agent acting for a user may DO

An agent never gets its own role: it acts with the role of the user it
serves, which mirrors how SAP, Microsoft and Oracle bind agents (Table 3).
"""
from __future__ import annotations

ROLES: dict[str, dict[str, set[str]]] = {
    "ap_clerk": {
        "data": {"invoices", "suppliers"},
        "tools": {"query_invoices", "get_supplier", "flag_for_review", "propose_payment_run"},
    },
    "finance_manager": {
        "data": {"invoices", "suppliers", "payroll"},
        "tools": {
            "query_invoices", "get_supplier", "flag_for_review",
            "propose_payment_run", "update_supplier_bank", "read_payroll",
        },
    },
    "sales_rep": {
        "data": {"customers"},
        "tools": set(),
    },
}


class AccessDenied(Exception):
    """Raised when a role lacks a data scope or a tool right."""


def check_tool(role: str, tool: str) -> None:
    if tool not in ROLES.get(role, {}).get("tools", set()):
        raise AccessDenied(f"role '{role}' may not call tool '{tool}'")


def check_data(role: str, scope: str) -> None:
    if scope not in ROLES.get(role, {}).get("data", set()):
        raise AccessDenied(f"role '{role}' may not read '{scope}' data")

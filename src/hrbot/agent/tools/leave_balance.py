"""The mock HR tool: the caller's own leave balance (plan.md § Agent loop "Mock HR identity").

`get_leave_balance` takes a leave type and nothing else. The employee is resolved on the server
from the authenticated principal, so the model cannot ask for someone else's balance: an
`employee_id` it invents never reaches this module (the loop drops undeclared arguments) and
would not be read if it did.

The data is `data/mock_hr/employees.json`: synthetic records only (FR-007, FR-012).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from hrbot.agent.tools.registry import ToolContext, ToolOutput
from hrbot.api.principal import Principal
from hrbot.config import Settings

EMPLOYEES_PATH = Path("data/mock_hr/employees.json")
LEAVE_TYPES = ("vacation", "sick", "parental")

Employee = Mapping[str, Any]

LEAVE_BALANCE_SPEC: Mapping[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_leave_balance",
        "description": (
            "The remaining leave balance, in days, of the employee who is asking. "
            "It always answers for the caller; it cannot look up another employee."
        ),
        "parameters": {
            "type": "object",
            "properties": {"leave_type": {"type": "string", "enum": list(LEAVE_TYPES)}},
            "required": ["leave_type"],
            "additionalProperties": False,
        },
    },
}


@cache
def load_employees(path: Path = EMPLOYEES_PATH) -> tuple[Employee, ...]:
    """The synthetic employees, read once per path."""
    records = json.loads(path.read_text("utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError(f"{path} holds no employee records")
    return tuple(records)


def employee_for(
    principal: Principal, settings: Settings, employees: Sequence[Employee]
) -> Employee:
    """The synthetic employee that stands for `principal`.

    In Azure the Entra object id picks a record by a stable hash, so one caller always gets the
    same employee and different callers are spread over the set. Anywhere else there is one
    caller, the demo principal, and it is `DEMO_EMPLOYEE_ID`.
    """
    if settings.env == "azure":
        digest = hashlib.sha256(principal.id.encode("utf-8")).digest()
        return employees[int.from_bytes(digest[:8], "big") % len(employees)]
    for employee in employees:
        if employee.get("id") == settings.demo_employee_id:
            return employee
    raise LookupError("DEMO_EMPLOYEE_ID names no record of the mock HR data")


def get_leave_balance(args: dict[str, Any], context: ToolContext) -> ToolOutput:
    """The caller's balance for one leave type. Only `leave_type` is read from `args`."""
    leave_type = args.get("leave_type")
    if not isinstance(leave_type, str) or leave_type.strip().lower() not in LEAVE_TYPES:
        return ToolOutput(text=f"Error: unknown leave type. Use one of: {', '.join(LEAVE_TYPES)}.")
    leave_type = leave_type.strip().lower()
    try:
        employee = employee_for(context.principal, context.settings, load_employees())
    except (OSError, ValueError, LookupError):
        return ToolOutput(text="Error: leave balances are not available.")
    balance = (employee.get("leave_balances") or {}).get(leave_type)
    if not isinstance(balance, int | float):
        return ToolOutput(text="Error: leave balances are not available.")
    return ToolOutput(
        text=f"Your remaining {leave_type} leave balance is {balance:g} days.", grounds=True
    )

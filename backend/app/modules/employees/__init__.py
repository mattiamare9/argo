"""Anagrafica dipendenti e loro transizioni di stato. Non conosce fonti né identity provider."""

from app.modules.employees.schemas import (
    AppliedChange,
    ChangeKind,
    EmployeeOut,
    EmployeePage,
    EmployeeRecord,
    PlannedChange,
)
from app.modules.employees.service import (
    MAX_PAGE_SIZE,
    AccessRefused,
    apply_changes,
    count_missing,
    find_email_conflicts,
    get,
    grant_access,
    key_of,
    list_employees,
    plan_changes,
    resolve_name_review,
)

__all__ = [
    "MAX_PAGE_SIZE",
    "AccessRefused",
    "AppliedChange",
    "ChangeKind",
    "EmployeeOut",
    "EmployeePage",
    "EmployeeRecord",
    "PlannedChange",
    "apply_changes",
    "count_missing",
    "find_email_conflicts",
    "get",
    "grant_access",
    "key_of",
    "list_employees",
    "plan_changes",
    "resolve_name_review",
]

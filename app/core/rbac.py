"""
Role-Based Access Control: role and permission definitions.
"""
from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    CLINICIAN = "clinician"
    NURSE = "nurse"
    AUDITOR = "auditor"


# Each role maps to the set of actions it is permitted to perform.
# Routes declare which permission they require; the dependency in
# app/api/deps.py checks the caller's role against this map.
ROLE_PERMISSIONS: dict[Role, set[str]] = {
    Role.ADMIN: {
        "patient:create", "patient:read", "patient:update", "patient:delete",
        "report:create", "report:read", "report:delete",
        "recommendation:read", "recommendation:create",
        "user:manage", "audit:read",
    },
    Role.CLINICIAN: {
        "patient:create", "patient:read", "patient:update",
        "report:create", "report:read",
        "recommendation:read", "recommendation:create",
    },
    Role.NURSE: {
        "patient:read", "patient:update",
        "report:read",
        "recommendation:read",
    },
    Role.AUDITOR: {
        "audit:read", "patient:read", "report:read", "recommendation:read",
    },
}


def role_has_permission(role: Role, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())

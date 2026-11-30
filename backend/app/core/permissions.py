"""Roles, permissions and the single role -> permissions map.

Endpoints check permissions, never role names. The role is read from the
database on every request (see app.api.deps.get_current_user) and is never put
into the JWT, so a role change applies to existing sessions immediately.
"""

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    MANAGER = "manager"
    MEMBER = "member"


class Permission(StrEnum):
    # Own account: read/update profile and password, own items.
    PROFILE_MANAGE = "profile:manage"
    ACCOUNT_DELETE_OWN = "account:delete_own"
    ITEMS_MANAGE_OWN = "items:manage_own"
    # Other users.
    USERS_READ = "users:read"
    USERS_WRITE = "users:write"  # create/update/delete, incl. role and is_active
    # Everyone's items.
    ITEMS_MANAGE_ALL = "items:manage_all"
    METRICS_READ = "metrics:read"
    UTILS_TEST_EMAIL = "utils:test_email"


_MEMBER = frozenset(
    {
        Permission.PROFILE_MANAGE,
        Permission.ACCOUNT_DELETE_OWN,
        Permission.ITEMS_MANAGE_OWN,
    }
)
_MANAGER = _MEMBER | {Permission.USERS_READ, Permission.METRICS_READ}
# Admins cannot delete their own account (kept from the superuser rule).
_ADMIN = frozenset(Permission) - {Permission.ACCOUNT_DELETE_OWN}

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.ADMIN: _ADMIN,
    Role.MANAGER: _MANAGER,
    Role.MEMBER: _MEMBER,
}


def permissions_for(role: Role) -> frozenset[Permission]:
    return ROLE_PERMISSIONS[Role(role)]


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in permissions_for(role)

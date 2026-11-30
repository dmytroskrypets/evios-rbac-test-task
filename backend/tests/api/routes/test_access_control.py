"""Security-critical access rules: roles, permissions, sessions, last admin."""

import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session, col, select

from app import crud
from app.api.routes.users import _ensure_not_last_active_admin
from app.core.config import settings
from app.core.permissions import Role
from app.models import User, UserCreate
from tests.utils.item import create_random_item
from tests.utils.user import create_random_user, user_authentication_headers
from tests.utils.utils import random_email, random_lower_string

API = settings.API_V1_STR


def create_user_with_headers(
    client: TestClient, db: Session, role: Role
) -> tuple[User, dict[str, str]]:
    password = random_lower_string()
    user = crud.create_user(
        session=db,
        user_create=UserCreate(email=random_email(), password=password, role=role),
    )
    headers = user_authentication_headers(
        client=client, email=user.email, password=password
    )
    return user, headers


@pytest.fixture(scope="module")
def manager_token_headers(client: TestClient, db: Session) -> dict[str, str]:
    return create_user_with_headers(client, db, Role.MANAGER)[1]


@pytest.fixture
def sole_admin(db: Session) -> User:
    """Make FIRST_SUPERUSER the only active admin (other tests create admins)."""
    others = db.exec(
        select(User).where(
            User.role == Role.ADMIN, col(User.email) != settings.FIRST_SUPERUSER
        )
    ).all()
    for user in others:
        user.role = Role.MEMBER
        db.add(user)
    db.commit()
    admin = crud.get_user_by_email(session=db, email=settings.FIRST_SUPERUSER)
    assert admin and admin.is_active and admin.role == Role.ADMIN
    return admin


# --- member -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/users/"), ("GET", "/metrics/"), ("PATCH", "/users/{other}")],
)
def test_member_forbidden(
    client: TestClient,
    db: Session,
    normal_user_token_headers: dict[str, str],
    method: str,
    path: str,
) -> None:
    other = create_random_user(db)
    r = client.request(
        method,
        f"{API}{path.format(other=other.id)}",
        headers=normal_user_token_headers,
        json={"role": "admin"} if method == "PATCH" else None,
    )
    assert r.status_code == 403
    db.refresh(other)
    assert other.role == Role.MEMBER


def test_member_cannot_probe_user_ids(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    # 403, not 404: a member can't tell whether an id exists.
    r = client.get(f"{API}/users/{uuid.uuid4()}", headers=normal_user_token_headers)
    assert r.status_code == 403


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_member_cannot_touch_others_items(
    client: TestClient,
    db: Session,
    normal_user_token_headers: dict[str, str],
    method: str,
) -> None:
    item = create_random_item(db)
    r = client.request(
        method,
        f"{API}/items/{item.id}",
        headers=normal_user_token_headers,
        json={"title": "hijacked"} if method == "PUT" else None,
    )
    assert r.status_code == 403
    db.refresh(item)
    assert item.title != "hijacked"


# --- role injection -----------------------------------------------------------


def test_signup_cannot_set_role(client: TestClient) -> None:
    r = client.post(
        f"{API}/users/signup",
        json={
            "email": random_email(),
            "password": random_lower_string(),
            "role": "admin",
            "is_active": False,
        },
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member"
    assert r.json()["is_active"] is True


def test_update_me_cannot_set_role(client: TestClient, db: Session) -> None:
    user, headers = create_user_with_headers(client, db, Role.MEMBER)
    r = client.patch(f"{API}/users/me", headers=headers, json={"role": "admin"})
    assert r.status_code == 200
    db.refresh(user)
    assert user.role == Role.MEMBER


def test_private_create_cannot_set_role(client: TestClient) -> None:
    r = client.post(
        f"{API}/private/users/",
        json={
            "email": random_email(),
            "password": random_lower_string(),
            "full_name": "x",
            "role": "admin",
        },
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member"


# --- manager ------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/users/", "/metrics/"])
def test_manager_can_read(
    client: TestClient, manager_token_headers: dict[str, str], path: str
) -> None:
    r = client.get(f"{API}{path}", headers=manager_token_headers)
    assert r.status_code == 200


def test_manager_metrics_shape(
    client: TestClient, manager_token_headers: dict[str, str]
) -> None:
    body = client.get(f"{API}/metrics/", headers=manager_token_headers).json()
    assert set(body["users_by_role"]) == {"admin", "manager", "member"}
    assert sum(body["users_by_role"].values()) == body["total_users"]
    assert body["active_users"] + body["inactive_users"] == body["total_users"]


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "/users/"), ("PATCH", "/users/{other}"), ("DELETE", "/users/{other}")],
)
def test_manager_cannot_write_users(
    client: TestClient,
    db: Session,
    manager_token_headers: dict[str, str],
    method: str,
    path: str,
) -> None:
    other = create_random_user(db)
    body = {
        "POST": {"email": random_email(), "password": random_lower_string()},
        "PATCH": {"role": "admin"},
        "DELETE": None,
    }[method]
    r = client.request(
        method,
        f"{API}{path.format(other=other.id)}",
        headers=manager_token_headers,
        json=body,
    )
    assert r.status_code == 403
    db.refresh(other)
    assert other.role == Role.MEMBER


# --- admin --------------------------------------------------------------------


def test_admin_can_change_role(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    user = create_random_user(db)
    r = client.patch(
        f"{API}/users/{user.id}",
        headers=superuser_token_headers,
        json={"role": "manager"},
    )
    assert r.status_code == 200
    assert r.json()["role"] == "manager"


def test_admin_can_demote_self_when_another_admin_exists(
    client: TestClient, db: Session
) -> None:
    admin, headers = create_user_with_headers(client, db, Role.ADMIN)
    r = client.patch(
        f"{API}/users/{admin.id}", headers=headers, json={"role": "member"}
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member"


@pytest.mark.parametrize("change", [{"role": "manager"}, {"is_active": False}])
def test_last_active_admin_cannot_be_demoted_or_deactivated(
    client: TestClient,
    db: Session,
    superuser_token_headers: dict[str, str],
    sole_admin: User,
    change: dict[str, object],
) -> None:
    r = client.patch(
        f"{API}/users/{sole_admin.id}", headers=superuser_token_headers, json=change
    )
    assert r.status_code == 409
    assert r.json()["detail"] == "Cannot remove the last active admin"
    db.refresh(sole_admin)
    assert sole_admin.role == Role.ADMIN and sole_admin.is_active


def test_last_active_admin_guard_blocks_delete(db: Session, sole_admin: User) -> None:
    # Through the API the caller is itself an active admin, so it can't be the
    # last one; DELETE /users/{id} shares this guard, tested directly.
    try:
        with pytest.raises(HTTPException) as exc:
            _ensure_not_last_active_admin(db, sole_admin)
        assert exc.value.status_code == 409
    finally:
        db.rollback()  # release the FOR UPDATE row locks


# --- existing sessions, auth errors, validation -----------------------------------


def test_demoted_user_old_token_is_forbidden(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    manager, headers = create_user_with_headers(client, db, Role.MANAGER)
    assert client.get(f"{API}/users/", headers=headers).status_code == 200
    r = client.patch(
        f"{API}/users/{manager.id}",
        headers=superuser_token_headers,
        json={"role": "member"},
    )
    assert r.status_code == 200
    assert client.get(f"{API}/users/", headers=headers).status_code == 403


def test_deactivated_user_old_token_is_unauthorized(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    user, headers = create_user_with_headers(client, db, Role.MEMBER)
    assert client.get(f"{API}/users/me", headers=headers).status_code == 200
    r = client.patch(
        f"{API}/users/{user.id}",
        headers=superuser_token_headers,
        json={"is_active": False},
    )
    assert r.status_code == 200
    r = client.get(f"{API}/users/me", headers=headers)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_invalid_token_is_unauthorized(client: TestClient) -> None:
    r = client.get(f"{API}/users/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


def test_explicit_null_role_is_rejected(
    client: TestClient, db: Session, superuser_token_headers: dict[str, str]
) -> None:
    user = create_random_user(db)
    r = client.patch(
        f"{API}/users/{user.id}", headers=superuser_token_headers, json={"role": None}
    )
    assert r.status_code == 422

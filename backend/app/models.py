import uuid
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from pydantic import EmailStr, field_validator
from sqlmodel import Field, Relationship, SQLModel

from app.core.permissions import Permission, Role


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


def _reject_null(value: Any) -> Any:
    """Optional update fields may be omitted, but not sent as null when the
    column is NOT NULL (otherwise the DB raises and the API returns 500)."""
    if value is None:
        raise ValueError("may be omitted, but cannot be null")
    return value


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    role: Role = Role.MEMBER
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    role: Role | None = None
    full_name: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)

    _not_null = field_validator("email", "is_active", "role", "password")(_reject_null)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)

    _not_null = field_validator("email")(_reject_null)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    # Stored as VARCHAR + CHECK (not a native PG enum); see migration 2b7e4c1d9a3f.
    __table_args__ = (
        sa.CheckConstraint(
            "role IN ('admin', 'manager', 'member')", name="ck_user_role"
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    role: Role = Field(
        default=Role.MEMBER,
        sa_column=sa.Column(
            sa.Enum(
                Role,
                native_enum=False,
                create_constraint=False,  # declared explicitly above
                length=20,
                values_callable=lambda e: [m.value for m in e],
                validate_strings=True,
            ),
            nullable=False,
            server_default=Role.MEMBER.value,
        ),
    )
    hashed_password: str
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    items: list[Item] = Relationship(back_populates="owner", cascade_delete=True)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None


# Current user, with the permissions the frontend uses to mirror backend rules
class UserMe(UserPublic):
    permissions: list[Permission]


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


class MetricsPublic(SQLModel):
    total_users: int
    active_users: int
    inactive_users: int
    users_by_role: dict[Role, int]


# Shared properties
class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class ItemCreate(ItemBase):
    pass


# Properties to receive on item update
class ItemUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Database model, database table inferred from class name
class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


# Properties to return via API, id is always required
class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)

"""Check migration 2b7e4c1d9a3f (is_superuser -> role) against a populated DB.

Run from backend/ with the db container up:
    uv run python scripts/check_role_migration.py

Creates a scratch database (app_migration_check) on the configured server,
seeds users at the previous revision, upgrades, verifies, downgrades,
re-upgrades, runs `alembic check`, then drops the scratch database.
The app database is not touched.
"""

# ruff: noqa: T201
import os
import subprocess
import uuid

import sqlalchemy as sa

from app.core.config import settings

SCRATCH_DB = "app_migration_check"

admin_url = str(settings.DATABASE_URL)
admin_engine = sa.create_engine(admin_url, isolation_level="AUTOCOMMIT")
with admin_engine.connect() as c:
    c.execute(sa.text(f"DROP DATABASE IF EXISTS {SCRATCH_DB}"))
    c.execute(sa.text(f"CREATE DATABASE {SCRATCH_DB}"))
url = admin_url.rsplit("/", 1)[0] + f"/{SCRATCH_DB}"
env = {**os.environ, "DATABASE_URL": url}  # alembic subprocesses use the scratch DB
engine = sa.create_engine(url)


def alembic(*args: str) -> None:
    subprocess.run(["alembic", *args], check=True, env=env, capture_output=True)
    print("alembic", *args, "-> ok")


def rows() -> dict[str, dict]:
    with engine.connect() as c:
        res = c.execute(sa.text('SELECT * FROM "user"')).mappings().all()
    return {r["email"]: dict(r) for r in res}


def check(cond: bool, msg: str) -> None:
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


# 1. Old schema with existing data
alembic("upgrade", "fe56fa70289e")
seed = {  # email: (is_superuser, is_active)
    "su-active@x.co": (True, True),
    "su-inactive@x.co": (True, False),
    "user-active@x.co": (False, True),
    "user-inactive@x.co": (False, False),
}
owner_id = uuid.uuid4()
with engine.begin() as c:
    for email, (su, active) in seed.items():
        uid = owner_id if email == "user-active@x.co" else uuid.uuid4()
        c.execute(
            sa.text(
                'INSERT INTO "user" (id, email, is_superuser, is_active, hashed_password, full_name) '
                "VALUES (:id, :e, :su, :a, 'h', 'n')"
            ),
            {"id": uid, "e": email, "su": su, "a": active},
        )
    c.execute(
        sa.text("INSERT INTO item (id, title, owner_id) VALUES (:id, 't', :o)"),
        {"id": uuid.uuid4(), "o": owner_id},
    )
before = rows()

# 2. Upgrade
alembic("upgrade", "head")
after = rows()
check(set(after) == set(before), "no rows lost or added")
for email, (su, active) in seed.items():
    r = after[email]
    expected = "admin" if su else "member"
    check(r["role"] == expected, f"{email}: role {r['role']!r} == {expected!r}")
    check(r["is_active"] == active, f"{email}: is_active unchanged ({active})")
    check("is_superuser" not in r, f"{email}: is_superuser dropped")
check(not any(r["role"] == "manager" for r in after.values()), "nobody became manager")
with engine.connect() as c:
    check(c.execute(sa.text("SELECT count(*) FROM item")).scalar() == 1, "items intact")

with engine.begin() as c:  # server default
    c.execute(
        sa.text(
            "INSERT INTO \"user\" (id, email, is_active, hashed_password) VALUES (:id, 'new@x.co', true, 'h')"
        ),
        {"id": uuid.uuid4()},
    )
check(rows()["new@x.co"]["role"] == "member", "server default is 'member'")
try:  # CHECK constraint
    with engine.begin() as c:
        c.execute(
            sa.text("UPDATE \"user\" SET role = 'owner' WHERE email = 'new@x.co'")
        )
    check(False, "CHECK rejects unknown role")
except sa.exc.IntegrityError:
    check(True, "CHECK rejects unknown role")
try:  # NOT NULL
    with engine.begin() as c:
        c.execute(sa.text("UPDATE \"user\" SET role = NULL WHERE email = 'new@x.co'"))
    check(False, "NOT NULL rejects null role")
except sa.exc.IntegrityError:
    check(True, "NOT NULL rejects null role")

# 3. Downgrade (with a manager present: lossy -> not superuser)
with engine.begin() as c:
    c.execute(sa.text("UPDATE \"user\" SET role = 'manager' WHERE email = 'new@x.co'"))
alembic("downgrade", "fe56fa70289e")
down = rows()
for email, (su, active) in seed.items():
    check(
        down[email]["is_superuser"] == su and down[email]["is_active"] == active,
        f"{email}: downgrade restores is_superuser={su}",
    )
check(down["new@x.co"]["is_superuser"] is False, "manager downgrades to non-superuser")
check("role" not in down["user-active@x.co"], "role dropped on downgrade")

# 4. Re-upgrade and model/DB drift check
alembic("upgrade", "head")
check(rows()["su-active@x.co"]["role"] == "admin", "re-upgrade works")
r = subprocess.run(["alembic", "check"], env=env, capture_output=True, text=True)
print(
    *[
        ln
        for ln in (r.stdout + r.stderr).splitlines()
        if not ln.startswith(("INFO", "WARN"))
    ],
    sep="\n",
)
check(r.returncode == 0, "alembic check: model matches migrated schema")

engine.dispose()
with admin_engine.connect() as c:
    c.execute(sa.text(f"DROP DATABASE {SCRATCH_DB}"))
print("scratch DB dropped")

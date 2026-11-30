"""Replace is_superuser with role

Revision ID: 2b7e4c1d9a3f
Revises: fe56fa70289e
Create Date: 2026-11-30 16:00:00.000000

Existing users keep their privileges: is_superuser = true -> 'admin',
everyone else -> 'member'. Nobody becomes 'manager'; is_active is untouched.
Runs in Alembic's single transaction, so a failure leaves the table as it was.
Self-contained on purpose: no imports from app.models.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2b7e4c1d9a3f'
down_revision = 'fe56fa70289e'
branch_labels = None
depends_on = None

ROLE_CHECK = "role IN ('admin', 'manager', 'member')"


def upgrade():
    # 1. Add nullable so existing rows are valid during the backfill.
    op.add_column('user', sa.Column('role', sa.String(length=20), nullable=True))

    # 2. Backfill from the old flag. IS TRUE: anything not explicitly
    #    true becomes member, never admin.
    op.execute(
        """
        UPDATE "user"
        SET role = CASE WHEN is_superuser IS TRUE THEN 'admin' ELSE 'member' END
        """
    )

    # 3. Tighten: NOT NULL, default for new rows, allowed values.
    op.alter_column('user', 'role', nullable=False, server_default='member')
    op.create_check_constraint('ck_user_role', 'user', ROLE_CHECK)

    # 4. Drop the old flag; role is now the single source of truth.
    op.drop_column('user', 'is_superuser')


def downgrade():
    # Lossy by design: 'manager' has no equivalent and becomes a regular user.
    op.add_column('user', sa.Column('is_superuser', sa.Boolean(), nullable=True))
    op.execute("""UPDATE "user" SET is_superuser = (role = 'admin')""")
    op.alter_column('user', 'is_superuser', nullable=False)

    op.drop_constraint('ck_user_role', 'user', type_='check')
    op.drop_column('user', 'role')

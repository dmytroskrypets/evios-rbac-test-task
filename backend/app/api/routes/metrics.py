from fastapi import APIRouter, Depends
from sqlmodel import col, func, select

from app.api.deps import SessionDep, require_permission
from app.core.permissions import Permission, Role
from app.models import MetricsPublic, User

router = APIRouter(
    prefix="/metrics",
    tags=["metrics"],
    dependencies=[Depends(require_permission(Permission.METRICS_READ))],
)


@router.get("/")
def read_metrics(session: SessionDep) -> MetricsPublic:
    """
    User metrics (stub): counts by role and by active status.
    """
    statement = select(User.role, User.is_active, func.count(col(User.id))).group_by(
        col(User.role), col(User.is_active)
    )
    users_by_role = dict.fromkeys(Role, 0)
    active = inactive = 0
    for role, is_active, count in session.exec(statement).all():
        users_by_role[Role(role)] += count
        if is_active:
            active += count
        else:
            inactive += count
    return MetricsPublic(
        total_users=active + inactive,
        active_users=active,
        inactive_users=inactive,
        users_by_role=users_by_role,
    )

from sqlmodel import Session, create_engine, select

from app import crud
from app.core.config import settings
from app.core.permissions import Role
from app.models import User, UserCreate

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)

DEMO_USERS = [
    ("manager@example.com", Role.MANAGER),
    ("member@example.com", Role.MEMBER),
]


# make sure all SQLModel models are imported (app.models) before initializing DB
# otherwise, SQLModel might fail to initialize relationships properly
# for more details: https://github.com/fastapi/full-stack-fastapi-template/issues/28


def init_db(session: Session) -> None:
    # Tables should be created with Alembic migrations
    # But if you don't want to use migrations, create
    # the tables un-commenting the next lines
    # from sqlmodel import SQLModel

    # This works because the models are already imported and registered from app.models
    # SQLModel.metadata.create_all(engine)

    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            role=Role.ADMIN,
        )
        user = crud.create_user(session=session, user_create=user_in)

    # Local demo accounts for trying the roles; same switch as the private
    # routes, so never in production. Existing accounts are left untouched.
    if settings.FASTAPI_ENV == "development":
        for email, role in DEMO_USERS:
            if not crud.get_user_by_email(session=session, email=email):
                crud.create_user(
                    session=session,
                    user_create=UserCreate(
                        email=email,
                        password=settings.DEMO_USERS_PASSWORD,
                        role=role,
                        full_name=f"Demo {role.value.capitalize()}",
                    ),
                )

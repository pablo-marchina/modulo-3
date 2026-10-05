import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("DASHBOARD_API_KEY", "test-key")
os.environ.setdefault("ENVIRONMENT", "test")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import create_app
from app.models import Period
from app.seed import seed_database


def make_base_real(session):
    """Label the seeded 202507 period as ANS, standing in for the loaded July base.

    The app only fits on non-synthetic development rows of FIT_MONTH; the test fixture's rows play
    the role of the July rows a real deployment loads, so tests must not leave the period synthetic.
    """
    session.execute(update(Period).where(Period.period_code == "202507").values(source="ans"))
    session.commit()


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = factory()
    seed_database(session)
    make_base_real(session)
    session.close()
    return factory


@pytest.fixture()
def client(session_factory):
    app = create_app()

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client

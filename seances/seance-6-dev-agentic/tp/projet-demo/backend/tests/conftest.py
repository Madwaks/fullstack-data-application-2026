# import pytest
# from fastapi.testclient import TestClient

# from app.main import app
# from app.routers import items, reservations

# @pytest.fixture
# def client() -> TestClient:
#     return TestClient(app)

# @pytest.fixture(autouse=True)
# def reset_storage():
#     items.FAKE_DB.clear()
#     reservations.FAKE_DB.clear()
    
# @pytest.fixture
# def item(client: TestClient) -> dict:
#     response = client.post(
#         "/items",
#         json={
#             "titre": "Caméra Sony",
#             "description": "Caméra pour tournage",
#             "tarif_jour": 25.0,
#             "disponible": True,
#         },
#     )

#     assert response.status_code == 201

#     return response.json()
import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://gearshare:gearshare_secret@db:5432/gearshare_test",
)
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-do-not-use-in-prod")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.models.base import Base
import app.models  # noqa: F401
from app.main import app
from app.models.user import User

test_engine = create_engine(settings.test_database_url, future=True)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session() -> Session:
    connection = test_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)

    nested = connection.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(sess, trans):
        nonlocal nested
        if trans.nested and not trans._parent.nested:
            nested = connection.begin_nested()

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(autouse=True)
def override_db_dependency(db_session: Session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def alice(db_session: Session) -> User:
    user = User(
        email="alice@test.fr",
        display_name="Alice",
        password_hash=hash_password("motdepasse-alice"),
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def bob(db_session: Session) -> User:
    user = User(
        email="bob@test.fr",
        display_name="Bob",
        password_hash=hash_password("motdepasse-bob123"),
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def client_alice(alice: User) -> TestClient:
    token, _ = create_access_token(alice.id)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        yield test_client


@pytest.fixture
def client_bob(bob: User) -> TestClient:
    token, _ = create_access_token(bob.id)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        yield test_client


@pytest.fixture
def test_users(alice: User, bob: User) -> dict[str, User]:
    return {"owner": alice, "borrower": bob}


@pytest.fixture
def item(client_alice: TestClient) -> dict:
    response = client_alice.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )
    assert response.status_code == 201
    return response.json()
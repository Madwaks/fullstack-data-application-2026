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

""" import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.db.session import engine
from app.main import app
from app.models.user import User


@pytest.fixture
def db_session() -> Session:
    connection = engine.connect()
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


@pytest.fixture
def client(db_session: Session) -> TestClient:
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def test_users(db_session: Session) -> dict[str, User]:
    owner = User(email="owner@test.fr", display_name="Owner Test", password_hash="x")
    borrower = User(email="borrower@test.fr", display_name="Borrower Test", password_hash="x")
    db_session.add_all([owner, borrower])
    db_session.flush()
    return {"owner": owner, "borrower": borrower}

@pytest.fixture
def item(client: TestClient, test_users: dict[str, User]) -> dict:
    response = client.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
            "owner_id": test_users["owner"].id,
        },
    )
    assert response.status_code == 201
    return response.json() """
    
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token, hash_password
from app.db.session import engine
from app.main import app
from app.models.user import User


@pytest.fixture
def db_session() -> Session:
    connection = engine.connect()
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


@pytest.fixture
def client(db_session: Session) -> TestClient:
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def test_users(db_session: Session) -> dict[str, User]:
    owner = User(
        email="owner@test.fr",
        display_name="Owner Test",
        password_hash=hash_password("motdepasse-owner-123"),
        role="member",
    )
    borrower = User(
        email="borrower@test.fr",
        display_name="Borrower Test",
        password_hash=hash_password("motdepasse-borrower-123"),
        role="member",
    )
    admin = User(
        email="admin@test.fr",
        display_name="Admin Test",
        password_hash=hash_password("motdepasse-admin-123"),
        role="admin",
    )
    db_session.add_all([owner, borrower, admin])
    db_session.flush()
    return {"owner": owner, "borrower": borrower, "admin": admin}


@pytest.fixture
def owner_headers(test_users: dict[str, User]) -> dict[str, str]:
    token, _ = create_access_token(test_users["owner"].id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def borrower_headers(test_users: dict[str, User]) -> dict[str, str]:
    token, _ = create_access_token(test_users["borrower"].id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(test_users: dict[str, User]) -> dict[str, str]:
    token, _ = create_access_token(test_users["admin"].id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def item(client: TestClient, owner_headers: dict[str, str]) -> dict:
    response = client.post(
        "/items",
        headers=owner_headers,
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )
    assert response.status_code == 201
    return response.json()
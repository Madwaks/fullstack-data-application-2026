import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.main import app
from app.models import User

@pytest.fixture(scope='session')
def engine():
    url = os.environ['TEST_DATABASE_URL']
    if not make_url(url).database.endswith('_test'):
        raise RuntimeError('Tests require a separate *_test database')
    engine = create_engine(url)
    yield engine
    engine.dispose()

@pytest.fixture
def db(engine):
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.execute(text('TRUNCATE users RESTART IDENTITY CASCADE'))
        with Session(bind=connection, join_transaction_mode='create_savepoint', expire_on_commit=False) as session:
            session.add(User(id=1, email='test@esiee.fr', display_name='Test', password_hash='x'))
            session.flush()
            yield session
        transaction.rollback()

@pytest.fixture
def client(db):
    def override():
        yield db
    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()

@pytest.fixture
def item_velo(client):
    response = client.post('/items', json={
        'owner_id': 1, 'titre': 'Vélo de ville', 'description': 'Trois vitesses', 'tarif_jour': 8.5,
    })
    assert response.status_code == 201, response.text
    return response.json()

@pytest.fixture
def reservation_active(client, item_velo):
    response = client.post('/reservations', json={
        'borrower_id': 1, 'item_id': item_velo['id'], 'date_debut': '2026-09-01', 'date_fin': '2026-09-05',
    })
    assert response.status_code == 201, response.text
    return response.json()

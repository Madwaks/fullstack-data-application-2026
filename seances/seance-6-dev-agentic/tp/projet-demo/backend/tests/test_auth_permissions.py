import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError
from app.models.user import User
from app.services.item import ItemService
from app.main import app

# 1. Test paramétré sur le login : mauvais mot de passe et email inexistant -> même 401 et même corps
@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("alice@test.fr", "mauvais-mot-de-passe"),
        ("inconnu@test.fr", "motdepasse-alice"),
    ],
)
def test_login_invalid_credentials_same_401(
    client: TestClient, alice: User, email: str, password: str
):
    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert response.json() == {"detail": "Identifiants invalides"}


# 2. GET /auth/me : anonyme (401) vs authentifié (200)
def test_get_me_anonymous_returns_401(client: TestClient):
    res = client.get("/auth/me")
    assert res.status_code == 401
    assert res.headers.get("www-authenticate") == "Bearer"


def test_get_me_authenticated_returns_user(client_alice: TestClient, alice: User):
    res = client_alice.get("/auth/me")
    assert res.status_code == 200
    assert res.json()["email"] == alice.email


# 3. Routes publiques : GET /items et GET /items/{id}
def test_get_items_public_for_all(
    client: TestClient, client_alice: TestClient, client_bob: TestClient, item: dict
):
    for c in (client, client_alice, client_bob):
        assert c.get("/items").status_code == 200
        assert c.get(f"/items/{item['id']}").status_code == 200


# 4. POST /items : anonyme (401), propriétaire (201), autre utilisateur (201 avec son propre owner_id)
def test_create_item_matrix(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    alice: User,
    bob: User,
):
    payload = {"titre": "Perceuse", "tarif_jour": 12.0}

    # Anonyme -> 401
    res_anon = client.post("/items", json=payload)
    assert res_anon.status_code == 401
    assert res_anon.headers.get("www-authenticate") == "Bearer"

    # Alice -> 201, owner_id = alice.id
    res_alice = client_alice.post("/items", json=payload)
    assert res_alice.status_code == 201
    assert res_alice.json()["owner"]["id"] == alice.id

    # Bob -> 201, owner_id = bob.id
    res_bob = client_bob.post("/items", json=payload)
    assert res_bob.status_code == 201
    assert res_bob.json()["owner"]["id"] == bob.id


# 5. Test anti-usurpation : envoyer owner_id de Bob avec le jeton d'Alice -> appartient à Alice
def test_create_item_ignores_spoofed_owner_id(
    client_alice: TestClient, alice: User, bob: User
):
    res = client_alice.post(
        "/items",
        json={
            "titre": "Tentative usurpation",
            "tarif_jour": 15.0,
            "owner_id": bob.id,
        },
    )
    assert res.status_code == 201
    assert res.json()["owner"]["id"] == alice.id


# 6. PATCH /items/{id} : anonyme (401), autre utilisateur Bob (403), propriétaire Alice (200)
def test_update_item_matrix(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
):
    item_id = item["id"]

    # Anonyme -> 401
    assert client.patch(f"/items/{item_id}", json={"tarif_jour": 30.0}).status_code == 401

    # Autre utilisateur (Bob) -> 403
    assert client_bob.patch(f"/items/{item_id}", json={"tarif_jour": 30.0}).status_code == 403

    # Propriétaire (Alice) -> 200
    res_owner = client_alice.patch(f"/items/{item_id}", json={"tarif_jour": 30.0})
    assert res_owner.status_code == 200
    assert res_owner.json()["tarif_jour"] == "30.00"


# 7. DELETE /items/{id} : anonyme (401), autre utilisateur Bob (403), propriétaire Alice (204)
def test_delete_item_matrix(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
):
    item_id = item["id"]

    # Anonyme -> 401
    assert client.delete(f"/items/{item_id}").status_code == 401

    # Autre utilisateur (Bob) -> 403
    assert client_bob.delete(f"/items/{item_id}").status_code == 403

    # Propriétaire (Alice) -> 204
    assert client_alice.delete(f"/items/{item_id}").status_code == 204


# 8. POST /reservations : anonyme (401), propriétaire de l'item (403), emprunteur Bob (201)
def test_create_reservation_matrix(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    bob: User,
    item: dict,
):
    payload = {
        "item_id": item["id"],
        "date_debut": "2026-12-20",
        "date_fin": "2026-12-22",
    }

    # Anonyme -> 401
    assert client.post("/reservations", json=payload).status_code == 401

    # Propriétaire de l'objet (Alice) -> 403 (interdit de réserver son propre objet)
    assert client_alice.post("/reservations", json=payload).status_code == 403

    # Autre utilisateur / emprunteur (Bob) -> 201 avec borrower_id = bob.id
    res_bob = client_bob.post("/reservations", json=payload)
    assert res_bob.status_code == 201
    assert res_bob.json()["borrower_id"] == bob.id


# 9. POST /reservations/{id}/annuler : anonyme (401), tiers non concerné (403), propriétaire & emprunteur (200)
def test_cancel_reservation_matrix(
    db_session: Session,
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
):
    from app.core.security import create_access_token, hash_password

    # Bob réserve l'item d'Alice
    res_create = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-12-24",
            "date_fin": "2026-12-26",
        },
    )
    assert res_create.status_code == 201
    resa_id = res_create.json()["id"]

    # Création d'un 3e utilisateur (Charlie)
    charlie = User(
        email="charlie@test.fr",
        display_name="Charlie",
        password_hash=hash_password("motdepasse-charlie"),
    )
    db_session.add(charlie)
    db_session.flush()
    token_charlie, _ = create_access_token(charlie.id)

    # Anonyme -> 401
    assert client.post(f"/reservations/{resa_id}/annuler").status_code == 401

    # Tiers non concerné (Charlie) -> 403
    with TestClient(app, headers={"Authorization": f"Bearer {token_charlie}"}) as client_charlie:
        assert client_charlie.post(f"/reservations/{resa_id}/annuler").status_code == 403

    # Propriétaire de l'item (Alice) -> 200
    res_cancel = client_alice.post(f"/reservations/{resa_id}/annuler")
    assert res_cancel.status_code == 200
    assert res_cancel.json()["statut"] == "annulee"


def test_cancel_reservation_by_borrower(
    client_bob: TestClient,
    item: dict,
):
    res_create = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-12-27",
            "date_fin": "2026-12-29",
        },
    )
    resa_id = res_create.json()["id"]

    res_cancel = client_bob.post(f"/reservations/{resa_id}/annuler")
    assert res_cancel.status_code == 200
    assert res_cancel.json()["statut"] == "annulee"


# 10. Test unitaire du service (sans HTTP) : suppression de l'item d'un autre -> ForbiddenError
def test_item_service_delete_by_other_user_raises_forbidden(
    db_session: Session, alice: User, bob: User, item: dict
):
    service = ItemService(db_session)
    with pytest.raises(ForbiddenError):
        service.delete_item(item["id"], user_id=bob.id)
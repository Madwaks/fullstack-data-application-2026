""" from app.models.user import User


def register_and_login(client, email: str, password: str, display_name: str) -> str:
    res_reg = client.post(
        "/auth/register",
        json={"email": email, "password": password, "display_name": display_name},
    )
    assert res_reg.status_code == 201

    res_login = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert res_login.status_code == 200
    return res_login.json()["access_token"]


def test_register_and_duplicate_conflict(client):
    payload = {
        "email": "alice_test@esiee.fr",
        "password": "motdepasse-alice-123",
        "display_name": "Alice",
    }
    r1 = client.post("/auth/register", json=payload)
    assert r1.status_code == 201
    data = r1.json()
    assert data["email"] == "alice_test@esiee.fr"
    assert data["role"] == "member"
    assert "password" not in data
    assert "password_hash" not in data

    # Doublon -> 409 Conflict
    r2 = client.post("/auth/register", json=payload)
    assert r2.status_code == 409


def test_login_errors_identical(client):
    client.post(
        "/auth/register",
        json={
            "email": "alice_test@esiee.fr",
            "password": "motdepasse-alice-123",
            "display_name": "Alice",
        },
    )

    bad_pwd = client.post(
        "/auth/login",
        data={"username": "alice_test@esiee.fr", "password": "mauvais-password"},
    )
    unknown_email = client.post(
        "/auth/login",
        data={"username": "inconnu@esiee.fr", "password": "mauvais-password"},
    )

    assert bad_pwd.status_code == 401
    assert unknown_email.status_code == 401
    assert bad_pwd.headers.get("www-authenticate") == "Bearer"
    assert bad_pwd.json() == unknown_email.json()


def test_protected_routes_require_valid_token(client):
    # Sans jeton -> 401
    r_no_token = client.post(
        "/items",
        json={"titre": "Tente", "description": "2 places", "tarif_jour": 10.0},
    )
    assert r_no_token.status_code == 401

    # Jeton invalide -> 401
    r_bad_token = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer faux-jeton-jwt"},
    )
    assert r_bad_token.status_code == 401


def test_ownership_and_admin_override(client, db_session):
    token_alice = register_and_login(
        client, "alice_test@esiee.fr", "motdepasse-alice-123", "Alice"
    )
    token_bob = register_and_login(
        client, "bob_test@esiee.fr", "motdepasse-bob-123", "Bob"
    )

    # Alice crée un item
    res_item = client.post(
        "/items",
        headers={"Authorization": f"Bearer {token_alice}"},
        json={"titre": "Tente 2 places", "description": "Randonnée", "tarif_jour": 15.0},
    )
    assert res_item.status_code == 201
    item_id = res_item.json()["id"]

    # Bob (member) tente de modifier l'item d'Alice -> 403 Forbidden
    res_forbidden = client.patch(
        f"/items/{item_id}",
        headers={"Authorization": f"Bearer {token_bob}"},
        json={"titre": "Tente piratée"},
    )
    assert res_forbidden.status_code == 403

    # Bob réserve l'item d'Alice -> 201 Created
    res_resa = client.post(
        "/reservations",
        headers={"Authorization": f"Bearer {token_bob}"},
        json={"item_id": item_id, "date_debut": "2026-12-20", "date_fin": "2026-12-22"},
    )
    assert res_resa.status_code == 201

    # Passage de Bob en admin directement en base
    bob = db_session.query(User).filter(User.email == "bob_test@esiee.fr").first()
    bob.role = "admin"
    db_session.commit()

    # Bob (admin) modifie maintenant l'item d'Alice -> 200 OK
    res_admin_ok = client.patch(
        f"/items/{item_id}",
        headers={"Authorization": f"Bearer {token_bob}"},
        json={"titre": "Tente modifiée par admin"},
    )
    assert res_admin_ok.status_code == 200
    assert res_admin_ok.json()["titre"] == "Tente modifiée par admin" """
    
from decimal import Decimal

from fastapi.testclient import TestClient


def test_create_item(client: TestClient, owner_headers: dict[str, str]) -> None:
    payload = {
        "titre": "Caméra Sony",
        "description": "Caméra pour tournage",
        "tarif_jour": 25.0,
        "disponible": True,
    }

    response = client.post("/items", headers=owner_headers, json=payload)

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["titre"] == "Caméra Sony"
    assert data["description"] == "Caméra pour tournage"
    assert Decimal(str(data["tarif_jour"])) == Decimal("25.00")
    assert data["disponible"] is True


def test_list_items(client: TestClient, owner_headers: dict[str, str]) -> None:
    client.post(
        "/items",
        headers=owner_headers,
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )

    client.post(
        "/items",
        headers=owner_headers,
        json={
            "titre": "Trépied",
            "description": "Trépied vidéo",
            "tarif_jour": 10.0,
            "disponible": False,
        },
    )

    response = client.get("/items")

    assert response.status_code == 200

    titres = [item["titre"] for item in response.json()]

    assert "Caméra Sony" in titres
    assert "Trépied" in titres


def test_list_items_filters(client: TestClient, owner_headers: dict[str, str]) -> None:
    client.post(
        "/items",
        headers=owner_headers,
        json={
            "titre": "Caméra Sony",
            "description": "Caméra professionnelle",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )

    client.post(
        "/items",
        headers=owner_headers,
        json={
            "titre": "Trépied vidéo",
            "description": "Support pour caméra",
            "tarif_jour": 10.0,
            "disponible": False,
        },
    )

    client.post(
        "/items",
        headers=owner_headers,
        json={
            "titre": "Microphone",
            "description": "Micro professionnel",
            "tarif_jour": 15.0,
            "disponible": True,
        },
    )

    response = client.get("/items?q=caméra")
    assert response.status_code == 200
    titres_q = [i["titre"] for i in response.json()]
    assert "Caméra Sony" in titres_q
    assert "Trépied vidéo" not in titres_q

    response = client.get("/items?disponible=true")
    assert response.status_code == 200
    assert all(i["disponible"] is True for i in response.json())

    response = client.get("/items?disponible=false")
    assert response.status_code == 200
    assert all(i["disponible"] is False for i in response.json())
    assert any(i["titre"] == "Trépied vidéo" for i in response.json())


def test_get_item(client: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == item_id
    assert data["titre"] == "Caméra Sony"
    assert Decimal(str(data["tarif_jour"])) == Decimal("25.00")


def test_get_item_not_found(client: TestClient) -> None:
    response = client.get("/items/999999")

    assert response.status_code == 404


def test_patch_item(
    client: TestClient,
    item: dict,
    owner_headers: dict[str, str],
) -> None:
    item_id = item["id"]

    response = client.patch(
        f"/items/{item_id}",
        headers=owner_headers,
        json={
            "tarif_jour": 30.0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == item_id
    assert data["titre"] == "Caméra Sony"
    assert data["description"] == "Caméra pour tournage"
    assert Decimal(str(data["tarif_jour"])) == Decimal("30.00")
    assert data["disponible"] is True


def test_delete_item(
    client: TestClient,
    item: dict,
    owner_headers: dict[str, str],
) -> None:
    item_id = item["id"]

    response = client.delete(f"/items/{item_id}", headers=owner_headers)

    assert response.status_code == 204

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 404


def test_patch_item_not_found(
    client: TestClient,
    owner_headers: dict[str, str],
) -> None:
    response = client.patch(
        "/items/999999",
        headers=owner_headers,
        json={
            "tarif_jour": 30.0,
        },
    )

    assert response.status_code == 404


def test_delete_item_not_found(
    client: TestClient,
    owner_headers: dict[str, str],
) -> None:
    response = client.delete("/items/999999", headers=owner_headers)

    assert response.status_code == 404
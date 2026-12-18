from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.user import User
from app.repositories.item import ItemRepository
from app.services.item import ItemService


def test_create_item(client_alice: TestClient) -> None:
    payload = {
        "titre": "Caméra Sony",
        "description": "Caméra pour tournage",
        "tarif_jour": 25.0,
        "disponible": True,
    }

    response = client_alice.post("/items", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["titre"] == "Caméra Sony"
    assert data["description"] == "Caméra pour tournage"
    assert Decimal(str(data["tarif_jour"])) == Decimal("25.00")
    assert data["disponible"] is True


def test_list_items(client: TestClient, client_alice: TestClient) -> None:
    client_alice.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )

    client_alice.post(
        "/items",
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


def test_list_items_filters(client: TestClient, client_alice: TestClient) -> None:
    client_alice.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra professionnelle",
            "tarif_jour": 25.0,
            "disponible": True,
        },
    )

    client_alice.post(
        "/items",
        json={
            "titre": "Trépied vidéo",
            "description": "Support pour caméra",
            "tarif_jour": 10.0,
            "disponible": False,
        },
    )

    client_alice.post(
        "/items",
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

    response = client.get("/items?q=caméra")
    assert response.status_code == 200
    titres_q = [i["titre"] for i in response.json()]
    assert "Caméra Sony" in titres_q


def test_list_items_filtre_par_owner_id(
    db_session: Session,
    alice: User,
    bob: User,
) -> None:
    alice_item = Item(
        owner_id=alice.id,
        titre="Objet Alice",
        tarif_jour=Decimal("12.00"),
        disponible=True,
    )
    bob_item = Item(
        owner_id=bob.id,
        titre="Objet Bob",
        tarif_jour=Decimal("15.00"),
        disponible=True,
    )
    db_session.add_all([alice_item, bob_item])
    db_session.flush()

    repository = ItemRepository(db_session)

    assert repository.list(owner_id=alice.id) == [alice_item]
    assert repository.list(owner_id=bob.id) == [bob_item]
    assert repository.list() == [alice_item, bob_item]
    assert ItemService(db_session).list_items(owner_id=alice.id) == [alice_item]


def test_list_items_filtre_par_owner_id_api(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    alice: User,
    bob: User,
) -> None:
    alice_item = client_alice.post(
        "/items",
        json={
            "titre": "Objet Alice API",
            "tarif_jour": 12.0,
            "disponible": True,
        },
    )
    bob_item = client_bob.post(
        "/items",
        json={
            "titre": "Objet Bob API",
            "tarif_jour": 15.0,
            "disponible": True,
        },
    )
    assert alice_item.status_code == 201
    assert bob_item.status_code == 201

    filtered = client.get(f"/items?owner_id={alice.id}")
    assert filtered.status_code == 200
    assert [entry["id"] for entry in filtered.json()] == [alice_item.json()["id"]]

    unfiltered = client.get("/items")
    assert unfiltered.status_code == 200
    listed_ids = {entry["id"] for entry in unfiltered.json()}
    assert alice_item.json()["id"] in listed_ids
    assert bob_item.json()["id"] in listed_ids
    assert client.get("/items?owner_id=0").status_code == 422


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


def test_patch_item(client_alice: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client_alice.patch(
        f"/items/{item_id}",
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


def test_delete_item(client: TestClient, client_alice: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client_alice.delete(f"/items/{item_id}")

    assert response.status_code == 204

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 404


def test_patch_item_not_found(client_alice: TestClient) -> None:
    response = client_alice.patch(
        "/items/999999",
        json={
            "tarif_jour": 30.0,
        },
    )

    assert response.status_code == 404


def test_delete_item_not_found(client_alice: TestClient) -> None:
    response = client_alice.delete("/items/999999")

    assert response.status_code == 404
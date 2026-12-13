""" # from fastapi.testclient import TestClient


# def test_create_item(client: TestClient) -> None:
#     payload = {
#         "titre": "Caméra Sony",
#         "description": "Caméra pour tournage",
#         "tarif_jour": 25.0,
#         "disponible": True,
#     }

#     response = client.post("/items", json=payload)

#     assert response.status_code == 201

#     data = response.json()

#     assert data["id"] == 1
#     assert data["titre"] == "Caméra Sony"
#     assert data["description"] == "Caméra pour tournage"
#     assert data["tarif_jour"] == 25.0
#     assert data["disponible"] is True
    
# def test_list_items(client: TestClient) -> None:
#     client.post(
#         "/items",
#         json={
#             "titre": "Caméra Sony",
#             "description": "Caméra pour tournage",
#             "tarif_jour": 25.0,
#             "disponible": True,
#         },
#     )

#     client.post(
#         "/items",
#         json={
#             "titre": "Trépied",
#             "description": "Trépied vidéo",
#             "tarif_jour": 10.0,
#             "disponible": False,
#         },
#     )

#     response = client.get("/items")

#     assert response.status_code == 200

#     data = response.json()

#     assert len(data) == 2
#     assert data[0]["titre"] == "Caméra Sony"
#     assert data[1]["titre"] == "Trépied"
    
# def test_list_items_filters(client: TestClient) -> None:
#     client.post(
#         "/items",
#         json={
#             "titre": "Caméra Sony",
#             "description": "Caméra professionnelle",
#             "tarif_jour": 25.0,
#             "disponible": True,
#         },
#     )

#     client.post(
#         "/items",
#         json={
#             "titre": "Trépied vidéo",
#             "description": "Support pour caméra",
#             "tarif_jour": 10.0,
#             "disponible": False,
#         },
#     )

#     client.post(
#         "/items",
#         json={
#             "titre": "Microphone",
#             "description": "Micro professionnel",
#             "tarif_jour": 15.0,
#             "disponible": True,
#         },
#     )

#     response = client.get("/items?q=caméra")
#     assert response.status_code == 200
#     assert len(response.json()) == 2

#     response = client.get("/items?disponible=true")
#     assert response.status_code == 200
#     assert len(response.json()) == 2

#     response = client.get("/items?disponible=false")
#     assert response.status_code == 200
#     assert len(response.json()) == 1
#     assert response.json()[0]["titre"] == "Trépied vidéo"

#     response = client.get("/items?skip=1&limit=1")
#     assert response.status_code == 200
#     assert len(response.json()) == 1
#     assert response.json()[0]["titre"] == "Trépied vidéo"
    
# def test_get_item(client: TestClient, item: dict) -> None:
#     item_id = item["id"]

#     response = client.get(f"/items/{item_id}")

#     assert response.status_code == 200

#     data = response.json()

#     assert data["id"] == item_id
#     assert data["titre"] == "Caméra Sony"
#     assert data["tarif_jour"] == 25.0


# def test_get_item_not_found(client: TestClient) -> None:
#     response = client.get("/items/999")

#     assert response.status_code == 404
    
# def test_update_item(client: TestClient, item: dict) -> None:
#     item_id = item["id"]

#     response = client.put(
#         f"/items/{item_id}",
#         json={
#             "titre": "Caméra Canon",
#             "description": "Nouvelle description",
#             "tarif_jour": 30.0,
#             "disponible": False,
#         },
#     )

#     assert response.status_code == 200

#     data = response.json()

#     assert data["id"] == item_id
#     assert data["titre"] == "Caméra Canon"
#     assert data["description"] == "Nouvelle description"
#     assert data["tarif_jour"] == 30.0
#     assert data["disponible"] is False
    
# def test_patch_item(client: TestClient, item: dict) -> None:
#     item_id = item["id"]

#     response = client.patch(
#         f"/items/{item_id}",
#         json={
#             "tarif_jour": 30.0,
#         },
#     )

#     assert response.status_code == 200

#     data = response.json()

#     assert data["id"] == item_id
#     assert data["titre"] == "Caméra Sony"
#     assert data["description"] == "Caméra pour tournage"
#     assert data["tarif_jour"] == 30.0
#     assert data["disponible"] is True
    
# def test_delete_item(client: TestClient, item: dict) -> None:
#     item_id = item["id"]

#     response = client.delete(f"/items/{item_id}")

#     assert response.status_code == 204

#     response = client.get(f"/items/{item_id}")

#     assert response.status_code == 404
    
    
# def test_update_item_not_found(client: TestClient) -> None:
#     response = client.put(
#         "/items/999",
#         json={
#             "titre": "Caméra Canon",
#             "description": "Nouvelle description",
#             "tarif_jour": 30.0,
#             "disponible": False,
#         },
#     )

#     assert response.status_code == 404


# def test_patch_item_not_found(client: TestClient) -> None:
#     response = client.patch(
#         "/items/999",
#         json={
#             "tarif_jour": 30.0,
#         },
#     )

#     assert response.status_code == 404


# def test_delete_item_not_found(client: TestClient) -> None:
#     response = client.delete("/items/999")

#     assert response.status_code == 404

from decimal import Decimal

from fastapi.testclient import TestClient

from app.models.user import User


def test_create_item(client: TestClient, test_users: dict[str, User]) -> None:
    payload = {
        "titre": "Caméra Sony",
        "description": "Caméra pour tournage",
        "tarif_jour": 25.0,
        "disponible": True,
        "owner_id": test_users["owner"].id,
    }

    response = client.post("/items", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["titre"] == "Caméra Sony"
    assert data["description"] == "Caméra pour tournage"
    assert Decimal(str(data["tarif_jour"])) == Decimal("25.00")
    assert data["disponible"] is True


def test_list_items(client: TestClient, test_users: dict[str, User]) -> None:
    owner_id = test_users["owner"].id

    client.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra pour tournage",
            "tarif_jour": 25.0,
            "disponible": True,
            "owner_id": owner_id,
        },
    )

    client.post(
        "/items",
        json={
            "titre": "Trépied",
            "description": "Trépied vidéo",
            "tarif_jour": 10.0,
            "disponible": False,
            "owner_id": owner_id,
        },
    )

    response = client.get("/items")

    assert response.status_code == 200

    titres = [item["titre"] for item in response.json()]

    assert "Caméra Sony" in titres
    assert "Trépied" in titres


def test_list_items_filters(client: TestClient, test_users: dict[str, User]) -> None:
    owner_id = test_users["owner"].id

    client.post(
        "/items",
        json={
            "titre": "Caméra Sony",
            "description": "Caméra professionnelle",
            "tarif_jour": 25.0,
            "disponible": True,
            "owner_id": owner_id,
        },
    )

    client.post(
        "/items",
        json={
            "titre": "Trépied vidéo",
            "description": "Support pour caméra",
            "tarif_jour": 10.0,
            "disponible": False,
            "owner_id": owner_id,
        },
    )

    client.post(
        "/items",
        json={
            "titre": "Microphone",
            "description": "Micro professionnel",
            "tarif_jour": 15.0,
            "disponible": True,
            "owner_id": owner_id,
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

    # response = client.get("/items?skip=0&limit=1")
    # assert response.status_code == 200
    # assert len(response.json()) == 1
    
    response = client.get("/items?q=caméra")
    assert response.status_code == 200
    titres_q = [i["titre"] for i in response.json()]
    assert "Caméra Sony" in titres_q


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


# def test_update_item(client: TestClient, item: dict) -> None:
#     item_id = item["id"]

#     response = client.put(
#         f"/items/{item_id}",
#         json={
#             "titre": "Caméra Canon",
#             "description": "Nouvelle description",
#             "tarif_jour": 30.0,
#             "disponible": False,
#         },
#     )

#     assert response.status_code == 200

#     data = response.json()

#     assert data["id"] == item_id
#     assert data["titre"] == "Caméra Canon"
#     assert data["description"] == "Nouvelle description"
#     assert Decimal(str(data["tarif_jour"])) == Decimal("30.00")
#     assert data["disponible"] is False


def test_patch_item(client: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client.patch(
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


def test_delete_item(client: TestClient, item: dict) -> None:
    item_id = item["id"]

    response = client.delete(f"/items/{item_id}")

    assert response.status_code == 204

    response = client.get(f"/items/{item_id}")

    assert response.status_code == 404


# def test_update_item_not_found(client: TestClient) -> None:
#     response = client.put(
#         "/items/999999",
#         json={
#             "titre": "Caméra Canon",
#             "description": "Nouvelle description",
#             "tarif_jour": 30.0,
#             "disponible": False,
#         },
#     )

#     assert response.status_code == 404


def test_patch_item_not_found(client: TestClient) -> None:
    response = client.patch(
        "/items/999999",
        json={
            "tarif_jour": 30.0,
        },
    )

    assert response.status_code == 404


def test_delete_item_not_found(client: TestClient) -> None:
    response = client.delete("/items/999999")

    assert response.status_code == 404 """
    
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
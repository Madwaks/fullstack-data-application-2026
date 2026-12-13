""" # from fastapi.testclient import TestClient


# def test_create_reservation(client: TestClient, item: dict) -> None:
#     response = client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-10",
#             "date_fin": "2026-10-12",
#         },
#     )

#     assert response.status_code == 201

#     data = response.json()

#     assert data["id"] == 1
#     assert data["item_id"] == item["id"]
#     assert data["date_debut"] == "2026-10-10"
#     assert data["date_fin"] == "2026-10-12"
#     assert data["statut"] == "active"
    
    
# def test_create_reservation_invalid_dates(
#     client: TestClient,
#     item: dict,
# ) -> None:
#     response = client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-12",
#             "date_fin": "2026-10-10",
#         },
#     )

#     assert response.status_code == 422
    
# def test_list_reservations(client: TestClient, item: dict) -> None:
#     client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-10",
#             "date_fin": "2026-10-12",
#         },
#     )

#     client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-15",
#             "date_fin": "2026-10-17",
#         },
#     )

#     response = client.get("/reservations")

#     assert response.status_code == 200

#     data = response.json()

#     assert len(data) == 2
#     assert data[0]["id"] == 1
#     assert data[1]["id"] == 2
#     assert data[0]["statut"] == "active"
#     assert data[1]["statut"] == "active"
    
# def test_list_reservations_by_item(
#     client: TestClient,
#     item: dict,
# ) -> None:
#     response = client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-10",
#             "date_fin": "2026-10-12",
#         },
#     )
#     assert response.status_code == 201

#     response = client.get(
#         f"/reservations?item_id={item['id']}"
#     )

#     assert response.status_code == 200

#     data = response.json()

#     assert len(data) == 1
#     assert data[0]["item_id"] == item["id"]
    
# def test_get_reservation(
#     client: TestClient,
#     item: dict,
# ) -> None:
#     response = client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-10",
#             "date_fin": "2026-10-12",
#         },
#     )

#     assert response.status_code == 201

#     reservation = response.json()

#     reservation_id = reservation["id"]

#     response = client.get(f"/reservations/{reservation_id}")

#     assert response.status_code == 200

#     data = response.json()

#     assert data["id"] == reservation_id
#     assert data["item_id"] == item["id"]
#     assert data["statut"] == "active"


# def test_get_reservation_not_found(client: TestClient) -> None:
#     response = client.get("/reservations/999")

#     assert response.status_code == 404
    
# def test_cancel_reservation(
#     client: TestClient,
#     item: dict,
# ) -> None:
#     response = client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-10",
#             "date_fin": "2026-10-12",
#         },
#     )

#     assert response.status_code == 201

#     reservation_id = response.json()["id"]

#     response = client.post(
#         f"/reservations/{reservation_id}/annuler"
#     )

#     assert response.status_code == 200

#     data = response.json()

#     assert data["id"] == reservation_id
#     assert data["statut"] == "annulee"


# def test_cancel_reservation_twice(
#     client: TestClient,
#     item: dict,
# ) -> None:
#     response = client.post(
#         "/reservations",
#         json={
#             "item_id": item["id"],
#             "date_debut": "2026-10-10",
#             "date_fin": "2026-10-12",
#         },
#     )

#     assert response.status_code == 201

#     reservation_id = response.json()["id"]

#     response = client.post(
#         f"/reservations/{reservation_id}/annuler"
#     )
#     assert response.status_code == 200

#     response = client.post(
#         f"/reservations/{reservation_id}/annuler"
#     )

#     assert response.status_code == 409
    
# def test_cancel_reservation_not_found(client: TestClient) -> None:
#     response = client.post(
#         "/reservations/999/annuler"
#     )

#     assert response.status_code == 404

from fastapi.testclient import TestClient

from app.models.user import User


def test_create_reservation(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    borrower_id = test_users["borrower"].id
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": borrower_id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["item_id"] == item["id"]
    assert data["borrower_id"] == borrower_id
    assert data["date_debut"] == "2026-10-10"
    assert data["date_fin"] == "2026-10-12"
    assert data["statut"] == "active"


def test_create_reservation_invalid_dates(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["borrower"].id,
            "date_debut": "2026-10-12",
            "date_fin": "2026-10-10",
        },
    )

    assert response.status_code == 422


def test_list_reservations(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    borrower_id = test_users["borrower"].id

    r1 = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": borrower_id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": borrower_id,
            "date_debut": "2026-10-15",
            "date_fin": "2026-10-17",
        },
    )
    assert r2.status_code == 201

    response = client.get("/reservations")

    assert response.status_code == 200

    data = [r for r in response.json() if r["item_id"] == item["id"]]

    assert len(data) == 2
    assert data[0]["id"] == r1.json()["id"]
    assert data[1]["id"] == r2.json()["id"]
    assert data[0]["statut"] == "active"
    assert data[1]["statut"] == "active"


def test_list_reservations_by_item(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["borrower"].id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert response.status_code == 201

    response = client.get(f"/reservations?item_id={item['id']}")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["item_id"] == item["id"]


def test_get_reservation(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["borrower"].id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client.get(f"/reservations/{reservation_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == reservation_id
    assert data["item_id"] == item["id"]
    assert data["statut"] == "active"


def test_get_reservation_not_found(client: TestClient) -> None:
    response = client.get("/reservations/999999")

    assert response.status_code == 404


def test_cancel_reservation(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["borrower"].id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client.post(f"/reservations/{reservation_id}/annuler")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == reservation_id
    assert data["statut"] == "annulee"


def test_cancel_reservation_twice(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["borrower"].id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client.post(f"/reservations/{reservation_id}/annuler")
    assert response.status_code == 200

    response = client.post(f"/reservations/{reservation_id}/annuler")

    assert response.status_code == 409


def test_cancel_reservation_not_found(client: TestClient) -> None:
    response = client.post("/reservations/999999/annuler")

    assert response.status_code == 404


def test_create_reservation_self_booking_forbidden(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    response = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["owner"].id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 403


def test_create_reservation_overlap_conflict(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    borrower_id = test_users["borrower"].id

    first = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": borrower_id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-15",
        },
    )
    assert first.status_code == 201

    overlap = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": borrower_id,
            "date_debut": "2026-10-12",
            "date_fin": "2026-10-18",
        },
    )

    assert overlap.status_code == 409
    
    
def test_patch_cancel_reservation(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
) -> None:
    created = client.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "borrower_id": test_users["borrower"].id,
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert created.status_code == 201
    reservation_id = created.json()["id"]

    # 1ère annulation via PATCH -> 200 OK
    resp_ok = client.patch(
        f"/reservations/{reservation_id}",
        json={"statut": "annulee"},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.json()["statut"] == "annulee"

    # 2e annulation via PATCH -> 409 Conflict
    resp_conflict = client.patch(
        f"/reservations/{reservation_id}",
        json={"statut": "annulee"},
    )
    assert resp_conflict.status_code == 409

    # Réservation inexistante -> 404 Not Found
    resp_not_found = client.patch(
        "/reservations/999999",
        json={"statut": "annulee"},
    )
    assert resp_not_found.status_code == 404 """
    
from fastapi.testclient import TestClient

from app.models.user import User


def test_create_reservation(
    client: TestClient,
    item: dict,
    test_users: dict[str, User],
    borrower_headers: dict[str, str],
) -> None:
    borrower_id = test_users["borrower"].id
    response = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert isinstance(data["id"], int)
    assert data["item_id"] == item["id"]
    if "borrower_id" in data:
        assert data["borrower_id"] == borrower_id
    elif "borrower" in data:
        assert data["borrower"]["id"] == borrower_id
    assert data["date_debut"] == "2026-10-10"


def test_create_reservation_invalid_dates(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-12",
            "date_fin": "2026-10-10",
        },
    )

    assert response.status_code == 422


def test_list_reservations(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    r1 = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-15",
            "date_fin": "2026-10-17",
        },
    )
    assert r2.status_code == 201

    response = client.get("/reservations", headers=borrower_headers)

    assert response.status_code == 200

    data = [r for r in response.json() if r["item_id"] == item["id"]]

    assert len(data) == 2
    assert data[0]["id"] == r1.json()["id"]
    assert data[1]["id"] == r2.json()["id"]
    assert data[0]["statut"] == "active"
    assert data[1]["statut"] == "active"


def test_list_reservations_by_item(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert response.status_code == 201

    response = client.get(
        f"/reservations?item_id={item['id']}",
        headers=borrower_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["item_id"] == item["id"]


def test_get_reservation(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client.get(
        f"/reservations/{reservation_id}",
        headers=borrower_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == reservation_id
    assert data["item_id"] == item["id"]
    assert data["statut"] == "active"


def test_get_reservation_not_found(
    client: TestClient,
    borrower_headers: dict[str, str],
) -> None:
    response = client.get("/reservations/999999", headers=borrower_headers)

    assert response.status_code == 404


def test_cancel_reservation(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client.post(
        f"/reservations/{reservation_id}/annuler",
        headers=borrower_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == reservation_id
    assert data["statut"] == "annulee"


def test_cancel_reservation_twice(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 201

    reservation_id = response.json()["id"]

    response = client.post(
        f"/reservations/{reservation_id}/annuler",
        headers=borrower_headers,
    )
    assert response.status_code == 200

    response = client.post(
        f"/reservations/{reservation_id}/annuler",
        headers=borrower_headers,
    )

    assert response.status_code == 409


def test_cancel_reservation_not_found(
    client: TestClient,
    borrower_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations/999999/annuler",
        headers=borrower_headers,
    )

    assert response.status_code == 404


def test_create_reservation_self_booking_forbidden(
    client: TestClient,
    item: dict,
    owner_headers: dict[str, str],
) -> None:
    response = client.post(
        "/reservations",
        headers=owner_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )

    assert response.status_code == 403


def test_create_reservation_overlap_conflict(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    first = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-15",
        },
    )
    assert first.status_code == 201

    overlap = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-12",
            "date_fin": "2026-10-18",
        },
    )

    assert overlap.status_code == 409


def test_patch_cancel_reservation(
    client: TestClient,
    item: dict,
    borrower_headers: dict[str, str],
) -> None:
    created = client.post(
        "/reservations",
        headers=borrower_headers,
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert created.status_code == 201
    reservation_id = created.json()["id"]

    # 1ère annulation via PATCH -> 200 OK
    resp_ok = client.patch(
        f"/reservations/{reservation_id}",
        headers=borrower_headers,
        json={"statut": "annulee"},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.json()["statut"] == "annulee"

    # 2e annulation via PATCH -> 409 Conflict
    resp_conflict = client.patch(
        f"/reservations/{reservation_id}",
        headers=borrower_headers,
        json={"statut": "annulee"},
    )
    assert resp_conflict.status_code == 409

    # Réservation inexistante -> 404 Not Found
    resp_not_found = client.patch(
        "/reservations/999999",
        headers=borrower_headers,
        json={"statut": "annulee"},
    )
    assert resp_not_found.status_code == 404
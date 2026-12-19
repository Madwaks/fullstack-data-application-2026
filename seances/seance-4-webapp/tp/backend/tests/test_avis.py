import pytest
from sqlalchemy import select

from app.models import Avis


@pytest.fixture
def review_path(client_alice, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    assert client_alice.post(f"{path}/complete").status_code == 200
    return f"{path}/avis"


def saved_reviews(db):
    return db.execute(select(Avis.reservation_id, Avis.note, Avis.commentaire)).all()


@pytest.mark.parametrize("payload", [{"note": 1}, {"note": 5, "commentaire": "Very helpful"}])
def test_ac_02_1_create_review_201(client_bob, client_alice, review_path, reservation_active, payload, db):
    assert client_bob.get("/reservations").json()[0]["has_review"] is False
    response = client_bob.post(review_path, json=payload)
    assert response.status_code == 201
    expected = (reservation_active["id"], payload["note"], payload.get("commentaire"))
    assert saved_reviews(db) == [expected]
    assert response.json() == {
        "id": db.scalar(select(Avis.id)), "reservation_id": expected[0],
        "note": expected[1], "commentaire": expected[2],
    }
    for actor in (client_alice, client_bob):
        assert actor.get("/reservations").json() == [
            {**reservation_active, "statut": "terminee", "has_review": True}
        ]


def test_review_flag_is_specific_to_each_loan(client_alice, client_bob, review_path, reservation_active):
    second = client_bob.post("/reservations", json={
        "item_id": reservation_active["item_id"], "date_debut": "2026-10-01", "date_fin": "2026-10-03",
    })
    assert second.status_code == 201
    second_id = second.json()["id"]
    assert client_alice.post(f"/reservations/{second_id}/complete").status_code == 200
    assert client_bob.post(review_path, json={"note": 4}).status_code == 201
    for actor in (client_alice, client_bob):
        loans = actor.get("/reservations").json()
        assert {r["id"]: r["has_review"] for r in loans} == {
            reservation_active["id"]: True, second_id: False,
        }


def test_ac_02_2_anonymous_review_401(client, review_path, db):
    assert client.post(review_path, json={"note": 5}).status_code == 401
    assert saved_reviews(db) == []


def test_ac_02_3_non_borrower_review_403(client_alice, client_charlie, review_path, db):
    for actor in (client_alice, client_charlie):
        assert actor.post(review_path, json={"note": 4}).status_code == 403
    assert saved_reviews(db) == []


def test_ac_02_4_unfinished_review_409(client_bob, reservation_active, db):
    path = f"/reservations/{reservation_active['id']}"
    assert client_bob.post(f"{path}/avis", json={"note": 4}).status_code == 409
    assert client_bob.patch(path, json={"statut": "annulee"}).status_code == 200
    assert client_bob.post(f"{path}/avis", json={"note": 4}).status_code == 409
    assert saved_reviews(db) == []


def test_ac_02_5_duplicate_review_409(client_bob, review_path, reservation_active, db):
    assert client_bob.post(review_path, json={"note": 4, "commentaire": "Great"}).status_code == 201
    response = client_bob.post(review_path, json={"note": 1})
    assert response.status_code == 409
    assert response.json()["detail"] == "You have already reviewed this loan."
    assert saved_reviews(db) == [(reservation_active["id"], 4, "Great")]


@pytest.mark.parametrize("note", [0, 6, 3.5, 4.0, True, False, "4", None])
def test_ac_02_6_invalid_rating_422(client_bob, review_path, note, db):
    response = client_bob.post(review_path, json={"note": note})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "note"
    assert saved_reviews(db) == []


@pytest.mark.parametrize("payload", [{}, {"note": 4, "borrower_id": 2}, {"note": 3, "commentaire": 55}])
def test_review_payload_validation(client_bob, review_path, payload, db):
    assert client_bob.post(review_path, json=payload).status_code == 422
    assert saved_reviews(db) == []


def test_invalid_comment_rejected_before_insert(client_bob, review_path, db):
    response = client_bob.post(review_path, json={"note": 4, "commentaire": "a\x00b"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "commentaire"]
    assert saved_reviews(db) == []
    assert client_bob.post(review_path, json={"note": 4, "commentaire": "Très bien\n谢谢"}).status_code == 201


def test_ac_02_7_missing_reservation_404(client_bob, db):
    assert client_bob.post("/reservations/999/avis", json={"note": 5}).status_code == 404
    assert saved_reviews(db) == []


def test_ac_02_8_review_is_immutable(client_bob, review_path, reservation_active, db):
    assert client_bob.post(review_path, json={"note": 5, "commentaire": "Great"}).status_code == 201
    for method in ("PATCH", "PUT", "DELETE"):
        response = client_bob.request(method, review_path, json={"note": 1, "commentaire": "Changed"})
        assert response.status_code == 405
    assert saved_reviews(db) == [(reservation_active["id"], 5, "Great")]

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Avis, Reservation


@pytest.mark.parametrize("note", [1, 5])
def test_rating_boundaries_and_optional_comment(db, reservation_active, note):
    review = Avis(reservation_id=reservation_active["id"], note=note)
    db.add(review)
    db.flush()
    db.refresh(review)
    assert (review.note, review.commentaire) == (note, None)


@pytest.mark.parametrize(("case", "constraint"), [
    ("duplicate", "uq_avis_reservation"),
    ("missing", "fk_avis_reservation"),
    ("low", "ck_avis_note"),
    ("high", "ck_avis_note"),
])
def test_database_rejects_invalid_reviews(db, reservation_active, case, constraint):
    reservation_id = reservation_active["id"]
    if case == "duplicate":
        db.add(Avis(reservation_id=reservation_id, note=5))
        db.flush()
    if case == "missing":
        reservation_id += 1
    note = {"low": 0, "high": 6}.get(case, 4)
    with pytest.raises(IntegrityError) as error, db.begin_nested():
        db.add(Avis(reservation_id=reservation_id, note=note))
        db.flush()
    assert error.value.orig.diag.constraint_name == constraint


def test_deleting_reservation_removes_review(db, reservation_active):
    review = Avis(reservation_id=reservation_active["id"], note=4)
    db.add(review)
    db.flush()
    review_id = review.id
    db.delete(db.get(Reservation, reservation_active["id"]))
    db.flush()
    db.expunge_all()
    assert db.get(Avis, review_id) is None

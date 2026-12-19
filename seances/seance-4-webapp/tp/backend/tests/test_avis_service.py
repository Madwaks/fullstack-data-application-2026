from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, Forbidden, NotFound
from app.models import Avis, Item, Reservation, User
from app.services.avis import AvisService


def test_service_checks_loan_and_borrower(db, reservation_active, alice, bob, charlie):
    service = AvisService(db)
    reservation_id = reservation_active["id"]
    with pytest.raises(NotFound):
        service.create(reservation_id + 1, current_user_id=bob.id, note=5)
    for status in ("active", "annulee"):
        db.get(Reservation, reservation_id).statut = status
        with pytest.raises(Conflict):
            service.create(reservation_id, current_user_id=bob.id, note=5)
    db.get(Reservation, reservation_id).statut = "terminee"
    for actor in (alice, charlie):
        with pytest.raises(Forbidden):
            service.create(reservation_id, current_user_id=actor.id, note=5)
    assert db.scalar(select(Avis)) is None


def test_duplicate_preserves_original_review(db, reservation_active, bob):
    reservation_id = reservation_active["id"]
    db.get(Reservation, reservation_id).statut = "terminee"
    service = AvisService(db)
    first = service.create(reservation_id, current_user_id=bob.id, note=4, commentaire="Great")
    with pytest.raises(Conflict, match="already reviewed"):
        service.create(reservation_id, current_user_id=bob.id, note=1)
    db.refresh(first)
    assert (first.note, first.commentaire) == (4, "Great")


def test_concurrent_reviews_commit_once(engine):
    # 两个连接必须能看到同一条已提交的预约，不能使用默认的回滚事务。
    with Session(engine) as setup, setup.begin():
        lender, borrower = [
            User(email=f"{uuid4()}@example.org", display_name=role, password_hash="x")
            for role in ("Lender", "Borrower")
        ]
        item = Item(owner=lender, titre="Camera", tarif_jour=10)
        loan = Reservation(item=item, borrower=borrower, statut="terminee",
                           date_debut=date(2026, 5, 1), date_fin=date(2026, 5, 2))
        setup.add(loan)
        setup.flush()
        loan_id, borrower_id, lender_id = loan.id, borrower.id, lender.id

    start = Barrier(2, timeout=10)

    def submit(note):
        try:
            with Session(engine) as session, session.begin():
                session.connection()
                start.wait()
                AvisService(session).create(loan_id, current_user_id=borrower_id, note=note)
                return note
        except Conflict:
            return None

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, [4, 5]))
        assert results.count(None) == 1
        with Session(engine) as db:
            notes = db.scalars(select(Avis.note).where(Avis.reservation_id == loan_id)).all()
            assert notes == [note for note in results if note is not None]
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(Reservation).where(Reservation.id == loan_id))
            db.execute(delete(User).where(User.id.in_([lender_id, borrower_id])))

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.prolongation_pret import ProlongationPret
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.item import ItemRepository
from app.repositories.prolongation_pret import ProlongationPretRepository


def _create_reservation(db: Session) -> Reservation:
    owner = User(
        email="owner-prolongation@test.fr",
        display_name="Owner",
        password_hash="hash",
    )
    borrower = User(
        email="borrower-prolongation@test.fr",
        display_name="Borrower",
        password_hash="hash",
    )
    db.add_all([owner, borrower])
    db.flush()

    item = Item(
        owner_id=owner.id,
        titre="Objet de test",
        tarif_jour=10,
    )
    db.add(item)
    db.flush()

    reservation = Reservation(
        item_id=item.id,
        borrower_id=borrower.id,
        date_debut=date(2026, 12, 1),
        date_fin=date(2026, 12, 5),
        statut="active",
    )
    db.add(reservation)
    db.flush()
    return reservation


def test_prolongation_model_check_dates_et_motif(db_session: Session) -> None:
    reservation = _create_reservation(db_session)
    invalid_values = (
        {
            "ancienne_date_fin": date(2026, 12, 5),
            "nouvelle_date_fin": date(2026, 12, 5),
            "motif": "Dates égales",
        },
        {
            "ancienne_date_fin": date(2026, 12, 5),
            "nouvelle_date_fin": date(2026, 12, 6),
            "motif": "   ",
        },
    )

    for values in invalid_values:
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.add(
                    ProlongationPret(
                        reservation_id=reservation.id,
                        **values,
                    )
                )
                db_session.flush()


def test_prolongation_index_unique_partiel_en_attente(
    db_session: Session,
) -> None:
    reservation = _create_reservation(db_session)
    repository = ProlongationPretRepository(db_session)
    first = repository.add(
        reservation_id=reservation.id,
        ancienne_date_fin=reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 6),
        motif="Demande initiale",
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            repository.add(
                reservation_id=reservation.id,
                ancienne_date_fin=reservation.date_fin,
                nouvelle_date_fin=date(2026, 12, 7),
                motif="Demande concurrente",
            )

    first.statut = "refusee"
    db_session.flush()
    subsequent = repository.add(
        reservation_id=reservation.id,
        ancienne_date_fin=reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 7),
        motif="Nouvelle demande après refus",
    )

    assert subsequent.statut == "en_attente"


def test_prolongation_repository_liste_par_date_creation_croissante(
    db_session: Session,
) -> None:
    reservation = _create_reservation(db_session)
    repository = ProlongationPretRepository(db_session)
    earlier = repository.add(
        reservation_id=reservation.id,
        ancienne_date_fin=reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 6),
        motif="Première demande",
    )
    earlier.statut = "refusee"
    db_session.flush()
    later = repository.add(
        reservation_id=reservation.id,
        ancienne_date_fin=reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 7),
        motif="Deuxième demande",
    )
    earlier.created_at = datetime(2026, 12, 10, tzinfo=timezone.utc)
    later.created_at = datetime(2026, 12, 11, tzinfo=timezone.utc)
    db_session.flush()

    listed = repository.list_for_reservation(reservation.id)

    assert [entry.id for entry in listed] == [earlier.id, later.id]
    assert repository.get(earlier.id) is earlier
    assert repository.get_for_update(later.id) is later


def test_repository_item_for_update_verrouille_la_ligne(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    statements = []

    def capture_statement(statement):
        statements.append(statement)
        return None

    monkeypatch.setattr(db_session, "scalar", capture_statement)

    assert ItemRepository(db_session).get_for_update(1) is None
    assert len(statements) == 1
    compiled = statements[0].compile(dialect=postgresql.dialect())
    assert "FOR UPDATE" in str(compiled).upper()

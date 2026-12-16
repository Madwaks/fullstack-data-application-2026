from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.models.item import Item
from app.models.prolongation_pret import ProlongationPret
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.item import ItemRepository
from app.repositories.prolongation_pret import ProlongationPretRepository
from app.schemas.prolongation_pret import ProlongationCreate, ProlongationRead
from app.services.prolongation_pret import ProlongationService


def _create_reservation(db: Session, suffix: str = "") -> Reservation:
    owner = User(
        email=f"owner{suffix}-prolongation@test.fr",
        display_name="Owner",
        password_hash="hash",
    )
    borrower = User(
        email=f"borrower{suffix}-prolongation@test.fr",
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


def test_service_prolongation_verrouille_objet_et_revalide_apres_verrou(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request_reservation = _create_reservation(db_session, "request")
    accept_reservation = _create_reservation(db_session, "accept")
    repository = ProlongationPretRepository(db_session)
    pending = repository.add(
        reservation_id=accept_reservation.id,
        ancienne_date_fin=accept_reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 7),
        motif="Demande à arbitrer",
    )
    service = ProlongationService(db_session)
    original_lock = service.item_repo.get_for_update

    def lock_and_complete_reservation(item_id: int) -> Item | None:
        item = original_lock(item_id)
        reservation = (
            request_reservation
            if item_id == request_reservation.item_id
            else accept_reservation
        )
        reservation.statut = "terminee"
        db_session.flush()
        return item

    monkeypatch.setattr(
        service.item_repo,
        "get_for_update",
        lock_and_complete_reservation,
    )

    with pytest.raises(ConflictError):
        service.request_extension(
            request_reservation.id,
            ProlongationCreate(
                nouvelle_date_fin=date(2026, 12, 7),
                motif="Demande après le verrou",
            ),
            user_id=request_reservation.borrower_id,
        )

    accept_item = db_session.get(Item, accept_reservation.item_id)
    assert accept_item is not None
    with pytest.raises(ConflictError):
        service.accept(pending.id, user_id=accept_item.owner_id)

    assert pending.statut == "en_attente"
    assert accept_reservation.date_fin == date(2026, 12, 5)


def test_service_prolongation_conflit_sur_chevauchement_actif(
    db_session: Session,
) -> None:
    reservation = _create_reservation(db_session)
    overlapping_reservation = Reservation(
        item_id=reservation.item_id,
        borrower_id=reservation.borrower_id,
        date_debut=date(2026, 12, 6),
        date_fin=date(2026, 12, 9),
        statut="active",
    )
    db_session.add(overlapping_reservation)
    db_session.flush()

    service = ProlongationService(db_session)

    with pytest.raises(ConflictError):
        service.request_extension(
            reservation.id,
            ProlongationCreate(
                nouvelle_date_fin=date(2026, 12, 8),
                motif="Prolongation en conflit",
            ),
            user_id=reservation.borrower_id,
        )

    assert ProlongationPretRepository(db_session).list_for_reservation(
        reservation.id
    ) == []


def test_service_prolongation_acceptation_reverifie_chevauchement_sans_modifier_etat(
    db_session: Session,
) -> None:
    reservation = _create_reservation(db_session)
    extension = ProlongationPretRepository(db_session).add(
        reservation_id=reservation.id,
        ancienne_date_fin=reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 8),
        motif="Demande initialement disponible",
    )
    overlapping_reservation = Reservation(
        item_id=reservation.item_id,
        borrower_id=reservation.borrower_id,
        date_debut=date(2026, 12, 6),
        date_fin=date(2026, 12, 9),
        statut="active",
    )
    db_session.add(overlapping_reservation)
    db_session.flush()
    item = db_session.get(Item, reservation.item_id)
    assert item is not None

    with pytest.raises(ConflictError):
        ProlongationService(db_session).accept(
            extension.id,
            user_id=item.owner_id,
        )

    assert extension.statut == "en_attente"
    assert extension.traitee_at is None
    assert reservation.date_fin == date(2026, 12, 5)


def test_service_prolongation_totaux_tarifaires_utilisent_duree_en_jours(
    db_session: Session,
) -> None:
    reservation = _create_reservation(db_session)
    extension = ProlongationPretRepository(db_session).add(
        reservation_id=reservation.id,
        ancienne_date_fin=reservation.date_fin,
        nouvelle_date_fin=date(2026, 12, 8),
        motif="  Motif conservé sans espaces  ",
    )

    payload = ProlongationCreate(
        nouvelle_date_fin=date(2026, 12, 8),
        motif="  Motif nettoyé  ",
    )
    response = ProlongationRead.model_validate(extension)

    assert payload.motif == "Motif nettoyé"
    assert response.total_avant == 40
    assert response.total_propose == 70
    assert "tarif_jour" not in response.model_dump()

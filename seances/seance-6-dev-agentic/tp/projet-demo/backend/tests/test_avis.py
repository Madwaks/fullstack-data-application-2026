from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.item import Item
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.avis import AvisRepository
from app.repositories.passation import PassationRepository
from app.schemas.avis import AvisCreate
from app.services.avis import AvisService
from app.services.passation import PassationService

MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "b54fd39e12ab_create_avis.py"
)


def test_avis_migration_cree_table_et_contraintes(db_session: Session) -> None:
    spec = spec_from_file_location("avis_migration", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    connection = db_session.connection()
    assert migration.down_revision == "a7ac1defe9b2"
    connection.exec_driver_sql("DROP TABLE avis")

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    inspector = inspect(connection)
    assert "avis" in inspector.get_table_names()

    unique_constraints = inspector.get_unique_constraints("avis")
    assert any(
        constraint["name"] == "uq_avis_reservation_id"
        and constraint["column_names"] == ["reservation_id"]
        for constraint in unique_constraints
    )

    check_constraints = inspector.get_check_constraints("avis")
    assert any(
        constraint["name"] == "ck_avis_note_range"
        and "note >= 1 AND note <= 5" in constraint["sqltext"]
        for constraint in check_constraints
    )

    foreign_keys = inspector.get_foreign_keys("avis")
    assert any(
        constraint["name"] == "fk_avis_reservation_id_reservations"
        and constraint["constrained_columns"] == ["reservation_id"]
        and constraint["referred_table"] == "reservations"
        and constraint["referred_columns"] == ["id"]
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in foreign_keys
    )

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()

    assert "avis" not in inspect(connection).get_table_names()

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    assert "avis" in inspect(connection).get_table_names()


def test_avis_repository_une_seule_ligne_par_reservation(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
        statut="terminee",
    )
    db_session.add(reservation)
    db_session.flush()

    repository = AvisRepository(db_session)
    first = repository.add(
        reservation_id=reservation.id,
        note=5,
        commentaire="Excellent",
    )

    assert repository.get_by_reservation(reservation.id) == first
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            repository.add(reservation_id=reservation.id, note=1)

    assert repository.get_by_reservation(reservation.id) == first


def test_avis_repository_liste_et_agrege_les_avis_par_annonce(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    other_item = Item(
        owner_id=alice.id,
        titre="Autre objet",
        description=None,
        tarif_jour=10,
        disponible=True,
    )
    item_without_reviews = Item(
        owner_id=alice.id,
        titre="Objet sans avis",
        description=None,
        tarif_jour=10,
        disponible=True,
    )
    db_session.add_all([other_item, item_without_reviews])
    db_session.flush()

    reservations = [
        Reservation(
            item_id=item["id"],
            borrower_id=bob.id,
            date_debut=date(2026, 10, day),
            date_fin=date(2026, 10, day + 1),
            statut="terminee",
        )
        for day in (10, 12)
    ]
    other_reservation = Reservation(
        item_id=other_item.id,
        borrower_id=bob.id,
        date_debut=date(2026, 10, 14),
        date_fin=date(2026, 10, 16),
        statut="terminee",
    )
    db_session.add_all([*reservations, other_reservation])
    db_session.flush()

    repository = AvisRepository(db_session)
    repository.add(reservation_id=reservations[0].id, note=3)
    repository.add(reservation_id=reservations[1].id, note=5, commentaire="Tres bien")
    repository.add(reservation_id=other_reservation.id, note=1)

    avis = repository.list_by_item(item["id"])
    count, average = repository.aggregate_by_item(item["id"])

    assert len(avis) == 2
    assert {entry.note for entry in avis} == {3, 5}
    assert {entry.reservation.borrower.display_name for entry in avis} == {"Bob"}
    assert count == 2
    assert average == 4.0
    assert repository.list_by_item(other_item.id)[0].note == 1
    assert repository.aggregate_by_item(other_item.id) == (1, 1.0)
    assert repository.list_by_item(item_without_reviews.id) == []
    assert repository.aggregate_by_item(item_without_reviews.id) == (0, None)


def test_avis_repository_suppression_cascade_avec_reservation(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
        statut="terminee",
    )
    db_session.add(reservation)
    db_session.flush()

    repository = AvisRepository(db_session)
    repository.add(reservation_id=reservation.id, note=4)

    db_session.delete(reservation)
    db_session.flush()

    assert repository.get_by_reservation(reservation.id) is None


def _create_avis_test_reservation(
    db_session: Session,
    *,
    item_id: int,
    borrower_id: int,
    day: int,
    statut: str,
) -> Reservation:
    reservation = Reservation(
        item_id=item_id,
        borrower_id=borrower_id,
        date_debut=date(2026, 10, day),
        date_fin=date(2026, 10, day + 1),
        statut=statut,
    )
    db_session.add(reservation)
    db_session.flush()
    return reservation


def test_ac_02_1_deposer_avis_valide_avec_ou_sans_commentaire(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    with_comment = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    without_comment = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=12,
        statut="terminee",
    )
    service = AvisService(db_session)

    first = service.create_avis(
        with_comment.id,
        AvisCreate(note=1, commentaire="Matériel conforme"),
        bob.id,
    )
    second = service.create_avis(
        without_comment.id,
        AvisCreate(note=5),
        bob.id,
    )

    assert first.reservation_id == with_comment.id
    assert first.note == 1
    assert first.commentaire == "Matériel conforme"
    assert first.auteur == "Bob"
    assert second.reservation_id == without_comment.id
    assert second.note == 5
    assert second.commentaire is None
    assert AvisRepository(db_session).get_by_reservation(with_comment.id) is not None
    assert AvisRepository(db_session).get_by_reservation(without_comment.id) is not None


def test_ac_02_2_deposer_avis_reservation_inexistante(
    db_session: Session,
    bob: User,
) -> None:
    service = AvisService(db_session)

    with pytest.raises(NotFoundError):
        service.create_avis(999999, AvisCreate(note=4), bob.id)


def test_ac_02_3_deposer_avis_refuse_non_emprunteur_y_compris_proprietaire(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    service = AvisService(db_session)

    with pytest.raises(ForbiddenError):
        service.create_avis(reservation.id, AvisCreate(note=4), alice.id)

    assert AvisRepository(db_session).get_by_reservation(reservation.id) is None


def test_ac_02_4_deposer_avis_reservation_non_terminee(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="active",
    )

    with pytest.raises(ConflictError):
        AvisService(db_session).create_avis(
            reservation.id,
            AvisCreate(note=4),
            bob.id,
        )

    assert AvisRepository(db_session).get_by_reservation(reservation.id) is None


def test_ac_03_1_aucun_avis_tant_que_litige_ouvert(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="litige",
    )

    with pytest.raises(ConflictError):
        AvisService(db_session).create_avis(
            reservation.id,
            AvisCreate(note=5, commentaire="Avis pendant le litige"),
            bob.id,
        )

    assert AvisRepository(db_session).get_by_reservation(reservation.id) is None


def test_ac_02_5_refuser_second_avis_sans_modifier_le_premier(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    service = AvisService(db_session)
    first = service.create_avis(
        reservation.id,
        AvisCreate(note=5, commentaire="Premier avis"),
        bob.id,
    )

    with pytest.raises(ConflictError):
        service.create_avis(
            reservation.id,
            AvisCreate(note=1, commentaire="Avis de remplacement"),
            bob.id,
        )

    stored = AvisRepository(db_session).get_by_reservation(reservation.id)
    assert stored is not None
    assert stored.id == first.id
    assert stored.note == 5
    assert stored.commentaire == "Premier avis"


def test_avis_service_convertit_integrity_error_en_conflit(
    db_session: Session,
    bob: User,
    item: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    repository = AvisRepository(db_session)
    first = repository.add(reservation_id=reservation.id, note=5)
    service = AvisService(db_session)

    with monkeypatch.context() as patch:
        patch.setattr(service.repo, "get_by_reservation", lambda _: None)
        with pytest.raises(ConflictError):
            service.create_avis(
                reservation.id,
                AvisCreate(note=1),
                bob.id,
            )

    stored = repository.get_by_reservation(reservation.id)
    assert stored is not None
    assert stored.id == first.id
    assert stored.note == 5


def test_ac_02_6_refuser_utilisateur_non_authentifie_ou_note_invalide() -> None:
    for note in (True, 0, 6, 3.0, "3"):
        with pytest.raises(ValidationError):
            AvisCreate(note=note)

    with pytest.raises(ValidationError):
        AvisCreate(note=3, commentaire="x" * 501)

    assert AvisCreate(note=3, commentaire=None).commentaire is None


def test_avis_service_consulte_et_agrege_les_avis_par_annonce(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservations = [
        _create_avis_test_reservation(
            db_session,
            item_id=item["id"],
            borrower_id=bob.id,
            day=day,
            statut="terminee",
        )
        for day in (10, 12)
    ]
    repository = AvisRepository(db_session)
    repository.add(reservation_id=reservations[0].id, note=4)
    repository.add(reservation_id=reservations[1].id, note=5, commentaire="Tres bien")

    result = AvisService(db_session).get_avis_by_item(item["id"])

    assert result.moyenne == 4.5
    assert result.nombre_avis == 2
    assert [entry.auteur for entry in result.avis] == ["Bob", "Bob"]
    assert {entry.note for entry in result.avis} == {4, 5}


def test_ac_01_1_cloture_permet_deposer_avis(
    client_alice: TestClient,
    client_bob: TestClient,
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="active",
    )

    passation = PassationRepository(db_session).get_or_create_for_reservation(
        reservation.id
    )
    assert passation is not None
    passation_service = PassationService(db_session)
    passation_service.validate_retrait(
        reservation.id,
        alice.id,
        passation.code_retrait,
    )
    passation_service.validate_restitution(
        reservation.id,
        bob.id,
        passation.code_restitution,
    )

    response = client_bob.post(
        f"/reservations/{reservation.id}/avis",
        json={"note": 5},
    )

    assert response.status_code == 201
    assert response.json()["reservation_id"] == reservation.id
    assert response.json()["note"] == 5


def test_ac_02_1_deposer_avis_valide_avec_ou_sans_commentaire_api(
    client_bob: TestClient,
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    with_comment = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    without_comment = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=12,
        statut="terminee",
    )

    first = client_bob.post(
        f"/reservations/{with_comment.id}/avis",
        json={"note": 1, "commentaire": "Matériel conforme"},
    )
    second = client_bob.post(
        f"/reservations/{without_comment.id}/avis",
        json={"note": 5},
    )

    assert first.status_code == 201
    assert first.json()["note"] == 1
    assert first.json()["commentaire"] == "Matériel conforme"
    assert first.json()["auteur"] == "Bob"
    assert second.status_code == 201
    assert second.json()["note"] == 5
    assert second.json()["commentaire"] is None


def test_ac_02_2_deposer_avis_reservation_inexistante_api(
    client_bob: TestClient,
) -> None:
    response = client_bob.post(
        "/reservations/999999/avis",
        json={"note": 4},
    )

    assert response.status_code == 404


def test_ac_02_3_deposer_avis_refuse_non_emprunteur_api(
    client_alice: TestClient,
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )

    response = client_alice.post(
        f"/reservations/{reservation.id}/avis",
        json={"note": 4},
    )

    assert response.status_code == 403
    assert AvisRepository(db_session).get_by_reservation(reservation.id) is None


def test_ac_02_4_deposer_avis_reservation_non_terminee_api(
    client_bob: TestClient,
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="active",
    )

    response = client_bob.post(
        f"/reservations/{reservation.id}/avis",
        json={"note": 4},
    )

    assert response.status_code == 409
    assert AvisRepository(db_session).get_by_reservation(reservation.id) is None
    assert reservation.statut == "active"


def test_ac_02_5_refuser_second_avis_sans_modifier_le_premier_api(
    client_bob: TestClient,
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    first = client_bob.post(
        f"/reservations/{reservation.id}/avis",
        json={"note": 5, "commentaire": "Premier avis"},
    )
    assert first.status_code == 201

    second = client_bob.post(
        f"/reservations/{reservation.id}/avis",
        json={"note": 1, "commentaire": "Avis de remplacement"},
    )

    assert second.status_code == 409
    stored = AvisRepository(db_session).get_by_reservation(reservation.id)
    assert stored is not None
    assert stored.id == first.json()["id"]
    assert stored.note == 5
    assert stored.commentaire == "Premier avis"


def test_ac_02_6_refuser_utilisateur_non_authentifie_ou_note_invalide_api(
    client: TestClient,
    client_bob: TestClient,
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_avis_test_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        day=10,
        statut="terminee",
    )
    url = f"/reservations/{reservation.id}/avis"

    assert client.post(url, json={"note": 3}).status_code == 401

    for note in (True, 0, 6, 3.0, "3"):
        response = client_bob.post(url, json={"note": note})
        assert response.status_code == 422

    response = client_bob.post(
        url,
        json={"note": 3, "commentaire": "x" * 501},
    )

    assert response.status_code == 422
    assert AvisRepository(db_session).get_by_reservation(reservation.id) is None


def test_ac_03_1_consulter_avis_avec_agregat_et_auteur(
    client: TestClient,
    client_bob: TestClient,
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservations = [
        _create_avis_test_reservation(
            db_session,
            item_id=item["id"],
            borrower_id=bob.id,
            day=day,
            statut="terminee",
        )
        for day in (10, 12)
    ]
    first = client_bob.post(
        f"/reservations/{reservations[0].id}/avis",
        json={"note": 4, "commentaire": "Conforme"},
    )
    second = client_bob.post(
        f"/reservations/{reservations[1].id}/avis",
        json={"note": 5},
    )
    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(f"/items/{item['id']}/avis")

    assert response.status_code == 200
    data = response.json()
    assert data["moyenne"] == 4.5
    assert data["nombre_avis"] == 2
    avis_by_reservation = {
        entry["reservation_id"]: entry for entry in data["avis"]
    }
    assert avis_by_reservation == {
        reservations[0].id: {
            "id": first.json()["id"],
            "reservation_id": reservations[0].id,
            "note": 4,
            "commentaire": "Conforme",
            "created_at": first.json()["created_at"],
            "auteur": "Bob",
        },
        reservations[1].id: {
            "id": second.json()["id"],
            "reservation_id": reservations[1].id,
            "note": 5,
            "commentaire": None,
            "created_at": second.json()["created_at"],
            "auteur": "Bob",
        },
    }


def test_ac_03_2_consulter_annonce_sans_avis_sans_note_fictive_api(
    client: TestClient,
    item: dict,
) -> None:
    response = client.get(f"/items/{item['id']}/avis")

    assert response.status_code == 200
    assert response.json() == {
        "moyenne": None,
        "nombre_avis": 0,
        "avis": [],
    }


def test_ac_03_3_consulter_avis_annonce_inexistante_api(
    client: TestClient,
) -> None:
    response = client.get("/items/999999/avis")

    assert response.status_code == 404

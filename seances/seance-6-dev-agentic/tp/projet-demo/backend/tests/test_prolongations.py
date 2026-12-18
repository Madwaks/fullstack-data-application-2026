from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from threading import Barrier, Event, Lock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import ConflictError
from app.core.config import settings
from app.core.security import create_access_token
from app.main import app
from app.models.item import Item
from app.models.prolongation_pret import ProlongationPret
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.item import ItemRepository
from app.repositories.prolongation_pret import ProlongationPretRepository
from app.schemas.prolongation_pret import ProlongationCreate, ProlongationRead
from app.schemas.reservation import ReservationCreate
from app.services.reservation import ReservationService
from app.services.prolongation_pret import ProlongationService


def _create_api_reservation(
    client_bob: TestClient,
    item: dict,
    *,
    date_debut: str = "2026-12-10",
    date_fin: str = "2026-12-12",
) -> dict:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": date_debut,
            "date_fin": date_fin,
        },
    )
    assert response.status_code == 201
    return response.json()


def _post_prolongation(
    client_bob: TestClient,
    reservation_id: int,
    *,
    nouvelle_date_fin: str = "2026-12-15",
    motif: str = "Prolongation demandée",
):
    return client_bob.post(
        f"/reservations/{reservation_id}/prolongations",
        json={
            "nouvelle_date_fin": nouvelle_date_fin,
            "motif": motif,
        },
    )


def _third_party_client(db: Session) -> TestClient:
    third_party = User(
        email=f"third-party-{uuid4().hex}@test.fr",
        display_name="Third party",
        password_hash="hash",
    )
    db.add(third_party)
    db.flush()
    token, _ = create_access_token(third_party.id)
    return TestClient(
        app,
        headers={"Authorization": f"Bearer {token}"},
    )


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
        {
            "ancienne_date_fin": date(2026, 12, 5),
            "nouvelle_date_fin": date(2026, 12, 6),
            "motif": "\t\r\n",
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


def test_ac_01_1_creer_demande_active_retourne_201_et_totaux(
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)

    response = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-15",
    )

    assert response.status_code == 201
    data = response.json()
    assert data["reservation_id"] == reservation["id"]
    assert data["ancienne_date_fin"] == "2026-12-12"
    assert data["nouvelle_date_fin"] == "2026-12-15"
    assert data["statut"] == "en_attente"
    assert Decimal(data["total_avant"]) == Decimal("50.00")
    assert Decimal(data["total_propose"]) == Decimal("125.00")


def test_ac_01_2_creation_prolongation_reservation_inexistante_retourne_404(
    client_bob: TestClient,
) -> None:
    response = _post_prolongation(client_bob, 999999)

    assert response.status_code == 404


def test_ac_01_3_creation_prolongation_exige_emprunteur_authentifie(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    db_session: Session,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    payload = {
        "nouvelle_date_fin": "2026-12-15",
        "motif": "Demande non autorisée",
    }

    assert client.post(
        f"/reservations/{reservation['id']}/prolongations",
        json=payload,
    ).status_code == 401
    assert client_alice.post(
        f"/reservations/{reservation['id']}/prolongations",
        json=payload,
    ).status_code == 403

    with _third_party_client(db_session) as third_party:
        assert third_party.post(
            f"/reservations/{reservation['id']}/prolongations",
            json=payload,
        ).status_code == 403


def test_ac_01_4_creation_prolongation_reservation_inactive_retourne_409(
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    assert client_bob.post(
        f"/reservations/{reservation['id']}/annuler"
    ).status_code == 200

    response = _post_prolongation(client_bob, reservation["id"])

    assert response.status_code == 409


def test_ac_01_5_creation_prolongation_valide_date_et_motif(
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    invalid_payloads = (
        {"nouvelle_date_fin": "2026-12-12", "motif": "Date identique"},
        {"nouvelle_date_fin": "2026-12-15", "motif": ""},
        {"nouvelle_date_fin": "2026-12-15", "motif": "   "},
        {"nouvelle_date_fin": "2026-12-15", "motif": "x" * 501},
    )

    for payload in invalid_payloads:
        response = client_bob.post(
            f"/reservations/{reservation['id']}/prolongations",
            json=payload,
        )
        assert response.status_code == 422


def test_ac_01_6_creation_prolongation_demande_deja_en_attente_retourne_409(
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    assert _post_prolongation(client_bob, reservation["id"]).status_code == 201

    response = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-16",
    )

    assert response.status_code == 409


def test_ac_01_7_creation_prolongation_chevauchement_actif_retourne_409(
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    _create_api_reservation(
        client_bob,
        item,
        date_debut="2026-12-13",
        date_fin="2026-12-16",
    )

    response = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-15",
    )

    assert response.status_code == 409


def test_ac_02_1_accepter_prolongation_met_a_jour_reservation_et_totaux(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    created = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-15",
    )
    assert created.status_code == 201

    response = client_alice.post(
        f"/prolongations/{created.json()['id']}/accepter"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["statut"] == "acceptee"
    assert data["traitee_at"] is not None
    assert Decimal(data["total_avant"]) == Decimal("50.00")
    assert Decimal(data["total_propose"]) == Decimal("125.00")
    updated_reservation = client_bob.get(
        f"/reservations/{reservation['id']}"
    ).json()
    assert updated_reservation["date_fin"] == "2026-12-15"


def test_ac_02_2_refuser_prolongation_conserve_date_fin(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    created = _post_prolongation(client_bob, reservation["id"])
    assert created.status_code == 201

    response = client_alice.post(
        f"/prolongations/{created.json()['id']}/refuser"
    )

    assert response.status_code == 200
    assert response.json()["statut"] == "refusee"
    assert response.json()["traitee_at"] is not None
    assert client_bob.get(
        f"/reservations/{reservation['id']}"
    ).json()["date_fin"] == "2026-12-12"


def test_ac_02_3_arbitrer_prolongation_inexistante_retourne_404(
    client_bob: TestClient,
) -> None:
    assert client_bob.post(
        "/prolongations/999999/accepter"
    ).status_code == 404
    assert client_bob.post(
        "/prolongations/999999/refuser"
    ).status_code == 404


def test_ac_02_4_arbitrage_prolongation_exige_proprietaire_authentifie(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    db_session: Session,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    created = _post_prolongation(client_bob, reservation["id"])
    assert created.status_code == 201
    prolongation_id = created.json()["id"]

    with _third_party_client(db_session) as third_party:
        for action in ("accepter", "refuser"):
            path = f"/prolongations/{prolongation_id}/{action}"
            assert client.post(path).status_code == 401
            assert client_bob.post(path).status_code == 403
            assert third_party.post(path).status_code == 403


def test_ac_02_5_arbitrer_demande_traitee_ou_reservation_inactive_retourne_409(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    accepted_reservation = _create_api_reservation(client_bob, item)
    accepted = _post_prolongation(client_bob, accepted_reservation["id"])
    assert accepted.status_code == 201
    accepted_id = accepted.json()["id"]
    assert client_alice.post(
        f"/prolongations/{accepted_id}/accepter"
    ).status_code == 200
    assert client_alice.post(
        f"/prolongations/{accepted_id}/accepter"
    ).status_code == 409
    assert client_alice.post(
        f"/prolongations/{accepted_id}/refuser"
    ).status_code == 409

    refused_reservation = _create_api_reservation(
        client_bob,
        item,
        date_debut="2026-12-20",
        date_fin="2026-12-22",
    )
    refused = _post_prolongation(
        client_bob,
        refused_reservation["id"],
        nouvelle_date_fin="2026-12-24",
    )
    assert refused.status_code == 201
    refused_id = refused.json()["id"]
    assert client_alice.post(
        f"/prolongations/{refused_id}/refuser"
    ).status_code == 200
    assert client_alice.post(
        f"/prolongations/{refused_id}/accepter"
    ).status_code == 409
    assert client_alice.post(
        f"/prolongations/{refused_id}/refuser"
    ).status_code == 409

    inactive_reservation = _create_api_reservation(
        client_bob,
        item,
        date_debut="2026-12-30",
        date_fin="2027-01-02",
    )
    inactive = _post_prolongation(
        client_bob,
        inactive_reservation["id"],
        nouvelle_date_fin="2027-01-05",
    )
    assert inactive.status_code == 201
    inactive_id = inactive.json()["id"]
    assert client_alice.post(
        f"/reservations/{inactive_reservation['id']}/terminer"
    ).status_code == 200
    assert client_alice.post(
        f"/prolongations/{inactive_id}/accepter"
    ).status_code == 409
    assert client_alice.post(
        f"/prolongations/{inactive_id}/refuser"
    ).status_code == 409


def test_ac_02_6_accepter_prolongation_conflit_apparu_ne_modifie_aucune_donnee(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    created = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-15",
    )
    assert created.status_code == 201
    _create_api_reservation(
        client_bob,
        item,
        date_debut="2026-12-13",
        date_fin="2026-12-16",
    )

    response = client_alice.post(
        f"/prolongations/{created.json()['id']}/accepter"
    )

    assert response.status_code == 409
    current_reservation = client_bob.get(
        f"/reservations/{reservation['id']}"
    ).json()
    assert current_reservation["date_fin"] == "2026-12-12"
    history = client_bob.get(
        f"/reservations/{reservation['id']}/prolongations"
    ).json()
    assert history[0]["statut"] == "en_attente"


def test_ac_03_1_historique_prolongations_autorise_et_trie(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    first = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-14",
        motif="Première demande",
    )
    assert first.status_code == 201
    assert client_alice.post(
        f"/prolongations/{first.json()['id']}/refuser"
    ).status_code == 200
    second = _post_prolongation(
        client_bob,
        reservation["id"],
        nouvelle_date_fin="2026-12-15",
        motif="Deuxième demande",
    )
    assert second.status_code == 201

    borrower_history = client_bob.get(
        f"/reservations/{reservation['id']}/prolongations"
    )
    owner_history = client_alice.get(
        f"/reservations/{reservation['id']}/prolongations"
    )

    assert borrower_history.status_code == 200
    assert owner_history.status_code == 200
    expected_ids = [first.json()["id"], second.json()["id"]]
    assert [entry["id"] for entry in borrower_history.json()] == expected_ids
    assert [entry["id"] for entry in owner_history.json()] == expected_ids
    assert borrower_history.json()[0]["created_at"] <= borrower_history.json()[1]["created_at"]


def test_ac_03_2_historique_prolongations_refuse_aux_non_parties(
    client: TestClient,
    client_bob: TestClient,
    db_session: Session,
    item: dict,
) -> None:
    reservation = _create_api_reservation(client_bob, item)
    path = f"/reservations/{reservation['id']}/prolongations"

    assert client.get(path).status_code == 401
    with _third_party_client(db_session) as third_party:
        assert third_party.get(path).status_code == 403
    assert client_bob.get(
        "/reservations/999999/prolongations"
    ).status_code == 404


def test_prolongation_et_creation_reservation_concurrentes_sont_serialisees(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_engine(settings.test_database_url, pool_pre_ping=True)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    prefix = uuid4().hex
    user_ids: list[int] = []
    item_id = 0
    reservation_id = 0
    prolongation_id = 0
    owner_id = 0
    borrower_id = 0
    new_borrower_id = 0
    old_end = date(2027, 1, 3)
    new_end = date(2027, 1, 6)
    booking_start = date(2027, 1, 4)
    booking_end = date(2027, 1, 7)

    try:
        with session_factory() as db:
            owner = User(
                email=f"owner-{prefix}@test.fr",
                display_name="Owner",
                password_hash="hash",
            )
            borrower = User(
                email=f"borrower-{prefix}@test.fr",
                display_name="Borrower",
                password_hash="hash",
            )
            new_borrower = User(
                email=f"new-borrower-{prefix}@test.fr",
                display_name="New borrower",
                password_hash="hash",
            )
            db.add_all([owner, borrower, new_borrower])
            db.flush()
            owner_id, borrower_id, new_borrower_id = (
                owner.id,
                borrower.id,
                new_borrower.id,
            )
            user_ids = [owner_id, borrower_id, new_borrower_id]

            item = Item(
                owner_id=owner_id,
                titre="Objet concurrency test",
                tarif_jour=10,
            )
            db.add(item)
            db.flush()
            item_id = item.id

            reservation = Reservation(
                item_id=item_id,
                borrower_id=borrower_id,
                date_debut=date(2027, 1, 1),
                date_fin=old_end,
                statut="active",
            )
            db.add(reservation)
            db.flush()
            reservation_id = reservation.id

            prolongation = ProlongationPretRepository(db).add(
                reservation_id=reservation_id,
                ancienne_date_fin=old_end,
                nouvelle_date_fin=new_end,
                motif="Demande concurrente",
            )
            prolongation_id = prolongation.id
            db.commit()

        start = Barrier(2)
        first_lock_acquired = Event()
        second_lock_attempted = Event()
        release_first_lock = Event()
        counter_lock = Lock()
        lock_call_count = 0
        original_lock = ItemRepository.get_for_update

        def serialize_lock(
            repository: ItemRepository,
            current_item_id: int,
        ) -> Item | None:
            nonlocal lock_call_count
            with counter_lock:
                lock_call_count += 1
                call_number = lock_call_count

            if call_number == 1:
                item = original_lock(repository, current_item_id)
                first_lock_acquired.set()
                if not release_first_lock.wait(timeout=10):
                    raise TimeoutError("Timed out waiting to release the item lock")
                return item

            second_lock_attempted.set()
            return original_lock(repository, current_item_id)

        monkeypatch.setattr(ItemRepository, "get_for_update", serialize_lock)

        def accept_extension() -> str:
            with session_factory() as db:
                start.wait(timeout=10)
                try:
                    ProlongationService(db).accept(
                        prolongation_id,
                        user_id=owner_id,
                    )
                    db.commit()
                    return "accepted"
                except ConflictError:
                    db.rollback()
                    return "conflict"

        def create_overlapping_reservation() -> str:
            with session_factory() as db:
                start.wait(timeout=10)
                try:
                    ReservationService(db).create_reservation(
                        ReservationCreate(
                            item_id=item_id,
                            date_debut=booking_start,
                            date_fin=booking_end,
                        ),
                        borrower_id=new_borrower_id,
                    )
                    db.commit()
                    return "reserved"
                except ConflictError:
                    db.rollback()
                    return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            accept_result = executor.submit(accept_extension)
            booking_result = executor.submit(create_overlapping_reservation)
            try:
                assert first_lock_acquired.wait(timeout=10)
                assert second_lock_attempted.wait(timeout=10)
            finally:
                release_first_lock.set()

            outcomes = {accept_result.result(timeout=10), booking_result.result(timeout=10)}

        assert outcomes in ({"accepted", "conflict"}, {"reserved", "conflict"})

        with session_factory() as db:
            reservation = db.get(Reservation, reservation_id)
            prolongation = db.get(ProlongationPret, prolongation_id)
            assert reservation is not None
            assert prolongation is not None

            overlapping = db.scalars(
                select(Reservation).where(
                    Reservation.item_id == item_id,
                    Reservation.id != reservation_id,
                    Reservation.statut == "active",
                    Reservation.date_debut < new_end,
                    Reservation.date_fin > old_end,
                )
            ).all()
            assert not (
                reservation.date_fin == new_end
                and overlapping
            )
            assert not (
                prolongation.statut == "acceptee"
                and overlapping
            )
    finally:
        if user_ids:
            with session_factory() as db:
                db.execute(delete(User).where(User.id.in_(user_ids)))
                db.commit()
        engine.dispose()

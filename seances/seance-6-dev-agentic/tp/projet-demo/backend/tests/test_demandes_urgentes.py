from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import create_access_token
from app.main import app
from app.models.demande_urgente import DemandeUrgente
from app.models.item import Item
from app.models.passation import PassationPin
from app.models.proposition_pret import PropositionPret
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.demande_urgente import DemandeUrgenteRepository
from app.repositories.item import ItemRepository
from app.repositories.proposition_pret import PropositionPretRepository
from app.schemas.demande_urgente import DemandeUrgenteCreate
from app.schemas.proposition_pret import PropositionPretCreate
from app.schemas.reservation import ReservationCreate
from app.services.demande_urgente import DemandeUrgenteService
from app.services.reservation import ReservationService


def _create_demande(
    db_session: Session,
    demandeur_id: int,
    *,
    statut: str = "ouverte",
) -> DemandeUrgente:
    repository = DemandeUrgenteRepository(db_session)
    demande = repository.add(
        demandeur_id=demandeur_id,
        titre="Perceuse",
        description="Pour un projet",
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 12),
        budget_max_jour=Decimal("20.00"),
    )
    if statut != "ouverte":
        repository.update_status(demande, statut)
    return demande


def _create_demande_with_two_propositions(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> tuple[DemandeUrgente, PropositionPret, PropositionPret]:
    demande = _create_demande(db_session, bob.id)
    other_item = Item(
        owner_id=alice.id,
        titre="Autre objet",
        tarif_jour=Decimal("10.00"),
        disponible=True,
    )
    db_session.add(other_item)
    db_session.flush()

    repository = PropositionPretRepository(db_session)
    first = repository.add(
        demande_id=demande.id,
        item_id=item["id"],
        preteur_id=alice.id,
        message="Première offre",
    )
    second = repository.add(
        demande_id=demande.id,
        item_id=other_item.id,
        preteur_id=alice.id,
        message="Deuxième offre",
    )
    return demande, first, second


def _create_api_demande(
    client_bob: TestClient,
    *,
    titre: str = "Perceuse urgente",
    date_debut: str = "2027-01-10",
    date_fin: str = "2027-01-12",
    budget_max_jour: float = 25.0,
) -> dict:
    response = client_bob.post(
        "/demandes",
        json={
            "titre": titre,
            "description": "Besoin pour un projet",
            "date_debut": date_debut,
            "date_fin": date_fin,
            "budget_max_jour": budget_max_jour,
        },
    )
    assert response.status_code == 201
    return response.json()


def _create_api_item(
    client: TestClient,
    *,
    titre: str = "Perceuse",
    disponible: bool = True,
) -> dict:
    response = client.post(
        "/items",
        json={
            "titre": titre,
            "description": "Objet de test",
            "tarif_jour": 10.0,
            "disponible": disponible,
        },
    )
    assert response.status_code == 201
    return response.json()


def _create_api_proposition(
    client: TestClient,
    demande_id: int,
    item_id: int,
):
    return client.post(
        f"/demandes/{demande_id}/propositions",
        json={"item_id": item_id, "message": "Je peux le prêter."},
    )


def test_schemas_demandes_urgentes_valident_champs_et_refusent_identites(
    bob: User,
) -> None:
    demande = DemandeUrgenteCreate(
        titre="  Perceuse  ",
        description=None,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 11),
        budget_max_jour=Decimal("20.00"),
    )
    assert demande.titre == "Perceuse"

    invalid_payloads = [
        {
            "titre": "   ",
            "date_debut": date(2027, 1, 10),
            "date_fin": date(2027, 1, 11),
            "budget_max_jour": Decimal("20.00"),
        },
        {
            "titre": "Perceuse",
            "date_debut": date(2027, 1, 10),
            "date_fin": date(2027, 1, 10),
            "budget_max_jour": Decimal("20.00"),
        },
        {
            "titre": "Perceuse",
            "date_debut": date(2027, 1, 10),
            "date_fin": date(2027, 1, 11),
            "budget_max_jour": Decimal("0"),
        },
        {
            "titre": "Perceuse",
            "date_debut": date(2027, 1, 10),
            "date_fin": date(2027, 1, 11),
            "budget_max_jour": Decimal("20.00"),
            "demandeur_id": bob.id,
        },
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            DemandeUrgenteCreate.model_validate(payload)

    with pytest.raises(ValidationError):
        PropositionPretCreate.model_validate(
            {"item_id": 1, "preteur_id": bob.id}
        )


def test_service_cree_liste_lit_et_annule_demande(
    db_session: Session,
    alice: User,
    bob: User,
) -> None:
    service = DemandeUrgenteService(db_session)
    demande = service.create_demande(
        DemandeUrgenteCreate(
            titre="Perceuse",
            description="Pour un projet",
            date_debut=date(2027, 1, 10),
            date_fin=date(2027, 1, 12),
            budget_max_jour=Decimal("20.00"),
        ),
        demandeur_id=bob.id,
    )

    assert service.get_demande(demande.id) is demande
    assert service.list_demandes() == [demande]
    with pytest.raises(ForbiddenError):
        service.cancel_demande(demande.id, user_id=alice.id)

    cancelled = service.cancel_demande(demande.id, user_id=bob.id)
    assert cancelled.statut == "annulee"
    assert service.list_demandes() == []
    with pytest.raises(ConflictError):
        service.cancel_demande(demande.id, user_id=bob.id)


def test_service_creation_proposition_verifie_disponibilite_chevauchement_et_doublon(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    service = DemandeUrgenteService(db_session)
    demande = _create_demande(db_session, bob.id)
    payload = PropositionPretCreate(item_id=item["id"], message="À votre disposition")

    created = service.create_proposition(demande.id, payload, preteur_id=alice.id)
    assert created.statut == "en_attente"

    with pytest.raises(ConflictError):
        service.create_proposition(demande.id, payload, preteur_id=alice.id)

    item_model = db_session.get(Item, item["id"])
    assert item_model is not None
    item_model.disponible = False
    db_session.flush()
    unavailable_demand = _create_demande(db_session, bob.id)
    with pytest.raises(ConflictError):
        service.create_proposition(
            unavailable_demand.id,
            payload,
            preteur_id=alice.id,
        )

    item_model.disponible = True
    db_session.add(
        Reservation(
            item_id=item_model.id,
            borrower_id=bob.id,
            date_debut=date(2027, 1, 11),
            date_fin=date(2027, 1, 13),
            statut="active",
        )
    )
    db_session.flush()
    with pytest.raises(ConflictError):
        service.create_proposition(
            unavailable_demand.id,
            payload,
            preteur_id=alice.id,
        )


def test_service_proposition_refuse_objet_tiers_auto_proposition_et_demande_fermee(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    service = DemandeUrgenteService(db_session)
    demande = _create_demande(db_session, bob.id)
    bob_item = Item(
        owner_id=bob.id,
        titre="Objet de Bob",
        tarif_jour=Decimal("10.00"),
        disponible=True,
    )
    db_session.add(bob_item)
    db_session.flush()

    with pytest.raises(ForbiddenError):
        service.create_proposition(
            demande.id,
            PropositionPretCreate(item_id=bob_item.id),
            preteur_id=alice.id,
        )
    with pytest.raises(ForbiddenError):
        service.create_proposition(
            demande.id,
            PropositionPretCreate(item_id=bob_item.id),
            preteur_id=bob.id,
        )

    DemandeUrgenteRepository(db_session).update_status(demande, "annulee")
    with pytest.raises(ConflictError):
        service.create_proposition(
            demande.id,
            PropositionPretCreate(item_id=item["id"]),
            preteur_id=alice.id,
        )


def test_service_acceptation_appelle_reservation_service_et_cree_pin(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demande, accepted, declined = _create_demande_with_two_propositions(
        db_session,
        alice,
        bob,
        item,
    )
    original_create = ReservationService.create_reservation
    calls = []

    def spy_create_reservation(
        service: ReservationService,
        data: ReservationCreate,
        borrower_id: int,
    ) -> Reservation:
        calls.append((data, borrower_id))
        return original_create(service, data, borrower_id)

    monkeypatch.setattr(
        ReservationService,
        "create_reservation",
        spy_create_reservation,
    )

    result = DemandeUrgenteService(db_session).accept_proposition(
        accepted.id,
        demandeur_id=bob.id,
    )

    assert result is accepted
    assert calls == [
        (
            ReservationCreate(
                item_id=item["id"],
                date_debut=demande.date_debut,
                date_fin=demande.date_fin,
            ),
            bob.id,
        )
    ]
    assert accepted.statut == "acceptee"
    assert declined.statut == "declinee"
    assert demande.statut == "satisfaite"

    reservation = db_session.scalar(
        select(Reservation).where(
            Reservation.item_id == item["id"],
            Reservation.borrower_id == bob.id,
        )
    )
    assert reservation is not None
    passation = db_session.scalar(
        select(PassationPin).where(PassationPin.reservation_id == reservation.id)
    )
    assert passation is not None
    assert len(passation.code_retrait) == 6
    assert len(passation.code_restitution) == 6
    assert passation.code_retrait != passation.code_restitution


def test_service_acceptation_verrouille_demande_puis_objet(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, accepted, _ = _create_demande_with_two_propositions(
        db_session,
        alice,
        bob,
        item,
    )
    service = DemandeUrgenteService(db_session)
    events = []
    original_lock_demand = service.demande_repo.get_for_update
    original_lock_item = ItemRepository.get_for_update

    def lock_demand(demande_id: int) -> DemandeUrgente | None:
        events.append("demande")
        return original_lock_demand(demande_id)

    def lock_item(
        repository: ItemRepository,
        item_id: int,
    ) -> Item | None:
        events.append("item")
        return original_lock_item(repository, item_id)

    monkeypatch.setattr(service.demande_repo, "get_for_update", lock_demand)
    monkeypatch.setattr(ItemRepository, "get_for_update", lock_item)

    service.accept_proposition(accepted.id, demandeur_id=bob.id)

    assert events == ["demande", "item"]


def test_service_proposition_verrouille_demande_puis_objet(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = DemandeUrgenteService(db_session)
    demande = _create_demande(db_session, bob.id)
    events = []
    original_lock_demand = service.demande_repo.get_for_update
    original_lock_item = service.item_repo.get_for_update
    original_overlap = service.reservation_repo.has_overlap

    def lock_demand(demande_id: int) -> DemandeUrgente | None:
        events.append("demande")
        return original_lock_demand(demande_id)

    def lock_item(item_id: int) -> Item | None:
        events.append("item")
        return original_lock_item(item_id)

    def check_overlap(item_id: int, date_debut: date, date_fin: date) -> bool:
        events.append("overlap")
        return original_overlap(item_id, date_debut, date_fin)

    monkeypatch.setattr(service.demande_repo, "get_for_update", lock_demand)
    monkeypatch.setattr(service.item_repo, "get_for_update", lock_item)
    monkeypatch.setattr(service.reservation_repo, "has_overlap", check_overlap)

    service.create_proposition(
        demande.id,
        PropositionPretCreate(item_id=item["id"]),
        preteur_id=alice.id,
    )

    assert events == ["demande", "item", "overlap"]


def test_service_acceptation_refuse_non_demandeur_et_proposition_absente(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    _, accepted, _ = _create_demande_with_two_propositions(
        db_session,
        alice,
        bob,
        item,
    )
    service = DemandeUrgenteService(db_session)

    with pytest.raises(ForbiddenError):
        service.accept_proposition(accepted.id, demandeur_id=alice.id)
    with pytest.raises(NotFoundError):
        service.accept_proposition(999999, demandeur_id=bob.id)


@pytest.mark.parametrize(
    "overrides",
    [
        {"date_fin": date(2027, 1, 10)},
        {"date_fin": date(2027, 1, 9)},
        {"budget_max_jour": Decimal("0")},
        {"budget_max_jour": Decimal("-1")},
        {"titre": " \t"},
        {"statut": "invalide"},
    ],
    ids=[
        "dates-egales",
        "dates-inversees",
        "budget-nul",
        "budget-negatif",
        "titre-vide",
        "statut-invalide",
    ],
)
def test_demandes_urgentes_contraintes_dates_budget_titre_et_statuts(
    db_session: Session,
    bob: User,
    overrides: dict,
) -> None:
    values = {
        "demandeur_id": bob.id,
        "titre": "Perceuse",
        "description": "Pour demain",
        "date_debut": date(2027, 1, 10),
        "date_fin": date(2027, 1, 11),
        "budget_max_jour": Decimal("20.00"),
    }
    values.update(overrides)

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(DemandeUrgente(**values))
            db_session.flush()


def test_propositions_pret_unicite_demande_item(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    demande = DemandeUrgenteRepository(db_session).add(
        demandeur_id=bob.id,
        titre="Perceuse",
        description=None,
        date_debut=date(2027, 1, 10),
        date_fin=date(2027, 1, 11),
        budget_max_jour=Decimal("20.00"),
    )
    repository = PropositionPretRepository(db_session)
    first = repository.add(
        demande_id=demande.id,
        item_id=item["id"],
        preteur_id=alice.id,
        message="Je peux la prêter.",
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            repository.add(
                demande_id=demande.id,
                item_id=item["id"],
                preteur_id=alice.id,
            )

    assert repository.get(first.id) is first


def test_demandes_urgentes_repositories_liste_et_verrouillage(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demande_repository = DemandeUrgenteRepository(db_session)
    later = demande_repository.add(
        demandeur_id=bob.id,
        titre="Demande tardive",
        description=None,
        date_debut=date(2027, 2, 1),
        date_fin=date(2027, 2, 2),
        budget_max_jour=Decimal("20.00"),
    )
    earlier = demande_repository.add(
        demandeur_id=bob.id,
        titre="Demande anticipée",
        description=None,
        date_debut=date(2027, 1, 1),
        date_fin=date(2027, 1, 2),
        budget_max_jour=Decimal("20.00"),
    )
    closed = demande_repository.add(
        demandeur_id=bob.id,
        titre="Demande fermée",
        description=None,
        date_debut=date(2027, 1, 15),
        date_fin=date(2027, 1, 16),
        budget_max_jour=Decimal("20.00"),
    )
    demande_repository.update_status(closed, "annulee")

    assert demande_repository.get(earlier.id) is earlier
    assert demande_repository.list_open() == [earlier, later]

    extra_item = Item(
        owner_id=alice.id,
        titre="Autre objet",
        tarif_jour=Decimal("10.00"),
        disponible=True,
    )
    db_session.add(extra_item)
    db_session.flush()

    proposition_repository = PropositionPretRepository(db_session)
    first = proposition_repository.add(
        demande_id=earlier.id,
        item_id=item["id"],
        preteur_id=alice.id,
    )
    second = proposition_repository.add(
        demande_id=earlier.id,
        item_id=extra_item.id,
        preteur_id=alice.id,
    )
    first.created_at = datetime(2027, 1, 1, tzinfo=timezone.utc)
    second.created_at = datetime(2027, 1, 2, tzinfo=timezone.utc)
    db_session.flush()

    assert proposition_repository.get(first.id) is first
    assert proposition_repository.list_for_demande(earlier.id) == [first, second]

    statements = []

    def capture_statement(statement):
        statements.append(statement)
        return None

    monkeypatch.setattr(db_session, "scalar", capture_statement)

    assert demande_repository.get_for_update(earlier.id) is None
    assert proposition_repository.get_for_update(first.id) is None
    assert len(statements) == 2
    assert all(
        "FOR UPDATE"
        in str(statement.compile(dialect=postgresql.dialect())).upper()
        for statement in statements
    )


def test_ac_01_1_publier_demande_ouverte_et_lister_200(
    client_bob: TestClient,
) -> None:
    created = _create_api_demande(client_bob)

    assert created["statut"] == "ouverte"
    assert created["demandeur_id"] > 0

    listed = client_bob.get("/demandes")
    assert listed.status_code == 200
    assert any(demande["id"] == created["id"] for demande in listed.json())

    detail = client_bob.get(f"/demandes/{created['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == created["id"]


def test_ac_01_2_routes_ecriture_refusent_anonyme(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    demande = _create_api_demande(client_bob)
    proposition = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )
    assert proposition.status_code == 201

    payload = {
        "titre": "Demande anonyme",
        "description": "Test",
        "date_debut": "2027-01-10",
        "date_fin": "2027-01-12",
        "budget_max_jour": 20,
    }
    assert client.post("/demandes", json=payload).status_code == 401
    assert client.post(
        f"/demandes/{demande['id']}/propositions",
        json={"item_id": item["id"]},
    ).status_code == 401
    assert client.post(
        f"/propositions/{proposition.json()['id']}/accepter"
    ).status_code == 401
    assert client.get("/demandes").status_code == 401
    assert client.get(f"/demandes/{demande['id']}").status_code == 401


def test_ac_01_3_schema_refuse_dates_budget_et_titre_invalides(
    client_bob: TestClient,
) -> None:
    base_payload = {
        "titre": "Perceuse urgente",
        "description": "Besoin de test",
        "date_debut": "2027-01-10",
        "date_fin": "2027-01-12",
        "budget_max_jour": 20,
    }
    invalid_payloads = [
        {**base_payload, "date_fin": "2027-01-09"},
        {**base_payload, "date_fin": "2027-01-10"},
        {**base_payload, "budget_max_jour": 0},
        {**base_payload, "budget_max_jour": -1},
        {**base_payload, "titre": ""},
        {**base_payload, "titre": "   "},
    ]

    for payload in invalid_payloads:
        response = client_bob.post("/demandes", json=payload)
        assert response.status_code == 422


def test_ac_01_4_annuler_demande_propre_et_refuser_tiers(
    client_alice: TestClient,
    client_bob: TestClient,
) -> None:
    demande = _create_api_demande(client_bob)

    cancelled = client_bob.post(f"/demandes/{demande['id']}/annuler")
    assert cancelled.status_code == 200
    assert cancelled.json()["statut"] == "annulee"

    forbidden = client_alice.post(f"/demandes/{demande['id']}/annuler")
    assert forbidden.status_code == 403


def test_ac_02_1_proposer_item_disponible_cree_en_attente(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    demande = _create_api_demande(client_bob)

    response = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )

    assert response.status_code == 201
    assert response.json()["statut"] == "en_attente"
    assert response.json()["item_id"] == item["id"]


def test_ac_02_2_refuser_proposition_item_autre_proprietaire_403(
    client_alice: TestClient,
    client_bob: TestClient,
) -> None:
    demande = _create_api_demande(client_bob)
    bob_item = _create_api_item(client_bob, titre="Objet de Bob")

    response = _create_api_proposition(
        client_alice,
        demande["id"],
        bob_item["id"],
    )

    assert response.status_code == 403


def test_ac_02_3_refuser_auto_proposition(
    client_bob: TestClient,
) -> None:
    demande = _create_api_demande(client_bob)
    bob_item = _create_api_item(client_bob, titre="Objet du demandeur")

    response = _create_api_proposition(
        client_bob,
        demande["id"],
        bob_item["id"],
    )

    assert response.status_code == 403


def test_ac_02_4_refuser_item_indisponible_ou_reserve_409(
    client_alice: TestClient,
    client_bob: TestClient,
) -> None:
    demande = _create_api_demande(client_bob)
    unavailable_item = _create_api_item(
        client_alice,
        titre="Objet indisponible",
        disponible=False,
    )
    unavailable = _create_api_proposition(
        client_alice,
        demande["id"],
        unavailable_item["id"],
    )
    assert unavailable.status_code == 409

    available_item = _create_api_item(client_alice, titre="Objet réservé")
    reservation = client_bob.post(
        "/reservations",
        json={
            "item_id": available_item["id"],
            "date_debut": "2027-01-11",
            "date_fin": "2027-01-13",
        },
    )
    assert reservation.status_code == 201

    overlapping = _create_api_proposition(
        client_alice,
        demande["id"],
        available_item["id"],
    )
    assert overlapping.status_code == 409


def test_ac_02_5_refuser_proposition_demande_non_ouverte_ou_absente(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    cancelled = _create_api_demande(client_bob)
    assert _create_api_proposition(
        client_alice,
        cancelled["id"],
        item["id"],
    ).status_code == 201
    assert client_bob.post(
        f"/demandes/{cancelled['id']}/annuler"
    ).status_code == 200
    assert _create_api_proposition(
        client_alice,
        cancelled["id"],
        item["id"],
    ).status_code == 409

    missing = _create_api_proposition(client_alice, 999999, item["id"])
    assert missing.status_code == 404

    satisfied = _create_api_demande(client_bob, titre="Demande satisfaite")
    offer = _create_api_proposition(client_alice, satisfied["id"], item["id"])
    assert offer.status_code == 201
    assert client_bob.post(
        f"/propositions/{offer.json()['id']}/accepter"
    ).status_code == 200
    assert _create_api_proposition(
        client_alice,
        satisfied["id"],
        item["id"],
    ).status_code == 409


def test_ac_02_6_refuser_doublon_demande_item_409(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    demande = _create_api_demande(client_bob)
    first = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )
    assert first.status_code == 201

    duplicate = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )
    assert duplicate.status_code == 409


def test_ac_03_1_accepter_proposition_cree_reservation_pin_et_decline_autres(
    db_session: Session,
    client_alice: TestClient,
    client_bob: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    demande = _create_api_demande(client_bob)
    p1 = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )
    assert p1.status_code == 201

    carol = User(
        email="carol@test.fr",
        display_name="Carol",
        password_hash="test-hash",
    )
    db_session.add(carol)
    db_session.flush()
    token, _ = create_access_token(carol.id)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client_carol:
        carol_item = _create_api_item(client_carol, titre="Objet de Carol")
        p2 = _create_api_proposition(
            client_carol,
            demande["id"],
            carol_item["id"],
        )
        assert p2.status_code == 201

    accepted = client_bob.post(f"/propositions/{p1.json()['id']}/accepter")
    assert accepted.status_code == 200
    assert accepted.json()["statut"] == "acceptee"

    detail = client_bob.get(f"/demandes/{demande['id']}")
    assert detail.status_code == 200
    assert detail.json()["statut"] == "satisfaite"
    statuses = {
        proposal["id"]: proposal["statut"]
        for proposal in detail.json()["propositions"]
    }
    assert statuses == {
        p1.json()["id"]: "acceptee",
        p2.json()["id"]: "declinee",
    }

    reservation = db_session.scalar(
        select(Reservation).where(
            Reservation.item_id == item["id"],
            Reservation.borrower_id == bob.id,
        )
    )
    assert reservation is not None
    assert reservation.statut == "active"
    passation = db_session.scalar(
        select(PassationPin).where(PassationPin.reservation_id == reservation.id)
    )
    assert passation is not None
    assert len(passation.code_retrait) == 6
    assert len(passation.code_restitution) == 6
    assert passation.code_retrait != passation.code_restitution


def test_ac_03_2_refuser_acceptation_par_non_demandeur_403(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    demande = _create_api_demande(client_bob)
    proposal = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )
    assert proposal.status_code == 201

    response = client_alice.post(
        f"/propositions/{proposal.json()['id']}/accepter"
    )

    assert response.status_code == 403
    detail = client_bob.get(f"/demandes/{demande['id']}")
    assert detail.json()["statut"] == "ouverte"
    assert detail.json()["propositions"][0]["statut"] == "en_attente"


def test_ac_03_3_conflit_acceptation_rollbacke_demande_et_propositions(
    db_session: Session,
    client_alice: TestClient,
    client_bob: TestClient,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    demande = _create_api_demande(client_bob)
    p1 = _create_api_proposition(
        client_alice,
        demande["id"],
        item["id"],
    )
    second_item = _create_api_item(client_alice, titre="Deuxième objet")
    p2 = _create_api_proposition(
        client_alice,
        demande["id"],
        second_item["id"],
    )
    assert p1.status_code == 201
    assert p2.status_code == 201

    conflicting_reservation = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2027-01-11",
            "date_fin": "2027-01-13",
        },
    )
    assert conflicting_reservation.status_code == 201
    reservation_count_before = len(
        db_session.scalars(select(Reservation)).all()
    )

    response = client_bob.post(
        f"/propositions/{p1.json()['id']}/accepter"
    )
    assert response.status_code == 409

    detail = client_bob.get(f"/demandes/{demande['id']}")
    assert detail.status_code == 200
    assert detail.json()["statut"] == "ouverte"
    statuses = {
        proposal["id"]: proposal["statut"]
        for proposal in detail.json()["propositions"]
    }
    assert statuses == {
        p1.json()["id"]: "en_attente",
        p2.json()["id"]: "en_attente",
    }
    assert len(db_session.scalars(select(Reservation)).all()) == reservation_count_before
    assert db_session.get(DemandeUrgente, demande["id"]).statut == "ouverte"
    assert db_session.get(PropositionPret, p1.json()["id"]).statut == "en_attente"
    assert db_session.get(PropositionPret, p2.json()["id"]).statut == "en_attente"


def test_ac_03_4_refuser_acceptation_demande_non_ouverte_ou_proposition_absente(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    cancelled = _create_api_demande(client_bob, titre="Demande annulée")
    cancelled_offer = _create_api_proposition(
        client_alice,
        cancelled["id"],
        item["id"],
    )
    assert cancelled_offer.status_code == 201
    assert client_bob.post(
        f"/demandes/{cancelled['id']}/annuler"
    ).status_code == 200
    assert client_bob.post(
        f"/propositions/{cancelled_offer.json()['id']}/accepter"
    ).status_code == 409

    satisfied = _create_api_demande(client_bob, titre="Demande satisfaite")
    first_item = _create_api_item(client_alice, titre="Objet accepté")
    second_item = _create_api_item(client_alice, titre="Objet décliné")
    accepted_offer = _create_api_proposition(
        client_alice,
        satisfied["id"],
        first_item["id"],
    )
    other_offer = _create_api_proposition(
        client_alice,
        satisfied["id"],
        second_item["id"],
    )
    assert accepted_offer.status_code == 201
    assert other_offer.status_code == 201
    assert client_bob.post(
        f"/propositions/{accepted_offer.json()['id']}/accepter"
    ).status_code == 200
    assert client_bob.post(
        f"/propositions/{other_offer.json()['id']}/accepter"
    ).status_code == 409
    assert client_bob.post("/propositions/999999/accepter").status_code == 404

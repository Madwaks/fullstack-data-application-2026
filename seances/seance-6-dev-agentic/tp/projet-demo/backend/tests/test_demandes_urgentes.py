from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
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
from sqlalchemy import select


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

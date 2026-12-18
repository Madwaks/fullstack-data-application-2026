from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.demande_urgente import DemandeUrgente
from app.models.item import Item
from app.models.proposition_pret import PropositionPret
from app.models.user import User
from app.repositories.demande_urgente import DemandeUrgenteRepository
from app.repositories.proposition_pret import PropositionPretRepository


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

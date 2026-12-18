from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import create_access_token
from app.main import app
from app.models.etat_des_lieux import EtatDesLieux
from app.models.reservation import Reservation
from app.models.user import User
from app.repositories.etat_des_lieux import EtatDesLieuxRepository
from app.schemas.etat_des_lieux import (
    EtatDesLieuxDepartCreate,
    EtatDesLieuxRetourCreate,
    LitigeReponseCreate,
)
from app.services.etat_des_lieux import EtatDesLieuxService

MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "c83f71a2d904_create_etats_des_lieux.py"
)


def test_etats_des_lieux_migration_cree_table_et_contraintes(
    db_session: Session,
) -> None:
    spec = spec_from_file_location("etats_des_lieux_migration", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    connection = db_session.connection()
    assert migration.down_revision == "b54fd39e12ab"
    connection.exec_driver_sql("DROP TABLE etats_des_lieux")

    operations = Operations(MigrationContext.configure(connection))
    operations.drop_constraint("statut_valide", "reservations", type_="check")
    operations.create_check_constraint(
        "statut_valide",
        "reservations",
        "statut IN ('active', 'annulee', 'terminee')",
    )

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    inspector = inspect(connection)
    assert "etats_des_lieux" in inspector.get_table_names()

    columns = {column["name"]: column for column in inspector.get_columns("etats_des_lieux")}
    assert {
        "id",
        "reservation_id",
        "type_etape",
        "etat_general",
        "accessoires",
        "observations",
        "conforme",
        "motif_litige",
        "reponse_emprunteur",
        "created_at",
    } <= columns.keys()
    assert columns["accessoires"]["type"].__class__.__name__ == "JSON"

    unique_constraints = inspector.get_unique_constraints("etats_des_lieux")
    assert any(
        constraint["name"] == "uq_etats_des_lieux_reservation_type_etape"
        and constraint["column_names"] == ["reservation_id", "type_etape"]
        for constraint in unique_constraints
    )

    check_constraints = inspector.get_check_constraints("etats_des_lieux")
    checks_by_name = {
        constraint["name"]: constraint["sqltext"] for constraint in check_constraints
    }
    assert "'depart'" in checks_by_name["ck_etats_des_lieux_type_etape"]
    assert "'retour'" in checks_by_name["ck_etats_des_lieux_type_etape"]
    for value in ("'neuf'", "'bon'", "'usure_normale'", "'endommage'"):
        assert value in checks_by_name["ck_etats_des_lieux_etat_general"]
    for name in (
        "ck_etats_des_lieux_observations_length",
        "ck_etats_des_lieux_motif_litige_length",
        "ck_etats_des_lieux_reponse_emprunteur_length",
    ):
        assert name in checks_by_name
        assert "500" in checks_by_name[name]

    foreign_keys = inspector.get_foreign_keys("etats_des_lieux")
    assert any(
        constraint["name"] == "fk_etats_des_lieux_reservation_id_reservations"
        and constraint["constrained_columns"] == ["reservation_id"]
        and constraint["referred_table"] == "reservations"
        and constraint["referred_columns"] == ["id"]
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in foreign_keys
    )

    reservation_checks = {
        constraint["name"]: constraint["sqltext"]
        for constraint in inspector.get_check_constraints("reservations")
    }
    assert "'litige'" in reservation_checks["statut_valide"]

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()

    inspector = inspect(connection)
    assert "etats_des_lieux" not in inspector.get_table_names()
    reverted_checks = {
        constraint["name"]: constraint["sqltext"]
        for constraint in inspector.get_check_constraints("reservations")
    }
    assert "'litige'" not in reverted_checks["statut_valide"]

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    assert "etats_des_lieux" in inspect(connection).get_table_names()


def test_etats_des_lieux_sql_refuse_champs_requis_ou_textes_vides(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()

    columns = {
        column["name"]: column
        for column in inspect(db_session.connection()).get_columns("etats_des_lieux")
    }
    assert columns["etat_general"]["nullable"] is False
    assert columns["accessoires"]["nullable"] is False

    checks = {
        constraint["name"]
        for constraint in inspect(db_session.connection()).get_check_constraints(
            "etats_des_lieux"
        )
    }
    assert "ck_etats_des_lieux_motif_litige_non_vide" in checks
    assert "ck_etats_des_lieux_reponse_emprunteur_non_vide" in checks

    invalid_inserts = (
        """
        INSERT INTO etats_des_lieux
            (reservation_id, type_etape, etat_general, accessoires)
        VALUES (:reservation_id, 'depart', NULL, '[]'::json)
        """,
        """
        INSERT INTO etats_des_lieux
            (reservation_id, type_etape, etat_general, accessoires)
        VALUES (:reservation_id, 'depart', 'bon', NULL)
        """,
        """
        INSERT INTO etats_des_lieux
            (reservation_id, type_etape, etat_general, accessoires, conforme)
        VALUES (:reservation_id, 'retour', 'bon', '[]'::json, FALSE)
        """,
        """
        INSERT INTO etats_des_lieux
            (reservation_id, type_etape, etat_general, accessoires, conforme, motif_litige)
        VALUES (:reservation_id, 'retour', 'bon', '[]'::json, FALSE, '   ')
        """,
        """
        INSERT INTO etats_des_lieux
            (reservation_id, type_etape, etat_general, accessoires, conforme, reponse_emprunteur)
        VALUES (:reservation_id, 'retour', 'bon', '[]'::json, TRUE, '   ')
        """,
    )
    for statement in invalid_inserts:
        with pytest.raises(IntegrityError):
            with db_session.begin_nested():
                db_session.execute(
                    text(statement),
                    {"reservation_id": reservation.id},
                )


def test_etat_des_lieux_model_relie_reservation_en_cascade(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    etat = EtatDesLieux(
        type_etape="depart",
        etat_general="bon",
        accessoires=["chargeur"],
    )
    reservation.etats_des_lieux.append(etat)
    db_session.add(reservation)
    db_session.flush()

    assert etat.reservation_id == reservation.id
    assert etat.reservation is reservation

    db_session.delete(reservation)
    db_session.flush()

    assert db_session.get(EtatDesLieux, etat.id) is None


def test_reservation_model_accepte_statut_litige(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
        statut="litige",
    )
    db_session.add(reservation)
    db_session.flush()

    assert reservation.statut == "litige"


def test_etat_des_lieux_repository_get_depart_retour_et_reponse(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()
    repository = EtatDesLieuxRepository(db_session)

    depart = repository.add_depart(
        reservation_id=reservation.id,
        etat_general="bon",
        accessoires=["chargeur"],
        observations="État correct",
    )
    retour = repository.add_retour(
        reservation_id=reservation.id,
        conforme=False,
        etat_general="bon",
        accessoires=[],
        motif_litige="Chargeur manquant",
    )
    assert retour is not None
    response = repository.add_reponse_emprunteur(
        reservation_id=reservation.id,
        reponse_emprunteur="Le chargeur était déjà absent.",
    )
    assert response is not None

    assert repository.get_by_reservation_and_type(reservation.id, "depart") == depart
    assert repository.get_by_reservation_and_type(reservation.id, "retour") == retour
    assert repository.get_by_reservation(reservation.id) == [depart, retour]
    assert retour.reponse_emprunteur == "Le chargeur était déjà absent."
    assert reservation.statut == "litige"


def test_etat_des_lieux_repository_refuse_second_depart(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()
    repository = EtatDesLieuxRepository(db_session)
    first = repository.add_depart(
        reservation_id=reservation.id,
        etat_general="bon",
        accessoires=[],
    )

    with pytest.raises(IntegrityError):
        repository.add_depart(
            reservation_id=reservation.id,
            etat_general="endommage",
            accessoires=[],
        )

    assert repository.get_by_reservation_and_type(reservation.id, "depart") == first


def test_etat_des_lieux_repository_verrouille_reservation_active_pour_depart(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    active = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    inactive = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 12),
        date_fin=date(2026, 10, 14),
        statut="terminee",
    )
    stale_active = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 14),
        date_fin=date(2026, 10, 16),
    )
    db_session.add_all([active, inactive, stale_active])
    db_session.flush()
    repository = EtatDesLieuxRepository(db_session)
    db_session.execute(
        text("UPDATE reservations SET statut = 'terminee' WHERE id = :id"),
        {"id": stale_active.id},
    )
    assert stale_active.statut == "active"

    statements: list[str] = []
    connection = db_session.connection()

    def record_statement(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(connection, "before_cursor_execute", record_statement)
    try:
        depart = repository.add_depart(
            reservation_id=active.id,
            etat_general="bon",
            accessoires=[],
        )
        refused = repository.add_depart(
            reservation_id=inactive.id,
            etat_general="bon",
            accessoires=[],
        )
        stale_refused = repository.add_depart(
            reservation_id=stale_active.id,
            etat_general="bon",
            accessoires=[],
        )
    finally:
        event.remove(connection, "before_cursor_execute", record_statement)

    assert depart is not None
    assert any(
        "FOR UPDATE" in statement.upper() and "RESERVATIONS" in statement.upper()
        for statement in statements
    )
    assert refused is None
    assert repository.get_by_reservation_and_type(inactive.id, "depart") is None
    assert stale_refused is None
    assert repository.get_by_reservation_and_type(stale_active.id, "depart") is None


def test_etat_des_lieux_repository_refuse_second_retour(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()
    repository = EtatDesLieuxRepository(db_session)
    repository.add_depart(
        reservation_id=reservation.id,
        etat_general="bon",
        accessoires=[],
    )
    first = repository.add_retour(
        reservation_id=reservation.id,
        conforme=True,
        etat_general="bon",
        accessoires=[],
    )
    assert first is not None

    second = repository.add_retour(
        reservation_id=reservation.id,
        conforme=False,
        etat_general="endommage",
        accessoires=[],
        motif_litige="Dommage",
    )

    assert second is None
    assert repository.get_by_reservation_and_type(reservation.id, "retour") == first
    assert reservation.statut == "terminee"


def test_etat_des_lieux_repository_refuse_second_reponse(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()
    repository = EtatDesLieuxRepository(db_session)
    repository.add_depart(
        reservation_id=reservation.id,
        etat_general="bon",
        accessoires=[],
    )
    repository.add_retour(
        reservation_id=reservation.id,
        conforme=False,
        etat_general="endommage",
        accessoires=[],
        motif_litige="Dommage",
    )
    first = repository.add_reponse_emprunteur(
        reservation_id=reservation.id,
        reponse_emprunteur="Je conteste.",
    )
    assert first is not None

    second = repository.add_reponse_emprunteur(
        reservation_id=reservation.id,
        reponse_emprunteur="Autre réponse.",
    )

    assert second is None
    retour = repository.get_by_reservation_and_type(reservation.id, "retour")
    assert retour is not None
    assert retour.reponse_emprunteur == "Je conteste."


def test_etat_des_lieux_repository_suppression_cascade_avec_reservation(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()
    repository = EtatDesLieuxRepository(db_session)
    repository.add_depart(
        reservation_id=reservation.id,
        etat_general="bon",
        accessoires=[],
    )

    db_session.delete(reservation)
    db_session.flush()

    assert repository.get_by_reservation(reservation.id) == []


@pytest.mark.parametrize(
    "etat_general",
    ["neuf", "bon", "usure_normale", "endommage"],
)
def test_schema_depart_accepte_etat_general_valide(
    etat_general: str,
) -> None:
    schema = EtatDesLieuxDepartCreate(
        etat_general=etat_general,
        accessoires=["chargeur"],
    )

    assert schema.etat_general == etat_general


def test_schema_depart_rejette_etat_general_invalide() -> None:
    with pytest.raises(ValidationError):
        EtatDesLieuxDepartCreate(
            etat_general="moyen",
            accessoires=[],
        )


def test_schema_depart_rejette_observation_trop_longue() -> None:
    with pytest.raises(ValidationError):
        EtatDesLieuxDepartCreate(
            etat_general="bon",
            accessoires=[],
            observations="x" * 501,
        )


def test_schema_retour_non_conforme_rejette_motif_vide() -> None:
    for motif_litige in (None, "", "   "):
        with pytest.raises(ValidationError):
            EtatDesLieuxRetourCreate(
                etat_general="bon",
                accessoires=[],
                conforme=False,
                motif_litige=motif_litige,
            )


def test_schema_retour_rejette_conforme_non_booleen() -> None:
    with pytest.raises(ValidationError):
        EtatDesLieuxRetourCreate(
            etat_general="bon",
            accessoires=[],
            conforme=1,
            motif_litige="Motif",
        )


def test_schema_reponse_litige_rejette_reponse_vide() -> None:
    for reponse in ("", "   "):
        with pytest.raises(ValidationError):
            LitigeReponseCreate(reponse_emprunteur=reponse)


def test_schema_reponse_litige_rejette_reponse_trop_longue() -> None:
    with pytest.raises(ValidationError):
        LitigeReponseCreate(reponse_emprunteur="x" * 501)


def _create_etat_des_lieux_reservation(
    db_session: Session,
    *,
    item_id: int,
    borrower_id: int,
    day: int = 10,
    statut: str = "active",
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


def test_ac_01_1_depart_valide_reservation_active(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    etat = EtatDesLieuxService(db_session).create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(
            etat_general="bon",
            accessoires=["chargeur"],
            observations="En bon état",
        ),
        alice.id,
    )

    assert etat.type_etape == "depart"
    assert etat.etat_general == "bon"
    assert etat.accessoires == ["chargeur"]
    assert reservation.statut == "active"


def test_ac_01_2_depart_reservation_inexistante(
    db_session: Session,
    alice: User,
) -> None:
    with pytest.raises(NotFoundError):
        EtatDesLieuxService(db_session).create_depart(
            999999,
            EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
            alice.id,
        )


def test_ac_01_3_depart_refuse_emprunteur_et_tiers(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    outsider = User(
        email="charlie@test.fr",
        display_name="Charlie",
        password_hash="test-hash",
    )
    db_session.add(outsider)
    db_session.flush()
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    payload = EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[])

    for unauthorized_user_id in (bob.id, outsider.id):
        with pytest.raises(ForbiddenError):
            service.create_depart(reservation.id, payload, unauthorized_user_id)

    assert service.repo.get_by_reservation(reservation.id) == []


@pytest.mark.parametrize("statut", ["annulee", "terminee", "litige"])
def test_ac_01_4_depart_refuse_reservation_inactive(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
    statut: str,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        statut=statut,
    )

    with pytest.raises(ConflictError):
        EtatDesLieuxService(db_session).create_depart(
            reservation.id,
            EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
            alice.id,
        )


def test_ac_01_5_depart_refuse_en_double_sans_modifier_le_premier(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    first = service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(
            etat_general="bon",
            accessoires=["chargeur"],
        ),
        alice.id,
    )

    with pytest.raises(ConflictError):
        service.create_depart(
            reservation.id,
            EtatDesLieuxDepartCreate(
                etat_general="endommage",
                accessoires=[],
            ),
            alice.id,
        )

    stored = service.repo.get_by_reservation_and_type(reservation.id, "depart")
    assert stored is not None
    assert stored.etat_general == first.etat_general == "bon"
    assert stored.accessoires == ["chargeur"]


def test_ac_01_6_depart_refuse_donnees_invalides(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    with pytest.raises(ValidationError):
        EtatDesLieuxDepartCreate(etat_general="moyen", accessoires=[])
    with pytest.raises(ValidationError):
        EtatDesLieuxDepartCreate(
            etat_general="bon",
            accessoires=[],
            observations="x" * 501,
        )

    assert EtatDesLieuxService(db_session).repo.get_by_reservation(reservation.id) == []
    assert reservation.statut == "active"


def test_ac_02_1_retour_conforme_termine_reservation(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=["chargeur"]),
        alice.id,
    )

    retour = service.create_retour(
        reservation.id,
        EtatDesLieuxRetourCreate(
            etat_general="bon",
            accessoires=["chargeur"],
            conforme=True,
        ),
        alice.id,
    )

    assert retour.type_etape == "retour"
    assert retour.conforme is True
    assert reservation.statut == "terminee"


def test_ac_02_2_retour_refuse_sans_depart_et_reservation_reste_active(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    with pytest.raises(ConflictError):
        EtatDesLieuxService(db_session).create_retour(
            reservation.id,
            EtatDesLieuxRetourCreate(
                etat_general="bon",
                accessoires=[],
                conforme=True,
            ),
            alice.id,
        )

    assert reservation.statut == "active"


def test_ac_02_3_retour_refuse_non_proprietaire_ou_second_retour(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    depart = EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[])
    service.create_depart(reservation.id, depart, alice.id)
    retour = EtatDesLieuxRetourCreate(
        etat_general="bon",
        accessoires=[],
        conforme=True,
    )

    with pytest.raises(ForbiddenError):
        service.create_retour(reservation.id, retour, bob.id)

    service.create_retour(reservation.id, retour, alice.id)
    with pytest.raises(ConflictError):
        service.create_retour(reservation.id, retour, alice.id)


def test_ac_03_1_retour_non_conforme_ouvre_litige(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
        alice.id,
    )

    retour = service.create_retour(
        reservation.id,
        EtatDesLieuxRetourCreate(
            etat_general="endommage",
            accessoires=[],
            conforme=False,
            motif_litige="Écran fissuré",
        ),
        alice.id,
    )

    assert retour.conforme is False
    assert retour.motif_litige == "Écran fissuré"
    assert reservation.statut == "litige"


def test_ac_03_2_retour_non_conforme_refuse_sans_motif(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
        alice.id,
    )

    with pytest.raises(ValidationError):
        EtatDesLieuxRetourCreate(
            etat_general="endommage",
            accessoires=[],
            conforme=False,
            motif_litige="",
        )

    assert service.repo.get_by_reservation_and_type(reservation.id, "retour") is None
    assert reservation.statut == "active"


def test_ac_04_1_consulter_constats_reserve_aux_parties(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    outsider = User(
        email="charlie@test.fr",
        display_name="Charlie",
        password_hash="test-hash",
    )
    db_session.add(outsider)
    db_session.flush()
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
        alice.id,
    )

    assert service.get_etats_des_lieux(reservation.id, alice.id).depart is not None
    assert service.get_etats_des_lieux(reservation.id, bob.id).depart is not None
    with pytest.raises(ForbiddenError):
        service.get_etats_des_lieux(reservation.id, outsider.id)


def test_ac_04_2_reponse_litige_valide_emprunteur(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
        alice.id,
    )
    service.create_retour(
        reservation.id,
        EtatDesLieuxRetourCreate(
            etat_general="endommage",
            accessoires=[],
            conforme=False,
            motif_litige="Rayure",
        ),
        alice.id,
    )

    retour = service.add_litige_reponse(
        reservation.id,
        LitigeReponseCreate(reponse_emprunteur="La rayure était déjà présente."),
        bob.id,
    )

    assert retour.type_etape == "retour"
    assert retour.reponse_emprunteur == "La rayure était déjà présente."
    assert reservation.statut == "litige"


def test_ac_04_3_reponse_refusee_mauvais_statut_ou_utilisateur(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    reponse = LitigeReponseCreate(reponse_emprunteur="Je conteste.")

    with pytest.raises(ConflictError):
        service.add_litige_reponse(reservation.id, reponse, bob.id)

    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
        alice.id,
    )
    service.create_retour(
        reservation.id,
        EtatDesLieuxRetourCreate(
            etat_general="endommage",
            accessoires=[],
            conforme=False,
            motif_litige="Dommage",
        ),
        alice.id,
    )
    with pytest.raises(ForbiddenError):
        service.add_litige_reponse(reservation.id, reponse, alice.id)


def test_ac_04_4_reponse_litige_refusee_en_double(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = EtatDesLieuxService(db_session)
    service.create_depart(
        reservation.id,
        EtatDesLieuxDepartCreate(etat_general="bon", accessoires=[]),
        alice.id,
    )
    service.create_retour(
        reservation.id,
        EtatDesLieuxRetourCreate(
            etat_general="endommage",
            accessoires=[],
            conforme=False,
            motif_litige="Dommage",
        ),
        alice.id,
    )
    first = service.add_litige_reponse(
        reservation.id,
        LitigeReponseCreate(reponse_emprunteur="Première réponse."),
        bob.id,
    )

    with pytest.raises(ConflictError):
        service.add_litige_reponse(
            reservation.id,
            LitigeReponseCreate(reponse_emprunteur="Deuxième réponse."),
            bob.id,
        )

    stored = service.repo.get_by_reservation_and_type(reservation.id, "retour")
    assert stored is not None
    assert stored.reponse_emprunteur == first.reponse_emprunteur


def _create_http_reservation(
    client_bob: TestClient,
    item: dict,
    *,
    day: int = 10,
) -> int:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": f"2026-10-{day:02d}",
            "date_fin": f"2026-10-{day + 1:02d}",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _depart_payload(**overrides: object) -> dict[str, object]:
    return {
        "etat_general": "bon",
        "accessoires": ["chargeur"],
        **overrides,
    }


def _retour_payload(**overrides: object) -> dict[str, object]:
    return {
        "etat_general": "bon",
        "accessoires": ["chargeur"],
        "conforme": True,
        **overrides,
    }


def test_ac_01_1_depart_valide_reservation_active_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)

    response = client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )

    assert response.status_code == 201
    assert response.json()["type_etape"] == "depart"
    assert response.json()["etat_general"] == "bon"
    assert "id" not in response.json()
    assert "reservation_id" not in response.json()


def test_ac_01_2_depart_reservation_inexistante_api(
    client_alice: TestClient,
) -> None:
    response = client_alice.post(
        "/reservations/999999/etats-des-lieux/depart",
        json=_depart_payload(),
    )

    assert response.status_code == 404


def test_ac_01_3_depart_refuse_emprunteur_et_tiers_api(
    db_session: Session,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    outsider = User(
        email="charlie@test.fr",
        display_name="Charlie",
        password_hash="test-hash",
    )
    db_session.add(outsider)
    db_session.flush()
    outsider_token, _ = create_access_token(outsider.id)
    with TestClient(app, headers={"Authorization": f"Bearer {outsider_token}"}) as client:
        reservation_id = _create_http_reservation(client_bob, item)

        payload = _depart_payload()
        assert client_bob.post(
            f"/reservations/{reservation_id}/etats-des-lieux/depart",
            json=payload,
        ).status_code == 403
        assert client.post(
            f"/reservations/{reservation_id}/etats-des-lieux/depart",
            json=payload,
        ).status_code == 403
        assert client_alice.post(
            f"/reservations/{reservation_id}/etats-des-lieux/depart",
            json=payload,
        ).status_code == 201


@pytest.mark.parametrize("statut", ["annulee", "terminee", "litige"])
def test_ac_01_4_depart_refuse_reservation_inactive_api(
    db_session: Session,
    alice: User,
    bob: User,
    client_alice: TestClient,
    item: dict,
    statut: str,
) -> None:
    reservation = _create_etat_des_lieux_reservation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        statut=statut,
    )

    response = client_alice.post(
        f"/reservations/{reservation.id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )

    assert response.status_code == 409


def test_ac_01_5_depart_refuse_en_double_sans_modifier_le_premier_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    url = f"/reservations/{reservation_id}/etats-des-lieux/depart"
    first = client_alice.post(url, json=_depart_payload())
    second = client_alice.post(
        url,
        json=_depart_payload(etat_general="endommage", accessoires=[]),
    )

    assert first.status_code == 201
    assert second.status_code == 409
    stored = client_alice.get(
        f"/reservations/{reservation_id}/etats-des-lieux"
    ).json()["depart"]
    assert stored["etat_general"] == "bon"
    assert stored["accessoires"] == ["chargeur"]


def test_ac_01_6_depart_refuse_anonyme_et_donnees_invalides_api(
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    url = f"/reservations/{reservation_id}/etats-des-lieux/depart"

    assert client.post(url, json=_depart_payload()).status_code == 401
    assert client_alice.post(
        url,
        json=_depart_payload(etat_general="moyen"),
    ).status_code == 422
    assert client_alice.post(
        url,
        json=_depart_payload(observations="x" * 501),
    ).status_code == 422


def test_ac_02_1_retour_conforme_termine_reservation_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )

    response = client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/retour",
        json=_retour_payload(),
    )

    assert response.status_code == 201
    assert response.json()["conforme"] is True
    assert client_alice.get(f"/reservations/{reservation_id}").json()["statut"] == "terminee"


def test_ac_02_2_retour_refuse_sans_depart_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)

    response = client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/retour",
        json=_retour_payload(),
    )

    assert response.status_code == 409
    assert client_alice.get(f"/reservations/{reservation_id}").json()["statut"] == "active"


def test_ac_02_3_retour_refuse_non_proprietaire_ou_en_double_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )
    url = f"/reservations/{reservation_id}/etats-des-lieux/retour"

    assert client_bob.post(url, json=_retour_payload()).status_code == 403
    assert client_alice.post(url, json=_retour_payload()).status_code == 201
    assert client_alice.post(url, json=_retour_payload()).status_code == 409


def test_ac_03_1_retour_non_conforme_ouvre_litige_et_bloque_avis_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )
    response = client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/retour",
        json=_retour_payload(
            conforme=False,
            etat_general="endommage",
            motif_litige="Écran fissuré",
        ),
    )

    assert response.status_code == 201
    assert client_bob.get(f"/reservations/{reservation_id}").json()["statut"] == "litige"
    assert client_bob.post(
        f"/reservations/{reservation_id}/avis",
        json={"note": 5},
    ).status_code == 409


def test_ac_03_2_retour_non_conforme_refuse_sans_motif_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )
    url = f"/reservations/{reservation_id}/etats-des-lieux/retour"

    for payload in (
        _retour_payload(conforme=False, motif_litige=""),
        _retour_payload(conforme=False),
    ):
        assert client_alice.post(url, json=payload).status_code == 422

    assert client_alice.get(f"/reservations/{reservation_id}").json()["statut"] == "active"


def test_ac_04_1_consulter_constats_reserve_aux_parties_api(
    db_session: Session,
    client: TestClient,
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    outsider = User(
        email="charlie@test.fr",
        display_name="Charlie",
        password_hash="test-hash",
    )
    db_session.add(outsider)
    db_session.flush()
    outsider_token, _ = create_access_token(outsider.id)
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )

    assert client_alice.get(
        f"/reservations/{reservation_id}/etats-des-lieux"
    ).status_code == 200
    assert client_bob.get(
        f"/reservations/{reservation_id}/etats-des-lieux"
    ).status_code == 200
    assert client.get(
        f"/reservations/{reservation_id}/etats-des-lieux"
    ).status_code == 401
    with TestClient(app, headers={"Authorization": f"Bearer {outsider_token}"}) as client:
        assert client.get(
            f"/reservations/{reservation_id}/etats-des-lieux"
        ).status_code == 403


def test_ac_04_2_reponse_litige_valide_emprunteur_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/retour",
        json=_retour_payload(
            conforme=False,
            etat_general="endommage",
            motif_litige="Dommage",
        ),
    )

    response = client_bob.post(
        f"/reservations/{reservation_id}/litige/reponse",
        json={"reponse_emprunteur": "Je conteste."},
    )

    assert response.status_code == 201
    assert response.json()["reponse_emprunteur"] == "Je conteste."


def test_ac_04_3_reponse_refusee_mauvais_statut_ou_utilisateur_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    url = f"/reservations/{reservation_id}/litige/reponse"
    payload = {"reponse_emprunteur": "Je conteste."}

    assert client_bob.post(url, json=payload).status_code == 409
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/retour",
        json=_retour_payload(
            conforme=False,
            motif_litige="Dommage",
        ),
    )
    assert client_alice.post(url, json=payload).status_code == 403


def test_ac_04_4_reponse_litige_refusee_en_double_api(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/depart",
        json=_depart_payload(),
    )
    client_alice.post(
        f"/reservations/{reservation_id}/etats-des-lieux/retour",
        json=_retour_payload(
            conforme=False,
            motif_litige="Dommage",
        ),
    )
    url = f"/reservations/{reservation_id}/litige/reponse"
    first = client_bob.post(url, json={"reponse_emprunteur": "Première réponse."})
    second = client_bob.post(url, json={"reponse_emprunteur": "Deuxième réponse."})

    assert first.status_code == 201
    assert second.status_code == 409
    details = client_bob.get(
        f"/reservations/{reservation_id}/etats-des-lieux"
    ).json()
    assert details["retour"]["reponse_emprunteur"] == "Première réponse."

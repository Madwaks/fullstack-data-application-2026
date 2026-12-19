from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import create_access_token, hash_password
from app.models.alerte_disponibilite import AlerteDisponibilite
from app.models.favori import Favori
from app.models.item import Item
from app.models.user import User
from app.main import app
from app.repositories.passation import PassationRepository
from app.services.alerte import AlerteService
from app.services.favori import FavoriService

MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "f31a9c2e7b40_create_favoris_alertes.py"
)


def test_favoris_alertes_migration_cree_tables_et_contraintes(
    db_session: Session,
) -> None:
    spec = spec_from_file_location("favoris_alertes_migration", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)

    connection = db_session.connection()
    assert migration.down_revision == ("8cdccf97b8ed", "511b940c79e6")
    connection.exec_driver_sql("DROP TABLE alertes_disponibilite")
    connection.exec_driver_sql("DROP TABLE favoris")

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    inspector = inspect(connection)
    assert {"favoris", "alertes_disponibilite"} <= set(inspector.get_table_names())

    favorite_primary_key = inspector.get_pk_constraint("favoris")
    assert favorite_primary_key["constrained_columns"] == ["id"]
    assert favorite_primary_key["name"] == "pk_favoris"
    alert_primary_key = inspector.get_pk_constraint("alertes_disponibilite")
    assert alert_primary_key["constrained_columns"] == ["id"]
    assert alert_primary_key["name"] == "pk_alertes_disponibilite"

    unique_constraints = inspector.get_unique_constraints("favoris")
    assert any(
        constraint["name"] == "uq_favoris_user_id_item_id"
        and constraint["column_names"] == ["user_id", "item_id"]
        for constraint in unique_constraints
    )

    favorite_foreign_keys = inspector.get_foreign_keys("favoris")
    assert any(
        constraint["name"] == "fk_favoris_user_id_users"
        and constraint["constrained_columns"] == ["user_id"]
        and constraint["referred_table"] == "users"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in favorite_foreign_keys
    )
    assert any(
        constraint["name"] == "fk_favoris_item_id_items"
        and constraint["constrained_columns"] == ["item_id"]
        and constraint["referred_table"] == "items"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in favorite_foreign_keys
    )

    alert_foreign_keys = inspector.get_foreign_keys("alertes_disponibilite")
    assert any(
        constraint["name"] == "fk_alertes_disponibilite_favori_id_favoris"
        and constraint["constrained_columns"] == ["favori_id"]
        and constraint["referred_table"] == "favoris"
        and constraint["options"].get("ondelete") == "CASCADE"
        for constraint in alert_foreign_keys
    )

    with Operations.context(MigrationContext.configure(connection)):
        migration.downgrade()

    assert not {
        "favoris",
        "alertes_disponibilite",
    } & set(inspect(connection).get_table_names())

    with Operations.context(MigrationContext.configure(connection)):
        migration.upgrade()

    assert {"favoris", "alertes_disponibilite"} <= set(
        inspect(connection).get_table_names()
    )


def test_favori_contrainte_unique_utilisateur_objet(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    favori = Favori(user_id=bob.id, item_id=item["id"])
    db_session.add(favori)
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(Favori(user_id=bob.id, item_id=item["id"]))
            db_session.flush()

    assert db_session.scalar(
        select(Favori).where(
            Favori.user_id == bob.id,
            Favori.item_id == item["id"],
        )
    ) == favori


def test_alerte_supprimee_en_cascade_avec_favori(
    db_session: Session,
    bob: User,
    item: dict,
) -> None:
    favori = Favori(user_id=bob.id, item_id=item["id"], alerte_active=True)
    db_session.add(favori)
    db_session.flush()

    alerte = AlerteDisponibilite(favori_id=favori.id)
    db_session.add(alerte)
    db_session.flush()

    db_session.execute(delete(Favori).where(Favori.id == favori.id))

    assert db_session.scalar(
        select(AlerteDisponibilite.id).where(
            AlerteDisponibilite.id == alerte.id
        )
    ) is None


def test_favori_service_ajoute_liste_et_retire(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    service = FavoriService(db_session)

    favori = service.add_favori(item["id"], user_id=bob.id)

    assert favori.user_id == bob.id
    assert favori.item_id == item["id"]
    assert service.list_favoris(bob.id) == [favori]
    assert service.list_favoris(alice.id) == []

    service.remove_favori(item["id"], user_id=bob.id)

    assert service.list_favoris(bob.id) == []


def test_favori_service_refuse_objet_absent_propre_doublon_et_absent(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    service = FavoriService(db_session)

    with pytest.raises(NotFoundError):
        service.add_favori(999999, user_id=bob.id)
    with pytest.raises(ForbiddenError):
        service.add_favori(item["id"], user_id=alice.id)

    favori = service.add_favori(item["id"], user_id=bob.id)
    with pytest.raises(ConflictError):
        service.add_favori(item["id"], user_id=bob.id)
    with pytest.raises(NotFoundError):
        service.remove_favori(item["id"], user_id=alice.id)
    with pytest.raises(NotFoundError):
        service.remove_favori(999999, user_id=bob.id)

    assert service.list_favoris(bob.id) == [favori]


def test_favori_service_convertit_violation_unique_concurrente_en_conflit(
    db_session: Session,
    bob: User,
    item: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    favori = Favori(user_id=bob.id, item_id=item["id"])
    db_session.add(favori)
    db_session.flush()

    service = FavoriService(db_session)
    monkeypatch.setattr(
        service.repo,
        "get_by_user_and_item",
        lambda _user_id, _item_id: None,
    )

    with pytest.raises(ConflictError):
        service.add_favori(item["id"], user_id=bob.id)

    assert service.list_favoris(bob.id) == [favori]


def test_favori_service_alerte_requiert_un_favori_et_change_etat(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    service = FavoriService(db_session)

    with pytest.raises(NotFoundError):
        service.set_alert_active(item["id"], user_id=bob.id, active=True)
    with pytest.raises(NotFoundError):
        service.set_alert_active(999999, user_id=bob.id, active=True)
    with pytest.raises(ForbiddenError):
        service.set_alert_active(item["id"], user_id=alice.id, active=True)

    favori = service.add_favori(item["id"], user_id=bob.id)
    assert service.set_alert_active(
        item["id"],
        user_id=bob.id,
        active=True,
    ).alerte_active
    assert not service.set_alert_active(
        item["id"],
        user_id=bob.id,
        active=False,
    ).alerte_active
    assert favori.alerte_active is False


def test_alerte_service_isole_liste_et_acquittement_par_utilisateur(
    db_session: Session,
    alice: User,
    bob: User,
    item: dict,
) -> None:
    other_item = Item(
        owner_id=bob.id,
        titre="Objet de Bob",
        tarif_jour=10,
        disponible=True,
    )
    db_session.add(other_item)
    db_session.flush()

    favori_bob = Favori(user_id=bob.id, item_id=item["id"])
    favori_alice = Favori(user_id=alice.id, item_id=other_item.id)
    db_session.add_all([favori_bob, favori_alice])
    db_session.flush()

    alerte_bob = AlerteDisponibilite(favori_id=favori_bob.id)
    alerte_alice = AlerteDisponibilite(favori_id=favori_alice.id)
    db_session.add_all([alerte_bob, alerte_alice])
    db_session.flush()

    service = AlerteService(db_session)

    assert service.list_alertes(bob.id) == [alerte_bob]
    assert service.list_alertes(alice.id) == [alerte_alice]
    assert service.mark_as_read(alerte_bob.id, bob.id).lue
    assert service.mark_as_read(alerte_bob.id, bob.id).lue

    with pytest.raises(NotFoundError):
        service.mark_as_read(alerte_alice.id, bob.id)
    with pytest.raises(NotFoundError):
        service.mark_as_read(999999, bob.id)
    assert not alerte_alice.lue


def _create_alerte(
    db_session: Session,
    *,
    user_id: int,
    item_id: int,
) -> AlerteDisponibilite:
    favori = Favori(user_id=user_id, item_id=item_id)
    db_session.add(favori)
    db_session.flush()

    alerte = AlerteDisponibilite(favori_id=favori.id)
    db_session.add(alerte)
    db_session.flush()
    return alerte


def _create_reservation(
    client_bob: TestClient,
    item_id: int,
    date_debut: str,
    date_fin: str,
) -> int:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item_id,
            "date_debut": date_debut,
            "date_fin": date_fin,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_ac_01_1_ajouter_favori_objet_autrui_api(
    client_bob,
    item: dict,
) -> None:
    added = client_bob.post(f"/items/{item['id']}/favoris")

    assert added.status_code == 201
    assert added.json()["item"]["id"] == item["id"]
    assert added.json()["alerte_active"] is False

    listed = client_bob.get("/favoris")
    assert listed.status_code == 200
    assert [entry["item"]["id"] for entry in listed.json()] == [item["id"]]


def test_ac_01_2_retirer_favori_api(
    client_bob,
    item: dict,
) -> None:
    assert client_bob.post(f"/items/{item['id']}/favoris").status_code == 201

    removed = client_bob.delete(f"/items/{item['id']}/favoris")

    assert removed.status_code == 204
    assert client_bob.get("/favoris").json() == []


def test_ac_01_3_refuser_favoris_anonyme_api(
    client: TestClient,
    item: dict,
) -> None:
    assert client.get("/favoris").status_code == 401
    assert client.post(f"/items/{item['id']}/favoris").status_code == 401


def test_ac_01_4_refuser_objet_absent_propre_ou_doublon(
    client_alice,
    client_bob,
    item: dict,
) -> None:
    assert client_bob.post("/items/999999/favoris").status_code == 404
    assert client_alice.post(f"/items/{item['id']}/favoris").status_code == 403

    assert client_bob.post(f"/items/{item['id']}/favoris").status_code == 201
    duplicate = client_bob.post(f"/items/{item['id']}/favoris")

    assert duplicate.status_code == 409
    assert len(client_bob.get("/favoris").json()) == 1


def test_ac_01_5_isoler_favoris_et_refuser_suppression_autrui(
    client_alice,
    client_bob,
    item: dict,
) -> None:
    assert client_bob.post(f"/items/{item['id']}/favoris").status_code == 201

    assert client_alice.get("/favoris").json() == []
    assert client_alice.delete(f"/items/{item['id']}/favoris").status_code == 404
    assert [entry["item"]["id"] for entry in client_bob.get("/favoris").json()] == [
        item["id"]
    ]


def test_ac_02_1_activer_alerte_sur_favori(
    client_bob,
    item: dict,
) -> None:
    assert client_bob.post(f"/items/{item['id']}/favoris").status_code == 201

    activated = client_bob.put(
        f"/items/{item['id']}/favoris/alerte",
        json={"active": True},
    )

    assert activated.status_code == 200
    assert activated.json()["alerte_active"] is True
    assert client_bob.get("/favoris").json()[0]["alerte_active"] is True


def test_ac_02_3_refuser_alerte_sans_favori_objet_absent_ou_propre(
    client_alice,
    client_bob,
    item: dict,
) -> None:
    assert (
        client_bob.put(
            f"/items/{item['id']}/favoris/alerte",
            json={"active": True},
        ).status_code
        == 404
    )
    assert (
        client_bob.put(
            "/items/999999/favoris/alerte",
            json={"active": True},
        ).status_code
        == 404
    )
    assert (
        client_alice.put(
            f"/items/{item['id']}/favoris/alerte",
            json={"active": True},
        ).status_code
        == 403
    )


def test_ac_02_4_refuser_gestion_alerte_anonyme_ou_autrui(
    db_session: Session,
    client: TestClient,
    client_bob,
    bob: User,
    item: dict,
) -> None:
    assert client_bob.post(f"/items/{item['id']}/favoris").status_code == 201
    assert client_bob.put(
        f"/items/{item['id']}/favoris/alerte",
        json={"active": True},
    ).status_code == 200

    anonymous_update = client.put(
        f"/items/{item['id']}/favoris/alerte",
        json={"active": False},
    )
    assert anonymous_update.status_code == 401

    charlie = User(
        email="charlie@test.fr",
        display_name="Charlie",
        password_hash=hash_password("motdepasse-charlie"),
    )
    db_session.add(charlie)
    db_session.flush()
    token, _ = create_access_token(charlie.id)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as client_charlie:
        foreign_update = client_charlie.put(
            f"/items/{item['id']}/favoris/alerte",
            json={"active": False},
        )

    assert foreign_update.status_code == 404
    assert FavoriService(db_session).list_favoris(bob.id)[0].alerte_active is True


def test_ac_03_3_marquer_alerte_lue_idempotent_api(
    db_session: Session,
    client_bob,
    bob: User,
    item: dict,
) -> None:
    alerte = _create_alerte(db_session, user_id=bob.id, item_id=item["id"])

    marked_read = client_bob.patch(f"/alertes/{alerte.id}/lue")
    repeated = client_bob.patch(f"/alertes/{alerte.id}/lue")

    assert marked_read.status_code == 200
    assert marked_read.json()["lue"] is True
    assert marked_read.json()["item"]["id"] == item["id"]
    assert repeated.status_code == 200
    assert repeated.json()["lue"] is True
    assert client_bob.get("/alertes").json()[0]["lue"] is True


def test_ac_03_4_refuser_acces_alerte_anonyme_autrui_ou_absente(
    db_session: Session,
    client: TestClient,
    client_alice,
    client_bob,
    bob: User,
    item: dict,
) -> None:
    alerte = _create_alerte(db_session, user_id=bob.id, item_id=item["id"])

    assert client.get("/alertes").status_code == 401
    assert client.patch(f"/alertes/{alerte.id}/lue").status_code == 401
    assert client_alice.patch(f"/alertes/{alerte.id}/lue").status_code == 404
    assert client_bob.patch("/alertes/999999/lue").status_code == 404
    assert client_bob.get("/alertes").json()[0]["lue"] is False


def test_ac_02_2_desactiver_alerte_empeche_notification(
    client_bob,
    item: dict,
) -> None:
    item_id = item["id"]
    assert client_bob.post(f"/items/{item_id}/favoris").status_code == 201
    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": True},
    ).status_code == 200
    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": False},
    ).status_code == 200

    reservation_id = _create_reservation(
        client_bob,
        item_id,
        "2027-01-10",
        "2027-01-12",
    )
    assert (
        client_bob.post(f"/reservations/{reservation_id}/annuler").status_code
        == 200
    )

    assert client_bob.get("/alertes").json() == []


def test_ac_03_1_alerter_apres_annulation_reservation_active(
    client_alice,
    client_bob,
    item: dict,
) -> None:
    item_id = item["id"]
    assert client_bob.post(f"/items/{item_id}/favoris").status_code == 201
    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": True},
    ).status_code == 200
    reservation_id = _create_reservation(
        client_bob,
        item_id,
        "2027-01-10",
        "2027-01-12",
    )

    unavailable = client_alice.patch(
        f"/items/{item_id}",
        json={"disponible": False},
    )
    assert unavailable.status_code == 200
    assert unavailable.json()["disponible"] is False

    cancelled = client_bob.post(f"/reservations/{reservation_id}/annuler")

    assert cancelled.status_code == 200
    alertes = client_bob.get("/alertes").json()
    assert len(alertes) == 1
    assert alertes[0]["item"]["id"] == item_id
    assert alertes[0]["lue"] is False
    assert client_bob.get("/favoris").json()[0]["alerte_active"] is False


def test_ac_03_1_alerter_apres_restitution_validee(
    db_session: Session,
    client_alice,
    client_bob,
    item: dict,
) -> None:
    item_id = item["id"]
    assert client_bob.post(f"/items/{item_id}/favoris").status_code == 201
    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": True},
    ).status_code == 200
    reservation_id = _create_reservation(
        client_bob,
        item_id,
        "2027-01-10",
        "2027-01-12",
    )
    passation = PassationRepository(db_session).get_by_reservation(reservation_id)
    assert passation is not None

    retrait = client_alice.post(
        f"/reservations/{reservation_id}/passation/retrait",
        json={"code": passation.code_retrait},
    )
    restitution = client_bob.post(
        f"/reservations/{reservation_id}/passation/restitution",
        json={"code": passation.code_restitution},
    )

    assert retrait.status_code == 200
    assert restitution.status_code == 200
    alertes = client_bob.get("/alertes").json()
    assert len(alertes) == 1
    assert alertes[0]["item"]["id"] == item_id
    assert alertes[0]["lue"] is False
    assert client_bob.get("/favoris").json()[0]["alerte_active"] is False


def test_ac_03_1_alerter_apres_retour_disponibilite_proprietaire(
    client_alice,
    client_bob,
    item: dict,
) -> None:
    item_id = item["id"]
    assert client_alice.patch(
        f"/items/{item_id}",
        json={"disponible": False},
    ).status_code == 200
    assert client_bob.post(f"/items/{item_id}/favoris").status_code == 201
    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": True},
    ).status_code == 200

    available = client_alice.patch(
        f"/items/{item_id}",
        json={"disponible": True},
    )

    assert available.status_code == 200
    assert available.json()["disponible"] is True
    alertes = client_bob.get("/alertes").json()
    assert len(alertes) == 1
    assert alertes[0]["item"]["id"] == item_id
    assert alertes[0]["lue"] is False


def test_ac_03_2_une_alerte_par_activation_puis_reactivation(
    client_bob,
    item: dict,
) -> None:
    item_id = item["id"]
    assert client_bob.post(f"/items/{item_id}/favoris").status_code == 201
    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": True},
    ).status_code == 200

    first_reservation = _create_reservation(
        client_bob,
        item_id,
        "2027-01-10",
        "2027-01-12",
    )
    second_reservation = _create_reservation(
        client_bob,
        item_id,
        "2027-01-15",
        "2027-01-17",
    )
    third_reservation = _create_reservation(
        client_bob,
        item_id,
        "2027-01-20",
        "2027-01-22",
    )

    assert (
        client_bob.post(
            f"/reservations/{first_reservation}/annuler"
        ).status_code
        == 200
    )
    assert len(client_bob.get("/alertes").json()) == 1
    assert (
        client_bob.post(
            f"/reservations/{second_reservation}/annuler"
        ).status_code
        == 200
    )
    assert len(client_bob.get("/alertes").json()) == 1

    assert client_bob.put(
        f"/items/{item_id}/favoris/alerte",
        json={"active": True},
    ).status_code == 200
    assert (
        client_bob.post(
            f"/reservations/{third_reservation}/annuler"
        ).status_code
        == 200
    )

    alertes = client_bob.get("/alertes").json()
    assert len(alertes) == 2
    assert all(alerte["lue"] is False for alerte in alertes)

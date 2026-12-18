from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidPassationCodeError,
    LockedError,
    NotFoundError,
)
from app.models.passation import PassationPin
from app.models.reservation import Reservation
from app.repositories.passation import PassationRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.reservation import ReservationCreate
from app.services.passation import PassationService


def _create_http_reservation(client_bob: TestClient, item: dict) -> int:
    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _create_reservation_with_passation(
    db_session: Session,
    *,
    item_id: int,
    borrower_id: int,
    statut: str = "active",
) -> tuple[Reservation, PassationPin]:
    reservation = ReservationRepository(db_session).add(
        ReservationCreate(
            item_id=item_id,
            date_debut=date(2026, 10, 10),
            date_fin=date(2026, 10, 12),
        ),
        borrower_id=borrower_id,
    )
    reservation.statut = statut
    db_session.flush()
    passation = PassationRepository(db_session).get_by_reservation(reservation.id)
    assert passation is not None
    return reservation, passation


def test_ac_mvp_passations_generation_codes_distincts(
    client_bob,
    db_session,
    item: dict,
    monkeypatch,
) -> None:
    generated_values = iter((123, 123, 7))
    monkeypatch.setattr(
        "app.repositories.passation.secrets.randbelow",
        lambda _: next(generated_values),
    )

    response = client_bob.post(
        "/reservations",
        json={
            "item_id": item["id"],
            "date_debut": "2026-10-10",
            "date_fin": "2026-10-12",
        },
    )
    assert response.status_code == 201

    passation = PassationRepository(db_session).get_by_reservation(
        response.json()["id"]
    )
    assert passation is not None
    assert passation.code_retrait == "000123"
    assert passation.code_restitution == "000007"
    assert len(passation.code_retrait) == len(passation.code_restitution) == 6
    assert passation.code_retrait != passation.code_restitution


def test_ac_mvp_passations_transaction_for_update(db_session, monkeypatch) -> None:
    repository = PassationRepository(db_session)
    statements = []

    def capture_scalar(statement):
        statements.append(statement)
        return None

    monkeypatch.setattr(db_session, "scalar", capture_scalar)
    assert repository.get_for_update(42) is None

    compiled = statements[0].compile(dialect=postgresql.dialect())
    assert "FOR UPDATE" in str(compiled)
    assert compiled.params["reservation_id_1"] == 42


def test_ac_mvp_reservation_existante_creation_paresseuse_passation(
    db_session,
    item: dict,
    bob,
) -> None:
    reservation = Reservation(
        item_id=item["id"],
        borrower_id=bob.id,
        date_debut=date(2026, 10, 10),
        date_fin=date(2026, 10, 12),
    )
    db_session.add(reservation)
    db_session.flush()

    repository = PassationRepository(db_session)
    passation = repository.get_or_create_for_reservation(reservation.id)
    assert passation is not None
    assert passation.reservation_id == reservation.id
    assert len(passation.code_retrait) == len(passation.code_restitution) == 6
    assert passation.code_retrait != passation.code_restitution

    retrieved_again = repository.get_or_create_for_reservation(reservation.id)
    assert retrieved_again is not None
    assert retrieved_again.id == passation.id
    assert repository.get_or_create_for_reservation(999_999) is None


def test_ac_01_1_consulter_passation_emprunteur_sans_restitution(
    db_session: Session,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    read = PassationService(db_session).get_passation(reservation.id, bob.id)
    payload = read.model_dump(exclude_none=True)

    assert payload["code_retrait"] == passation.code_retrait
    assert "code_restitution" not in payload


def test_ac_01_2_consulter_passation_proprietaire_sans_retrait(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    read = PassationService(db_session).get_passation(reservation.id, alice.id)
    payload = read.model_dump(exclude_none=True)

    assert payload["code_restitution"] == passation.code_restitution
    assert "code_retrait" not in payload


def test_ac_01_3_consulter_passation_anonyme_tiers_inexistante(
    db_session: Session,
    bob,
    item: dict,
) -> None:
    service = PassationService(db_session)
    reservation, _ = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    with pytest.raises(ForbiddenError):
        service.get_passation(reservation.id, 999_999)
    with pytest.raises(NotFoundError):
        service.get_passation(999_999, bob.id)


def test_ac_02_1_valider_retrait_exact_passe_active(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    read = PassationService(db_session).validate_retrait(
        reservation.id,
        alice.id,
        passation.code_retrait,
    )

    assert read.retrait_valide_at is not None
    assert reservation.statut == "active"
    assert read.code_restitution == passation.code_restitution
    assert read.code_retrait is None


def test_ac_02_2_valider_retrait_interdit_non_proprietaire(
    db_session: Session,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )

    with pytest.raises(ForbiddenError):
        PassationService(db_session).validate_retrait(
            reservation.id,
            bob.id,
            passation.code_retrait,
        )


def test_ac_02_3_valider_retrait_code_errone_incremente_1_ou_2(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, _ = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = PassationService(db_session)
    repository = PassationRepository(db_session)

    for expected_attempts in (1, 2):
        with pytest.raises(InvalidPassationCodeError):
            service.validate_retrait(reservation.id, alice.id, "999999")

        passation = repository.get_by_reservation(reservation.id)
        assert passation is not None
        assert passation.tentatives_retrait == expected_attempts


def test_ac_02_4_verrouiller_retrait_apres_troisieme_echec(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = PassationService(db_session)

    for _ in range(2):
        with pytest.raises(InvalidPassationCodeError):
            service.validate_retrait(reservation.id, alice.id, "999999")
    with pytest.raises(LockedError):
        service.validate_retrait(reservation.id, alice.id, "999999")

    stored = PassationRepository(db_session).get_by_reservation(reservation.id)
    assert stored is not None
    assert stored.tentatives_retrait == 3
    with pytest.raises(LockedError):
        service.validate_retrait(
            reservation.id,
            alice.id,
            passation.code_retrait,
        )


def test_ac_03_1_valider_restitution_exacte_terminee(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = PassationService(db_session)
    service.validate_retrait(reservation.id, alice.id, passation.code_retrait)

    read = service.validate_restitution(
        reservation.id,
        bob.id,
        passation.code_restitution,
    )

    assert read.restitution_valide_at is not None
    assert reservation.statut == "terminee"


def test_ac_03_2_valider_restitution_interdit_non_emprunteur(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = PassationService(db_session)
    service.validate_retrait(reservation.id, alice.id, passation.code_retrait)

    with pytest.raises(ForbiddenError):
        service.validate_restitution(
            reservation.id,
            alice.id,
            passation.code_restitution,
        )


def test_ac_03_3_refuser_restitution_hors_statut_active(
    db_session: Session,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
        statut="terminee",
    )

    with pytest.raises(ConflictError):
        PassationService(db_session).validate_restitution(
            reservation.id,
            bob.id,
            passation.code_restitution,
        )


def test_ac_03_4_verrouiller_restitution_apres_troisieme_echec(
    db_session: Session,
    alice,
    bob,
    item: dict,
) -> None:
    reservation, passation = _create_reservation_with_passation(
        db_session,
        item_id=item["id"],
        borrower_id=bob.id,
    )
    service = PassationService(db_session)
    service.validate_retrait(reservation.id, alice.id, passation.code_retrait)

    for _ in range(2):
        with pytest.raises(InvalidPassationCodeError):
            service.validate_restitution(reservation.id, bob.id, "999999")
    with pytest.raises(LockedError):
        service.validate_restitution(reservation.id, bob.id, "999999")

    stored = PassationRepository(db_session).get_by_reservation(reservation.id)
    assert stored is not None
    assert stored.tentatives_restitution == 3
    with pytest.raises(LockedError):
        service.validate_restitution(
            reservation.id,
            bob.id,
            passation.code_restitution,
        )
    assert reservation.statut == "active"
    assert stored.restitution_valide_at is None


def test_ac_01_1_api_emprunteur_absence_du_code_restitution(
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)

    response = client_bob.get(f"/reservations/{reservation_id}/passation")

    assert response.status_code == 200
    assert len(response.json()["code_retrait"]) == 6
    assert "code_restitution" not in response.json()


def test_ac_01_2_api_preteur_absence_du_code_retrait(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)

    response = client_alice.get(f"/reservations/{reservation_id}/passation")

    assert response.status_code == 200
    assert len(response.json()["code_restitution"]) == 6
    assert "code_retrait" not in response.json()


def test_ac_api_passation_refuse_les_sans_authentification(
    client: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)

    get_response = client.get(f"/reservations/{reservation_id}/passation")
    retrait_response = client.post(
        f"/reservations/{reservation_id}/passation/retrait",
        json={"code": "123456"},
    )
    restitution_response = client.post(
        f"/reservations/{reservation_id}/passation/restitution",
        json={"code": "123456"},
    )

    assert get_response.status_code == 401
    assert retrait_response.status_code == 401
    assert restitution_response.status_code == 401


def test_ac_api_passation_validation_retourne_200_et_masque_le_code_adverse(
    client_alice: TestClient,
    client_bob: TestClient,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)
    borrower_passation = client_bob.get(
        f"/reservations/{reservation_id}/passation"
    ).json()
    owner_passation = client_alice.get(
        f"/reservations/{reservation_id}/passation"
    ).json()

    retrait_response = client_alice.post(
        f"/reservations/{reservation_id}/passation/retrait",
        json={"code": borrower_passation["code_retrait"]},
    )
    assert retrait_response.status_code == 200
    assert "code_retrait" not in retrait_response.json()
    assert "code_restitution" in retrait_response.json()

    restitution_response = client_bob.post(
        f"/reservations/{reservation_id}/passation/restitution",
        json={"code": owner_passation["code_restitution"]},
    )
    assert restitution_response.status_code == 200
    assert "code_restitution" not in restitution_response.json()
    assert "code_retrait" in restitution_response.json()


def test_ac_api_passation_code_invalide_renvoie_400_et_verrouille_423(
    client_alice: TestClient,
    client_bob: TestClient,
    db_session: Session,
    item: dict,
) -> None:
    reservation_id = _create_http_reservation(client_bob, item)

    for expected_status in (400, 400, 423):
        response = client_alice.post(
            f"/reservations/{reservation_id}/passation/retrait",
            json={"code": "999999"},
        )
        assert response.status_code == expected_status

    passation = PassationRepository(db_session).get_by_reservation(reservation_id)
    assert passation is not None
    assert passation.tentatives_retrait == 3

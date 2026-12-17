from datetime import date

from sqlalchemy.dialects import postgresql

from app.models.reservation import Reservation
from app.repositories.passation import PassationRepository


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

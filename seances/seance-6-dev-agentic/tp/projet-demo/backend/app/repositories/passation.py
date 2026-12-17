import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.passation import PassationPin
from app.models.reservation import Reservation


def generate_passation_codes() -> tuple[str, str]:
    code_retrait = f"{secrets.randbelow(1_000_000):06d}"
    code_restitution = f"{secrets.randbelow(1_000_000):06d}"
    while code_restitution == code_retrait:
        code_restitution = f"{secrets.randbelow(1_000_000):06d}"
    return code_retrait, code_restitution


class PassationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_reservation(self, reservation_id: int) -> PassationPin | None:
        stmt = select(PassationPin).where(
            PassationPin.reservation_id == reservation_id
        )
        return self.db.scalar(stmt)

    def get_for_update(self, reservation_id: int) -> PassationPin | None:
        stmt = (
            select(PassationPin)
            .where(PassationPin.reservation_id == reservation_id)
            .with_for_update()
        )
        return self.db.scalar(stmt)

    def create_for_reservation(self, reservation_id: int) -> PassationPin:
        code_retrait, code_restitution = generate_passation_codes()
        passation = PassationPin(
            reservation_id=reservation_id,
            code_retrait=code_retrait,
            code_restitution=code_restitution,
        )
        self.db.add(passation)
        self.db.flush()
        self.db.refresh(passation)
        return passation

    def get_or_create_for_reservation(
        self, reservation_id: int
    ) -> PassationPin | None:
        reservation_stmt = (
            select(Reservation)
            .where(Reservation.id == reservation_id)
            .with_for_update()
        )
        reservation = self.db.scalar(reservation_stmt)
        if reservation is None:
            return None

        passation = self.get_by_reservation(reservation_id)
        if passation is not None:
            return passation
        return self.create_for_reservation(reservation_id)

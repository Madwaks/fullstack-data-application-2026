from datetime import date

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models.reservation import Reservation
from app.repositories.passation import PassationRepository
from app.schemas.reservation import ReservationCreate


class ReservationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, reservation_id: int) -> Reservation | None:
        return self.db.get(Reservation, reservation_id)

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        item_id: int | None = None,
        borrower_id: int | None = None,
    ) -> list[Reservation]:
        stmt = select(Reservation)
        if item_id is not None:
            stmt = stmt.where(Reservation.item_id == item_id)
        if borrower_id is not None:
            stmt = stmt.where(Reservation.borrower_id == borrower_id)
        stmt = stmt.order_by(Reservation.date_debut.asc()).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def has_overlap(self, item_id: int, date_debut: date, date_fin: date) -> bool:
        stmt = select(Reservation.id).where(
            and_(
                Reservation.item_id == item_id,
                Reservation.statut != "annulee",
                Reservation.date_debut < date_fin,
                Reservation.date_fin > date_debut,
            )
        )
        return self.db.scalar(stmt) is not None

    def has_active_overlap(
        self,
        item_id: int,
        date_debut: date,
        date_fin: date,
        *,
        exclude_reservation_id: int | None = None,
    ) -> bool:
        conditions = [
            Reservation.item_id == item_id,
            Reservation.statut == "active",
            Reservation.date_debut < date_fin,
            Reservation.date_fin > date_debut,
        ]
        if exclude_reservation_id is not None:
            conditions.append(Reservation.id != exclude_reservation_id)

        stmt = select(Reservation.id).where(and_(*conditions))
        return self.db.scalar(stmt) is not None

    def add(self, data: ReservationCreate, borrower_id: int) -> Reservation:
        reservation = Reservation(**data.model_dump(), borrower_id=borrower_id)
        self.db.add(reservation)
        self.db.flush()
        PassationRepository(self.db).create_for_reservation(reservation.id)
        self.db.refresh(reservation)
        return reservation

    def cancel(self, reservation: Reservation) -> Reservation:
        reservation.statut = "annulee"
        self.db.flush()
        self.db.refresh(reservation)
        return reservation
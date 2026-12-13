from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.avis import Avis
from app.models.reservation import Reservation


class AvisRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_reservation(self, reservation_id: int) -> Avis | None:
        stmt = select(Avis).where(Avis.reservation_id == reservation_id)
        return self.db.scalar(stmt)

    def add(
        self,
        *,
        reservation_id: int,
        note: int,
        commentaire: str | None = None,
    ) -> Avis:
        avis = Avis(
            reservation_id=reservation_id,
            note=note,
            commentaire=commentaire,
        )
        self.db.add(avis)
        self.db.flush()
        self.db.refresh(avis)
        return avis

    def list_by_item(self, item_id: int) -> list[Avis]:
        stmt = (
            select(Avis)
            .join(Avis.reservation)
            .options(joinedload(Avis.reservation).joinedload(Reservation.borrower))
            .where(Reservation.item_id == item_id)
            .order_by(Avis.created_at.desc(), Avis.id.desc())
        )
        return list(self.db.scalars(stmt).all())

    def aggregate_by_item(self, item_id: int) -> tuple[int, float | None]:
        stmt = (
            select(func.count(Avis.id), func.avg(Avis.note))
            .join(Avis.reservation)
            .where(Reservation.item_id == item_id)
        )
        count, average = self.db.execute(stmt).one()
        return int(count), float(average) if average is not None else None

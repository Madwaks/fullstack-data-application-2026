from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Avis, Item, Reservation


class AvisRepository:
    def __init__(self, db: Session):
        self.db = db

    def add_once(self, reservation_id: int, note: int, commentaire: str | None) -> Avis | None:
        statement = (
            insert(Avis)
            .values(reservation_id=reservation_id, note=note, commentaire=commentaire)
            .on_conflict_do_nothing(constraint="uq_avis_reservation")
            .returning(Avis)
        )
        return self.db.scalar(statement)

    def lender_rating(self, owner_id: int):
        statement = (
            select(func.avg(Avis.note), func.count(Avis.id))
            .join(Reservation, Reservation.id == Avis.reservation_id)
            .join(Item, Item.id == Reservation.item_id)
            .where(Item.owner_id == owner_id)
        )
        return self.db.execute(statement).one()

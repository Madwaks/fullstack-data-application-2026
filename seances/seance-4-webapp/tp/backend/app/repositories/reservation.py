from sqlalchemy import select
from app.models import Reservation

class ReservationRepository:
    def __init__(self, db):
        self.db = db

    def get(self, reservation_id, *, lock=False):
        statement = select(Reservation).where(Reservation.id == reservation_id)
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def list(self, item_id=None, skip=0, limit=20):
        statement = select(Reservation).order_by(Reservation.id)
        if item_id is not None:
            statement = statement.where(Reservation.item_id == item_id)
        return list(self.db.scalars(statement.offset(skip).limit(limit)))

    def overlaps(self, item_id, start, end):
        # Intervalles [début, fin) : deux réservations jointives sont autorisées.
        return self.db.scalar(select(Reservation.id).where(
            Reservation.item_id == item_id, Reservation.statut == 'active',
            Reservation.date_debut < end, Reservation.date_fin > start,
        ).limit(1)) is not None

    def add(self, reservation):
        self.db.add(reservation)
        self.db.flush()
        return reservation

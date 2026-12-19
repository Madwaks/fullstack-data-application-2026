from sqlalchemy import or_, select
from app.models import Avis, Item, Reservation

class ReservationRepository:
    def __init__(self, db):
        self.db = db

    def get(self, reservation_id, *, lock=False):
        statement = select(Reservation).where(Reservation.id == reservation_id)
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def list(self, *, current_user_id, item_id=None, skip=0, limit=20):
        has_review = select(Avis.id).where(Avis.reservation_id == Reservation.id).exists()
        statement = select(Reservation.__table__, has_review.label("has_review")).join(Item).where(or_(
            Reservation.borrower_id == current_user_id, Item.owner_id == current_user_id,
        )).order_by(Reservation.id)
        if item_id is not None:
            statement = statement.where(Reservation.item_id == item_id)
        return self.db.execute(statement.offset(skip).limit(limit)).mappings().all()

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

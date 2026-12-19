from app.core.exceptions import Conflict, Forbidden, NotFound
from app.models import Reservation
from app.repositories.item import ItemRepository
from app.repositories.reservation import ReservationRepository


class ReservationService:
    def __init__(self, db):
        self.db = db
        self.repository = ReservationRepository(db)

    def get(self, reservation_id, *, current_user_id):
        reservation = self.repository.get(reservation_id)
        if reservation is None:
            raise NotFound(f"Réservation {reservation_id} introuvable")
        self.check_access(reservation, current_user_id)
        return reservation

    def check_access(self, reservation, current_user_id):
        owner_id = ItemRepository(self.db).get(reservation.item_id).owner_id
        if current_user_id not in (reservation.borrower_id, owner_id):
            raise Forbidden("Cette réservation ne vous appartient pas.")

    def list(self, *, current_user_id, **filters):
        return self.repository.list(current_user_id=current_user_id, **filters)

    def create(self, payload, *, current_user_id):
        item = ItemRepository(self.db).get(payload.item_id, lock=True)
        if item is None:
            raise NotFound(f"Item {payload.item_id} introuvable")
        if item.owner_id == current_user_id:
            raise Forbidden("Vous ne pouvez pas réserver votre propre matériel.")
        if not item.disponible:
            raise Conflict("Cet objet est indisponible.")
        if self.repository.overlaps(item.id, payload.date_debut, payload.date_fin):
            raise Conflict("Ce créneau est déjà réservé.")
        return self.repository.add(Reservation(**payload.model_dump(),
            borrower_id=current_user_id, statut="active"))

    def cancel(self, reservation_id, *, current_user_id):
        reservation = self.repository.get(reservation_id, lock=True)
        if reservation is None:
            raise NotFound(f"Réservation {reservation_id} introuvable")
        self.check_access(reservation, current_user_id)
        if reservation.statut != "active":
            raise Conflict("Cette réservation est déjà annulée ou terminée.")
        reservation.statut = "annulee"
        self.db.flush()
        return reservation

    def complete(self, reservation_id, *, current_user_id):
        reservation = self.repository.get(reservation_id, lock=True)
        if reservation is None:
            raise NotFound("Reservation not found.")
        if reservation.item.owner_id != current_user_id:
            raise Forbidden("Only the lender can complete this loan.")
        if reservation.statut != "active":
            raise Conflict("Only active loans can be completed.")
        reservation.statut = "terminee"
        self.db.flush()
        return reservation

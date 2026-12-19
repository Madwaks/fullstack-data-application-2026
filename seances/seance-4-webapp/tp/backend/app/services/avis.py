from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, Forbidden, NotFound
from app.models import Avis
from app.repositories.avis import AvisRepository
from app.repositories.reservation import ReservationRepository


class AvisService:
    def __init__(self, db: Session):
        self.reservations = ReservationRepository(db)
        self.reviews = AvisRepository(db)

    def create(self, reservation_id: int, *, current_user_id: int, note: int,
               commentaire: str | None = None) -> Avis:
        reservation = self.reservations.get(reservation_id, lock=True)
        if reservation is None:
            raise NotFound("Reservation not found.")
        if reservation.borrower_id != current_user_id:
            raise Forbidden("Only the borrower can review this loan.")
        if reservation.statut != "terminee":
            raise Conflict("You can only review a completed loan.")

        review = self.reviews.add_once(reservation_id, note, commentaire)
        if review is None:
            raise Conflict("You have already reviewed this loan.")
        return review

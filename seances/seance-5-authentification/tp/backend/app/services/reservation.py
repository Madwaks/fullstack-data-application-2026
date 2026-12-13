from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.reservation import Reservation
from app.repositories.item import ItemRepository
from app.models.user import User
from app.repositories.reservation import ReservationRepository
from app.repositories.user import UserRepository
from app.schemas.reservation import ReservationCreate


class ReservationService:
    def __init__(self, db: Session) -> None:
        self.repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)
        self.user_repo = UserRepository(db)

    def get_reservation(self, reservation_id: int) -> Reservation:
        reservation = self.repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        return reservation

    def list_reservations(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        item_id: int | None = None,
        borrower_id: int | None = None,
    ) -> list[Reservation]:
        return self.repo.list(skip=skip, limit=limit, item_id=item_id, borrower_id=borrower_id)

    def create_reservation(self, data: ReservationCreate, borrower_id: int) -> Reservation:
        item = self.item_repo.get(data.item_id)
        if item is None:
            raise NotFoundError(f"Item {data.item_id} introuvable")

        if item.owner_id == borrower_id:
            raise ForbiddenError("Un propriétaire ne peut pas réserver son propre matériel")

        if not item.disponible:
            raise ConflictError("Cet objet n'est pas disponible à la location")

        if self.repo.has_overlap(data.item_id, data.date_debut, data.date_fin):
            raise ConflictError("Cet objet est déjà réservé sur ce créneau")

        return self.repo.add(data, borrower_id=borrower_id)

    def cancel_reservation(self, reservation_id: int, current_user: User) -> Reservation:
        reservation = self.get_reservation(reservation_id)
        item = self.item_repo.get(reservation.item_id)
        
        is_owner = item is not None and item.owner_id == current_user.id
        is_borrower = reservation.borrower_id == current_user.id
        
        if not (is_owner or is_borrower or current_user.role == "admin"):
            raise ForbiddenError("Vous n'êtes pas autorisé à annuler cette réservation")
        
        if reservation.statut == "annulee":
            raise ConflictError("Cette réservation est déjà annulée")
        return self.repo.cancel(reservation)
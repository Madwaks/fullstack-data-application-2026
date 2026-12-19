from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.item import Item
from app.models.reservation import Reservation
from app.repositories.item import ItemRepository
from app.repositories.reservation import ReservationRepository
from app.repositories.user import UserRepository
from app.schemas.reservation import ReservationCreate
from app.services.alerte import AlerteService


class ReservationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)
        self.user_repo = UserRepository(db)

    def get_reservation(
        self, reservation_id: int, user_id: int | None = None
    ) -> Reservation:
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
        user_id: int | None = None,
    ) -> list[Reservation]:
        return self.repo.list(
            skip=skip, limit=limit, item_id=item_id, borrower_id=borrower_id
        )

    def create_reservation(
        self, data: ReservationCreate, borrower_id: int
    ) -> Reservation:
        item = self.item_repo.get_for_update(data.item_id)
        if item is None:
            raise NotFoundError(f"Item {data.item_id} introuvable")

        borrower = self.user_repo.get_by_id(borrower_id)
        if borrower is None:
            raise NotFoundError(f"Utilisateur {borrower_id} introuvable")

        if item.owner_id == borrower_id:
            raise ForbiddenError("Un propriétaire ne peut pas réserver son propre matériel")

        if not item.disponible:
            raise ConflictError("Cet objet n'est pas disponible à la location")

        if self.repo.has_overlap(data.item_id, data.date_debut, data.date_fin):
            raise ConflictError("Cet objet est déjà réservé sur ce créneau")

        return self.repo.add(data, borrower_id=borrower_id)

    def cancel_reservation(
        self, reservation_id: int, user_id: int | None = None
    ) -> Reservation:
        reservation, item = self._get_reservation_with_locked_item(reservation_id)

        if user_id is not None:
            is_borrower = reservation.borrower_id == user_id
            is_owner = item is not None and item.owner_id == user_id
            if not (is_borrower or is_owner):
                raise ForbiddenError(
                    "Seul l'emprunteur ou le propriétaire de l'objet peut annuler cette réservation"
                )

        if reservation.statut == "annulee":
            raise ConflictError("Cette réservation est déjà annulée")
        notify_followers = reservation.statut == "active"
        cancelled = self.repo.cancel(reservation)
        if notify_followers:
            AlerteService(self.db).notify_item_available(item.id)
        return cancelled

    def complete_reservation(
        self, reservation_id: int, user_id: int
    ) -> Reservation:
        reservation, item = self._get_reservation_with_locked_item(reservation_id)
        if item.owner_id != user_id:
            raise ForbiddenError(
                "Seul le propriétaire de l'objet peut clôturer cette réservation"
            )
        raise ConflictError(
            "La clôture doit être validée par le code PIN de restitution"
        )
        if reservation.statut != "active":
            raise ConflictError(
                "Seule une réservation active peut être clôturée"
            )

        reservation.statut = "terminee"
        self.db.flush()
        self.db.refresh(reservation)
        return reservation

    def _get_reservation_with_locked_item(
        self, reservation_id: int
    ) -> tuple[Reservation, Item]:
        reservation = self.repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        item = self.item_repo.get_for_update(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Objet {reservation.item_id} introuvable")

        reservation = self.repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        self.db.refresh(reservation)
        return reservation, item

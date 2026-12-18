from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
)
from app.models.item import Item
from app.models.prolongation_pret import ProlongationPret
from app.models.reservation import Reservation
from app.repositories.item import ItemRepository
from app.repositories.prolongation_pret import ProlongationPretRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.prolongation_pret import ProlongationCreate


class ProlongationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProlongationPretRepository(db)
        self.reservation_repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)

    def request_extension(
        self,
        reservation_id: int,
        payload: ProlongationCreate,
        user_id: int,
    ) -> ProlongationPret:
        reservation, item = self._get_locked_reservation(reservation_id)

        if reservation.borrower_id != user_id:
            raise ForbiddenError(
                "Seul l'emprunteur de cette réservation peut demander une prolongation"
            )
        if reservation.statut != "active":
            raise ConflictError(
                "Seule une réservation active peut être prolongée"
            )
        if payload.nouvelle_date_fin <= reservation.date_fin:
            raise InvalidInputError(
                "La nouvelle date de fin doit être postérieure à la date actuelle"
            )
        if any(
            request.statut == "en_attente"
            for request in self.repo.list_for_reservation(reservation_id)
        ):
            raise ConflictError(
                "Une demande de prolongation est déjà en attente"
            )
        if self.reservation_repo.has_active_overlap(
            item.id,
            reservation.date_fin,
            payload.nouvelle_date_fin,
            exclude_reservation_id=reservation.id,
        ):
            raise ConflictError(
                "Une autre réservation active chevauche ce créneau"
            )

        try:
            with self.db.begin_nested():
                return self.repo.add(
                    reservation_id=reservation.id,
                    ancienne_date_fin=reservation.date_fin,
                    nouvelle_date_fin=payload.nouvelle_date_fin,
                    motif=payload.motif,
                )
        except IntegrityError as exc:
            raise ConflictError(
                "Une demande de prolongation est déjà en attente"
            ) from exc

    def accept(self, prolongation_id: int, user_id: int) -> ProlongationPret:
        prolongation = self.repo.get(prolongation_id)
        if prolongation is None:
            raise NotFoundError(f"Prolongation {prolongation_id} introuvable")

        reservation, item = self._get_locked_reservation(
            prolongation.reservation_id
        )
        prolongation = self.repo.get_for_update(prolongation_id)
        if prolongation is None:
            raise NotFoundError(f"Prolongation {prolongation_id} introuvable")
        self.db.refresh(prolongation)

        self._check_owner(item, user_id)
        self._check_pending_active(prolongation, reservation)

        if reservation.date_fin != prolongation.ancienne_date_fin:
            raise ConflictError(
                "La date de fin de la réservation a changé depuis la demande"
            )
        if self.reservation_repo.has_active_overlap(
            item.id,
            prolongation.ancienne_date_fin,
            prolongation.nouvelle_date_fin,
            exclude_reservation_id=reservation.id,
        ):
            raise ConflictError(
                "Une autre réservation active chevauche ce créneau"
            )

        reservation.date_fin = prolongation.nouvelle_date_fin
        prolongation.statut = "acceptee"
        prolongation.traitee_at = datetime.now(timezone.utc)
        self.db.flush()
        return prolongation

    def refuse(self, prolongation_id: int, user_id: int) -> ProlongationPret:
        prolongation = self.repo.get(prolongation_id)
        if prolongation is None:
            raise NotFoundError(f"Prolongation {prolongation_id} introuvable")

        reservation, item = self._get_locked_reservation(
            prolongation.reservation_id
        )
        prolongation = self.repo.get_for_update(prolongation_id)
        if prolongation is None:
            raise NotFoundError(f"Prolongation {prolongation_id} introuvable")
        self.db.refresh(prolongation)

        self._check_owner(item, user_id)
        self._check_pending_active(prolongation, reservation)

        prolongation.statut = "refusee"
        prolongation.traitee_at = datetime.now(timezone.utc)
        self.db.flush()
        return prolongation

    def list_for_reservation(
        self, reservation_id: int, user_id: int
    ) -> list[ProlongationPret]:
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        item = self.item_repo.get(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Item {reservation.item_id} introuvable")

        if reservation.borrower_id != user_id and item.owner_id != user_id:
            raise ForbiddenError(
                "Seul l'emprunteur ou le propriétaire peut consulter les prolongations"
            )
        return self.repo.list_for_reservation(reservation_id)

    def _get_locked_reservation(
        self, reservation_id: int
    ) -> tuple[Reservation, Item]:
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        item = self.item_repo.get_for_update(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Item {reservation.item_id} introuvable")

        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        self.db.refresh(reservation)
        return reservation, item

    @staticmethod
    def _check_owner(item: Item, user_id: int) -> None:
        if item.owner_id != user_id:
            raise ForbiddenError(
                "Seul le propriétaire de l'objet peut arbitrer cette demande"
            )

    @staticmethod
    def _check_pending_active(
        prolongation: ProlongationPret,
        reservation: Reservation,
    ) -> None:
        if prolongation.statut != "en_attente":
            raise ConflictError("Cette demande de prolongation a déjà été traitée")
        if reservation.statut != "active":
            raise ConflictError(
                "La réservation doit être active pour arbitrer cette demande"
            )

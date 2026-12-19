import secrets
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidPassationCodeError,
    LockedError,
    NotFoundError,
)
from app.models.item import Item
from app.models.passation import PassationPin
from app.models.reservation import Reservation
from app.repositories.item import ItemRepository
from app.repositories.passation import PassationRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.passation import PassationRead
from app.services.alerte import AlerteService


class PassationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.passation_repo = PassationRepository(db)
        self.reservation_repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)

    def get_passation(self, reservation_id: int, user_id: int) -> PassationRead:
        reservation, item = self._get_reservation_and_item(reservation_id)
        if reservation.borrower_id == user_id:
            is_borrower = True
        elif item.owner_id == user_id:
            is_borrower = False
        else:
            raise ForbiddenError(
                "Seul l'emprunteur ou le propriétaire peut consulter cette passation"
            )

        if reservation.statut != "active":
            raise ConflictError(
                "La passation est accessible uniquement pour une réservation active"
            )

        passation = self.passation_repo.get_or_create_for_reservation(
            reservation_id
        )
        if passation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        return self._to_read(passation, is_borrower=is_borrower)

    def validate_retrait(
        self, reservation_id: int, user_id: int, code: str
    ) -> PassationRead:
        reservation, item = self._get_reservation_and_item(reservation_id)
        if item.owner_id != user_id:
            raise ForbiddenError(
                "Seul le propriétaire de l'objet peut valider le retrait"
            )
        if reservation.statut != "active":
            raise ConflictError(
                "Seule une réservation active peut valider le retrait"
            )

        passation = self._get_passation_for_update(reservation_id)
        if passation.retrait_valide_at is not None:
            raise ConflictError("Le retrait a déjà été validé")

        self._validate_code(
            passation,
            field="retrait",
            code=code,
        )
        passation.retrait_valide_at = datetime.now(timezone.utc)
        reservation.statut = "active"
        self.db.flush()
        return self._to_read(passation, is_borrower=False)

    def validate_restitution(
        self, reservation_id: int, user_id: int, code: str
    ) -> PassationRead:
        reservation, item = self._get_reservation_and_item(reservation_id)
        if reservation.borrower_id != user_id:
            raise ForbiddenError(
                "Seul l'emprunteur peut valider la restitution"
            )

        item = self.item_repo.get_for_update(item.id)
        if item is None:
            raise NotFoundError(f"Objet de la réservation {reservation_id} introuvable")
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        self.db.refresh(reservation)
        if reservation.statut != "active":
            raise ConflictError(
                "Seule une réservation active peut valider la restitution"
            )

        passation = self._get_passation_for_update(reservation_id)
        if passation.retrait_valide_at is None:
            raise ConflictError(
                "Le retrait doit être validé avant la restitution"
            )
        if passation.restitution_valide_at is not None:
            raise ConflictError("La restitution a déjà été validée")

        self._validate_code(
            passation,
            field="restitution",
            code=code,
        )
        passation.restitution_valide_at = datetime.now(timezone.utc)
        reservation.statut = "terminee"
        self.db.flush()
        AlerteService(self.db).notify_item_available(item.id)
        return self._to_read(passation, is_borrower=True)

    def _get_reservation_and_item(
        self, reservation_id: int
    ) -> tuple[Reservation, Item]:
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        item = self.item_repo.get(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Objet {reservation.item_id} introuvable")
        return reservation, item

    def _get_passation_for_update(self, reservation_id: int) -> PassationPin:
        passation = self.passation_repo.get_or_create_for_reservation(
            reservation_id
        )
        if passation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        locked_passation = self.passation_repo.get_for_update(reservation_id)
        if locked_passation is None:
            raise NotFoundError(
                f"Passation de la réservation {reservation_id} introuvable"
            )
        return locked_passation

    def _validate_code(
        self,
        passation: PassationPin,
        *,
        field: Literal["retrait", "restitution"],
        code: str,
    ) -> None:
        if field == "retrait":
            expected_code = passation.code_retrait
            attempts = passation.tentatives_retrait
        else:
            expected_code = passation.code_restitution
            attempts = passation.tentatives_restitution

        if attempts >= 3:
            raise LockedError("Cette passation est verrouillée après 3 tentatives")
        if secrets.compare_digest(code, expected_code):
            return

        if field == "retrait":
            passation.tentatives_retrait += 1
            attempts = passation.tentatives_retrait
        else:
            passation.tentatives_restitution += 1
            attempts = passation.tentatives_restitution
        self.db.flush()
        # La dépendance DB annule la transaction lorsqu'une erreur est levée.
        self.db.commit()

        if attempts >= 3:
            raise LockedError("Cette passation est verrouillée après 3 tentatives")
        raise InvalidPassationCodeError("Le code PIN saisi est incorrect")

    @staticmethod
    def _to_read(
        passation: PassationPin, *, is_borrower: bool
    ) -> PassationRead:
        return PassationRead(
            reservation_id=passation.reservation_id,
            code_retrait=passation.code_retrait if is_borrower else None,
            code_restitution=passation.code_restitution if not is_borrower else None,
            tentatives_retrait=passation.tentatives_retrait,
            tentatives_restitution=passation.tentatives_restitution,
            retrait_valide_at=passation.retrait_valide_at,
            restitution_valide_at=passation.restitution_valide_at,
        )

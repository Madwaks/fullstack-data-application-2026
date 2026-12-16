from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.etat_des_lieux import EtatDesLieux
from app.models.reservation import Reservation
from app.repositories.etat_des_lieux import EtatDesLieuxRepository
from app.repositories.item import ItemRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.etat_des_lieux import (
    EtatDesLieuxDepartCreate,
    EtatDesLieuxRead,
    EtatDesLieuxRetourCreate,
    EtatsDesLieuxReservationRead,
    LitigeReponseCreate,
)


class EtatDesLieuxService:
    def __init__(self, db: Session) -> None:
        self.repo = EtatDesLieuxRepository(db)
        self.reservation_repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)

    def create_depart(
        self,
        reservation_id: int,
        data: EtatDesLieuxDepartCreate,
        user_id: int,
    ) -> EtatDesLieuxRead:
        reservation = self._get_reservation(reservation_id)
        self._require_owner(reservation, user_id)

        if reservation.statut != "active":
            raise ConflictError(
                "Un état des lieux de départ nécessite une réservation active"
            )
        if self.repo.get_by_reservation_and_type(reservation_id, "depart") is not None:
            raise ConflictError("Un état des lieux de départ existe déjà")

        try:
            etat = self.repo.add_depart(
                reservation_id=reservation_id,
                etat_general=data.etat_general,
                accessoires=data.accessoires,
                observations=data.observations,
            )
        except IntegrityError as exc:
            raise ConflictError("Un état des lieux de départ existe déjà") from exc
        if etat is None:
            raise ConflictError(
                "La réservation n'est plus active et ne peut pas recevoir de départ"
            )
        return EtatDesLieuxRead.model_validate(etat)

    def create_retour(
        self,
        reservation_id: int,
        data: EtatDesLieuxRetourCreate,
        user_id: int,
    ) -> EtatDesLieuxRead:
        reservation = self._get_reservation(reservation_id)
        self._require_owner(reservation, user_id)

        if reservation.statut != "active":
            raise ConflictError(
                "Un état des lieux de retour nécessite une réservation active"
            )
        if self.repo.get_by_reservation_and_type(reservation_id, "depart") is None:
            raise ConflictError(
                "Un état des lieux de départ est requis avant le retour"
            )
        if self.repo.get_by_reservation_and_type(reservation_id, "retour") is not None:
            raise ConflictError("Un état des lieux de retour existe déjà")

        try:
            etat = self.repo.add_retour(
                reservation_id=reservation_id,
                etat_general=data.etat_general,
                accessoires=data.accessoires,
                observations=data.observations,
                conforme=data.conforme,
                motif_litige=data.motif_litige,
            )
        except IntegrityError as exc:
            raise ConflictError("Un état des lieux de retour existe déjà") from exc
        if etat is None:
            raise ConflictError(
                "La réservation n'est plus active et ne peut pas être retournée"
            )
        return EtatDesLieuxRead.model_validate(etat)

    def add_litige_reponse(
        self,
        reservation_id: int,
        data: LitigeReponseCreate,
        user_id: int,
    ) -> EtatDesLieuxRead:
        reservation = self._get_reservation(reservation_id)
        if reservation.borrower_id != user_id:
            raise ForbiddenError(
                "Seul l'emprunteur de cette réservation peut répondre au litige"
            )
        if reservation.statut != "litige":
            raise ConflictError(
                "Une réponse ne peut être déposée que pour un litige ouvert"
            )

        retour = self.repo.get_by_reservation_and_type(reservation_id, "retour")
        if retour is None:
            raise ConflictError("Aucun état des lieux de retour n'est associé au litige")
        if retour.reponse_emprunteur is not None:
            raise ConflictError("Une réponse a déjà été déposée pour ce litige")

        retour = self.repo.add_reponse_emprunteur(
            reservation_id=reservation_id,
            reponse_emprunteur=data.reponse_emprunteur,
        )
        if retour is None:
            raise ConflictError("Une réponse a déjà été déposée pour ce litige")
        return EtatDesLieuxRead.model_validate(retour)

    def get_etats_des_lieux(
        self,
        reservation_id: int,
        user_id: int,
    ) -> EtatsDesLieuxReservationRead:
        reservation = self._get_reservation(reservation_id)
        item = self.item_repo.get(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Objet {reservation.item_id} introuvable")
        if user_id not in (reservation.borrower_id, item.owner_id):
            raise ForbiddenError(
                "Seuls le prêteur et l'emprunteur peuvent consulter cet état des lieux"
            )

        constats = self.repo.get_by_reservation(reservation_id)
        etats = {etat.type_etape: etat for etat in constats}
        depart = etats.get("depart")
        retour = etats.get("retour")
        return EtatsDesLieuxReservationRead(
            depart=EtatDesLieuxRead.model_validate(depart) if depart else None,
            retour=EtatDesLieuxRead.model_validate(retour) if retour else None,
        )

    def _get_reservation(self, reservation_id: int) -> Reservation:
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")
        return reservation

    def _require_owner(self, reservation: Reservation, user_id: int) -> None:
        item = self.item_repo.get(reservation.item_id)
        if item is None:
            raise NotFoundError(f"Objet {reservation.item_id} introuvable")
        if item.owner_id != user_id:
            raise ForbiddenError(
                "Seul le propriétaire de l'objet peut enregistrer cet état des lieux"
            )

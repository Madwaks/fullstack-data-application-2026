from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.avis import Avis
from app.repositories.avis import AvisRepository
from app.repositories.item import ItemRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.avis import AvisCreate, AvisListRead, AvisRead


class AvisService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AvisRepository(db)
        self.reservation_repo = ReservationRepository(db)
        self.item_repo = ItemRepository(db)

    def create_avis(
        self,
        reservation_id: int,
        data: AvisCreate,
        user_id: int,
    ) -> AvisRead:
        reservation = self.reservation_repo.get(reservation_id)
        if reservation is None:
            raise NotFoundError(f"Réservation {reservation_id} introuvable")

        if reservation.borrower_id != user_id:
            raise ForbiddenError(
                "Seul l'emprunteur de cette réservation peut déposer un avis"
            )
        if reservation.statut == "litige":
            raise ConflictError(
                "Un avis ne peut pas être déposé tant que le litige est ouvert"
            )
        if reservation.statut != "terminee":
            raise ConflictError(
                "Un avis ne peut être déposé que pour une réservation terminée"
            )
        if self.repo.get_by_reservation(reservation_id) is not None:
            raise ConflictError("Cette réservation a déjà reçu un avis")

        try:
            with self.db.begin_nested():
                avis = self.repo.add(
                    reservation_id=reservation_id,
                    note=data.note,
                    commentaire=data.commentaire,
                )
        except IntegrityError as exc:
            raise ConflictError("Cette réservation a déjà reçu un avis") from exc
        return self._to_read(avis, reservation.borrower.display_name)

    def get_avis_by_item(self, item_id: int) -> AvisListRead:
        item = self.item_repo.get(item_id)
        if item is None:
            raise NotFoundError(f"Item {item_id} introuvable")

        avis = self.repo.list_by_item(item_id)
        nombre_avis, moyenne = self.repo.aggregate_by_item(item_id)
        return AvisListRead(
            moyenne=round(moyenne, 1) if moyenne is not None else None,
            nombre_avis=nombre_avis,
            avis=[
                self._to_read(entry, entry.reservation.borrower.display_name)
                for entry in avis
            ],
        )

    @staticmethod
    def _to_read(avis: Avis, auteur: str) -> AvisRead:
        return AvisRead(
            id=avis.id,
            reservation_id=avis.reservation_id,
            note=avis.note,
            commentaire=avis.commentaire,
            created_at=avis.created_at,
            auteur=auteur,
        )

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.etat_des_lieux import EtatDesLieux
from app.models.reservation import Reservation


class EtatDesLieuxRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_reservation_and_type(
        self,
        reservation_id: int,
        type_etape: str,
    ) -> EtatDesLieux | None:
        stmt = select(EtatDesLieux).where(
            EtatDesLieux.reservation_id == reservation_id,
            EtatDesLieux.type_etape == type_etape,
        )
        return self.db.scalar(stmt)

    def get_by_reservation(self, reservation_id: int) -> list[EtatDesLieux]:
        stmt = (
            select(EtatDesLieux)
            .where(EtatDesLieux.reservation_id == reservation_id)
            .order_by(EtatDesLieux.type_etape)
        )
        return list(self.db.scalars(stmt).all())

    def add_depart(
        self,
        *,
        reservation_id: int,
        etat_general: str,
        accessoires: list[str],
        observations: str | None = None,
    ) -> EtatDesLieux | None:
        with self.db.begin_nested():
            reservation = self.db.scalar(
                select(Reservation)
                .where(Reservation.id == reservation_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if reservation is None or reservation.statut != "active":
                return None

            etat = EtatDesLieux(
                reservation_id=reservation_id,
                type_etape="depart",
                etat_general=etat_general,
                accessoires=accessoires,
                observations=observations,
            )
            self.db.add(etat)
            self.db.flush()
            self.db.refresh(etat)
            return etat

    def add_retour(
        self,
        *,
        reservation_id: int,
        conforme: bool,
        etat_general: str,
        accessoires: list[str],
        motif_litige: str | None = None,
        observations: str | None = None,
    ) -> EtatDesLieux | None:
        statut = "terminee" if conforme else "litige"
        with self.db.begin_nested():
            result = self.db.execute(
                update(Reservation)
                .where(
                    Reservation.id == reservation_id,
                    Reservation.statut == "active",
                )
                .values(statut=statut)
                .returning(Reservation.id)
                .execution_options(synchronize_session="fetch")
            )
            if result.scalar_one_or_none() is None:
                return None

            etat = EtatDesLieux(
                reservation_id=reservation_id,
                type_etape="retour",
                conforme=conforme,
                motif_litige=motif_litige,
                etat_general=etat_general,
                accessoires=accessoires,
                observations=observations,
            )
            self.db.add(etat)
            self.db.flush()
            self.db.refresh(etat)
            return etat

    def add_reponse_emprunteur(
        self,
        *,
        reservation_id: int,
        reponse_emprunteur: str,
    ) -> EtatDesLieux | None:
        stmt = (
            select(EtatDesLieux)
            .join(Reservation, Reservation.id == EtatDesLieux.reservation_id)
            .where(
                EtatDesLieux.reservation_id == reservation_id,
                EtatDesLieux.type_etape == "retour",
                EtatDesLieux.reponse_emprunteur.is_(None),
                Reservation.statut == "litige",
            )
            .with_for_update()
        )
        with self.db.begin_nested():
            etat = self.db.scalar(stmt)
            if etat is None:
                return None
            etat.reponse_emprunteur = reponse_emprunteur
            self.db.flush()
            self.db.refresh(etat)
            return etat

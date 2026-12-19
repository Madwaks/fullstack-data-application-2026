from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.alerte_disponibilite import AlerteDisponibilite
from app.models.favori import Favori


class AlerteDisponibiliteRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_by_user(self, user_id: int) -> list[AlerteDisponibilite]:
        stmt = (
            select(AlerteDisponibilite)
            .join(AlerteDisponibilite.favori)
            .options(
                joinedload(AlerteDisponibilite.favori).joinedload(Favori.item)
            )
            .where(Favori.user_id == user_id)
            .order_by(
                AlerteDisponibilite.created_at.desc(),
                AlerteDisponibilite.id.desc(),
            )
        )
        return list(self.db.scalars(stmt).all())

    def get_by_id_for_user(
        self,
        alerte_id: int,
        user_id: int,
    ) -> AlerteDisponibilite | None:
        stmt = (
            select(AlerteDisponibilite)
            .join(AlerteDisponibilite.favori)
            .options(
                joinedload(AlerteDisponibilite.favori).joinedload(Favori.item)
            )
            .where(
                AlerteDisponibilite.id == alerte_id,
                Favori.user_id == user_id,
            )
        )
        return self.db.scalar(stmt)

    def add_for_favori(self, favori_id: int) -> AlerteDisponibilite:
        alerte = AlerteDisponibilite(favori_id=favori_id)
        self.db.add(alerte)
        self.db.flush()
        return alerte

    def mark_as_read(self, alerte: AlerteDisponibilite) -> AlerteDisponibilite:
        alerte.lue = True
        self.db.flush()
        return alerte

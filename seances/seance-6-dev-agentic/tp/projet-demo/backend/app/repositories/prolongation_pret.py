from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.prolongation_pret import ProlongationPret


class ProlongationPretRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, prolongation_id: int) -> ProlongationPret | None:
        return self.db.get(ProlongationPret, prolongation_id)

    def get_for_update(self, prolongation_id: int) -> ProlongationPret | None:
        stmt = (
            select(ProlongationPret)
            .where(ProlongationPret.id == prolongation_id)
            .with_for_update()
        )
        return self.db.scalar(stmt)

    def list_for_reservation(
        self, reservation_id: int
    ) -> list[ProlongationPret]:
        stmt = (
            select(ProlongationPret)
            .where(ProlongationPret.reservation_id == reservation_id)
            .order_by(
                ProlongationPret.created_at.asc(),
                ProlongationPret.id.asc(),
            )
        )
        return list(self.db.scalars(stmt).all())

    def add(
        self,
        *,
        reservation_id: int,
        ancienne_date_fin: date,
        nouvelle_date_fin: date,
        motif: str,
    ) -> ProlongationPret:
        prolongation = ProlongationPret(
            reservation_id=reservation_id,
            ancienne_date_fin=ancienne_date_fin,
            nouvelle_date_fin=nouvelle_date_fin,
            motif=motif,
        )
        self.db.add(prolongation)
        self.db.flush()
        self.db.refresh(prolongation)
        return prolongation

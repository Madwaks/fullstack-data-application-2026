from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.proposition_pret import PropositionPret


class PropositionPretRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, proposition_id: int) -> PropositionPret | None:
        return self.db.get(PropositionPret, proposition_id)

    def get_for_update(self, proposition_id: int) -> PropositionPret | None:
        stmt = (
            select(PropositionPret)
            .where(PropositionPret.id == proposition_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def list_for_demande(self, demande_id: int) -> list[PropositionPret]:
        stmt = (
            select(PropositionPret)
            .where(PropositionPret.demande_id == demande_id)
            .order_by(PropositionPret.created_at.asc(), PropositionPret.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def add(
        self,
        *,
        demande_id: int,
        item_id: int,
        preteur_id: int,
        message: str | None = None,
    ) -> PropositionPret:
        proposition = PropositionPret(
            demande_id=demande_id,
            item_id=item_id,
            preteur_id=preteur_id,
            message=message,
        )
        self.db.add(proposition)
        self.db.flush()
        self.db.refresh(proposition)
        return proposition

    def update_status(
        self, proposition: PropositionPret, statut: str
    ) -> PropositionPret:
        proposition.statut = statut
        self.db.flush()
        self.db.refresh(proposition)
        return proposition

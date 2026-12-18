from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.demande_urgente import DemandeUrgente


class DemandeUrgenteRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, demande_id: int) -> DemandeUrgente | None:
        return self.db.get(DemandeUrgente, demande_id)

    def get_for_update(self, demande_id: int) -> DemandeUrgente | None:
        stmt = (
            select(DemandeUrgente)
            .where(DemandeUrgente.id == demande_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def list_open(self, *, skip: int = 0, limit: int = 20) -> list[DemandeUrgente]:
        stmt = (
            select(DemandeUrgente)
            .where(DemandeUrgente.statut == "ouverte")
            .order_by(
                DemandeUrgente.date_debut.asc(),
                DemandeUrgente.created_at.asc(),
                DemandeUrgente.id.asc(),
            )
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def add(
        self,
        *,
        demandeur_id: int,
        titre: str,
        description: str | None,
        date_debut: date,
        date_fin: date,
        budget_max_jour: Decimal,
    ) -> DemandeUrgente:
        demande = DemandeUrgente(
            demandeur_id=demandeur_id,
            titre=titre,
            description=description,
            date_debut=date_debut,
            date_fin=date_fin,
            budget_max_jour=budget_max_jour,
        )
        self.db.add(demande)
        self.db.flush()
        self.db.refresh(demande)
        return demande

    def update_status(self, demande: DemandeUrgente, statut: str) -> DemandeUrgente:
        demande.statut = statut
        self.db.flush()
        self.db.refresh(demande)
        return demande

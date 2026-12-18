from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.proposition_pret import PropositionPret
    from app.models.user import User


class DemandeUrgente(Base):
    __tablename__ = "demandes_urgentes"
    __table_args__ = (
        CheckConstraint(
            "date_fin > date_debut",
            name="ck_demandes_urgentes_dates_coherentes",
        ),
        CheckConstraint(
            "budget_max_jour > 0",
            name="ck_demandes_urgentes_budget_positif",
        ),
        CheckConstraint(
            "titre ~ '[^[:space:]]'",
            name="ck_demandes_urgentes_titre_non_vide",
        ),
        CheckConstraint(
            "statut IN ('ouverte', 'satisfaite', 'annulee')",
            name="ck_demandes_urgentes_statut_valide",
        ),
        Index(
            "ix_demandes_urgentes_statut_date_debut",
            "statut",
            "date_debut",
        ),
        Index(
            "ix_demandes_urgentes_demandeur_created_at",
            "demandeur_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    demandeur_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_demandes_urgentes_demandeur_id_users",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    titre: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_debut: Mapped[date] = mapped_column(Date, nullable=False)
    date_fin: Mapped[date] = mapped_column(Date, nullable=False)
    budget_max_jour: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    statut: Mapped[str] = mapped_column(
        String(20),
        default="ouverte",
        server_default=text("'ouverte'"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    demandeur: Mapped["User"] = relationship()
    propositions: Mapped[list["PropositionPret"]] = relationship(
        back_populates="demande",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

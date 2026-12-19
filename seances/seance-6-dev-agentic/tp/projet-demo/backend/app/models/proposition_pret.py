from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.demande_urgente import DemandeUrgente
    from app.models.item import Item
    from app.models.user import User


class PropositionPret(Base):
    __tablename__ = "propositions_pret"
    __table_args__ = (
        CheckConstraint(
            "statut IN ('en_attente', 'acceptee', 'declinee')",
            name="ck_propositions_pret_statut_valide",
        ),
        UniqueConstraint(
            "demande_id",
            "item_id",
            name="uq_propositions_pret_demande_item",
        ),
        Index(
            "ix_propositions_pret_demande_created_at",
            "demande_id",
            "created_at",
        ),
        Index(
            "ix_propositions_pret_item_id",
            "item_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    demande_id: Mapped[int] = mapped_column(
        ForeignKey(
            "demandes_urgentes.id",
            name="fk_propositions_pret_demande_id_demandes_urgentes",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey(
            "items.id",
            name="fk_propositions_pret_item_id_items",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    preteur_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_propositions_pret_preteur_id_users",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    statut: Mapped[str] = mapped_column(
        String(20),
        default="en_attente",
        server_default=text("'en_attente'"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    demande: Mapped["DemandeUrgente"] = relationship(
        back_populates="propositions"
    )
    item: Mapped["Item"] = relationship()
    preteur: Mapped["User"] = relationship()

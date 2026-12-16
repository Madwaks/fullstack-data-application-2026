from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.reservation import Reservation


class EtatDesLieux(Base):
    __tablename__ = "etats_des_lieux"
    __table_args__ = (
        CheckConstraint(
            "type_etape IN ('depart', 'retour')",
            name="ck_etats_des_lieux_type_etape",
        ),
        CheckConstraint(
            "etat_general IS NULL OR etat_general IN "
            "('neuf', 'bon', 'usure_normale', 'endommage')",
            name="ck_etats_des_lieux_etat_general",
        ),
        CheckConstraint(
            "observations IS NULL OR length(observations) <= 500",
            name="ck_etats_des_lieux_observations_length",
        ),
        CheckConstraint(
            "motif_litige IS NULL OR length(motif_litige) <= 500",
            name="ck_etats_des_lieux_motif_litige_length",
        ),
        CheckConstraint(
            "reponse_emprunteur IS NULL OR length(reponse_emprunteur) <= 500",
            name="ck_etats_des_lieux_reponse_emprunteur_length",
        ),
        CheckConstraint(
            "conforme IS NOT FALSE OR "
            "(motif_litige IS NOT NULL AND length(trim(motif_litige)) > 0)",
            name="ck_etats_des_lieux_motif_litige_non_vide",
        ),
        CheckConstraint(
            "reponse_emprunteur IS NULL OR "
            "length(trim(reponse_emprunteur)) > 0",
            name="ck_etats_des_lieux_reponse_emprunteur_non_vide",
        ),
        UniqueConstraint(
            "reservation_id",
            "type_etape",
            name="uq_etats_des_lieux_reservation_type_etape",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "reservations.id",
            name="fk_etats_des_lieux_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    type_etape: Mapped[str] = mapped_column(String(10), nullable=False)
    etat_general: Mapped[str] = mapped_column(String(20), nullable=False)
    accessoires: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    observations: Mapped[str | None] = mapped_column(String(500), nullable=True)
    conforme: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    motif_litige: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reponse_emprunteur: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    reservation: Mapped["Reservation"] = relationship(
        back_populates="etats_des_lieux"
    )

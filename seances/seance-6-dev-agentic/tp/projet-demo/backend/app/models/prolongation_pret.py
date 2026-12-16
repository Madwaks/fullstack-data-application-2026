from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.reservation import Reservation


class ProlongationPret(Base):
    __tablename__ = "prolongations_pret"
    __table_args__ = (
        CheckConstraint(
            "nouvelle_date_fin > ancienne_date_fin",
            name="ck_prolongations_pret_dates_coherentes",
        ),
        CheckConstraint(
            "statut IN ('en_attente', 'acceptee', 'refusee')",
            name="ck_prolongations_pret_statut_valide",
        ),
        CheckConstraint(
            "length(trim(motif)) > 0",
            name="ck_prolongations_pret_motif_non_vide",
        ),
        Index(
            "ix_prolongations_pret_reservation_created_at",
            "reservation_id",
            "created_at",
        ),
        Index(
            "uq_prolongations_pret_reservation_en_attente",
            "reservation_id",
            unique=True,
            postgresql_where=text("statut = 'en_attente'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "reservations.id",
            name="fk_prolongations_pret_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    ancienne_date_fin: Mapped[date] = mapped_column(Date, nullable=False)
    nouvelle_date_fin: Mapped[date] = mapped_column(Date, nullable=False)
    motif: Mapped[str] = mapped_column(String(500), nullable=False)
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
    traitee_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reservation: Mapped["Reservation"] = relationship()

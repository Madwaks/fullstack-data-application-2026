from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.reservation import Reservation


class Avis(Base):
    __tablename__ = "avis"
    __table_args__ = (
        CheckConstraint("note >= 1 AND note <= 5", name="ck_avis_note_range"),
        UniqueConstraint("reservation_id", name="uq_avis_reservation_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "reservations.id",
            name="fk_avis_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    note: Mapped[int] = mapped_column(nullable=False)
    commentaire: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    reservation: Mapped[Reservation] = relationship(back_populates="avis")

from sqlalchemy import CheckConstraint, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Avis(Base):
    __tablename__ = "avis"
    __table_args__ = (
        UniqueConstraint("reservation_id", name="uq_avis_reservation"),
        CheckConstraint("note BETWEEN 1 AND 5", name="ck_avis_note"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey("reservations.id", name="fk_avis_reservation", ondelete="CASCADE")
    )
    note: Mapped[int]
    commentaire: Mapped[str | None] = mapped_column(Text)

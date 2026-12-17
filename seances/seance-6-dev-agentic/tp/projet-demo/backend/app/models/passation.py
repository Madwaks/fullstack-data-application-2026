from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.reservation import Reservation


class PassationPin(Base):
    __tablename__ = "passations_pin"
    __table_args__ = (
        CheckConstraint(
            "code_retrait ~ '^[0-9]{6}$'",
            name="ck_passations_pin_code_retrait_format",
        ),
        CheckConstraint(
            "code_restitution ~ '^[0-9]{6}$'",
            name="ck_passations_pin_code_restitution_format",
        ),
        CheckConstraint(
            "code_retrait <> code_restitution",
            name="ck_passations_pin_codes_distincts",
        ),
        CheckConstraint(
            "tentatives_retrait >= 0 AND tentatives_retrait <= 3",
            name="ck_passations_pin_tentatives_retrait_range",
        ),
        CheckConstraint(
            "tentatives_restitution >= 0 AND tentatives_restitution <= 3",
            name="ck_passations_pin_tentatives_restitution_range",
        ),
        UniqueConstraint(
            "reservation_id",
            name="uq_passations_pin_reservation_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey(
            "reservations.id",
            name="fk_passations_pin_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    code_retrait: Mapped[str] = mapped_column(String(6), nullable=False)
    code_restitution: Mapped[str] = mapped_column(String(6), nullable=False)
    tentatives_retrait: Mapped[int] = mapped_column(
        default=0,
        server_default="0",
        nullable=False,
    )
    tentatives_restitution: Mapped[int] = mapped_column(
        default=0,
        server_default="0",
        nullable=False,
    )
    retrait_valide_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    restitution_valide_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reservation: Mapped[Reservation] = relationship(back_populates="passation_pin")

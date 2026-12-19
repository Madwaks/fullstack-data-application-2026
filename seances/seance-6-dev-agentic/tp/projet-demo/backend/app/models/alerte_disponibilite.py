from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.favori import Favori


class AlerteDisponibilite(Base):
    __tablename__ = "alertes_disponibilite"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_alertes_disponibilite"),
        Index(
            "ix_alertes_disponibilite_favori_id_created_at",
            "favori_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    favori_id: Mapped[int] = mapped_column(
        ForeignKey(
            "favoris.id",
            name="fk_alertes_disponibilite_favori_id_favoris",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    lue: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    favori: Mapped["Favori"] = relationship(back_populates="alertes")

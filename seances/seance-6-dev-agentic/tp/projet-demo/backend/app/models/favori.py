from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.alerte_disponibilite import AlerteDisponibilite
    from app.models.item import Item
    from app.models.user import User


class Favori(Base):
    __tablename__ = "favoris"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_favoris"),
        UniqueConstraint(
            "user_id",
            "item_id",
            name="uq_favoris_user_id_item_id",
        ),
        Index("ix_favoris_item_id", "item_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_favoris_user_id_users",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey(
            "items.id",
            name="fk_favoris_item_id_items",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    alerte_active: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="favoris")
    item: Mapped["Item"] = relationship(back_populates="favoris")
    alertes: Mapped[list["AlerteDisponibilite"]] = relationship(
        back_populates="favori",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

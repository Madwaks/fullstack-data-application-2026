from datetime import datetime
from decimal import Decimal
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Numeric, String, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class Item(Base):
    __tablename__ = 'items'
    __table_args__ = (CheckConstraint('tarif_jour > 0', name='items_tarif_jour_check'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    titre: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    tarif_jour: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    disponible: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now())
    owner: Mapped['User'] = relationship(back_populates='items')
    reservations: Mapped[list['Reservation']] = relationship(back_populates='item', passive_deletes=True)

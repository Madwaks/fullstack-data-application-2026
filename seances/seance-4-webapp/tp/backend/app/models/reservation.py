from datetime import date
from sqlalchemy import CheckConstraint, Date, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class Reservation(Base):
    __tablename__ = 'reservations'
    __table_args__ = (
        CheckConstraint('date_fin > date_debut', name='reservations_dates_check'),
        CheckConstraint("statut IN ('active', 'annulee', 'terminee')", name='reservations_statut_check'),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey('items.id', ondelete='CASCADE'), index=True)
    borrower_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='NO ACTION'), index=True)
    date_debut: Mapped[date] = mapped_column(Date)
    date_fin: Mapped[date] = mapped_column(Date)
    statut: Mapped[str] = mapped_column(Text, server_default='active')
    item: Mapped['Item'] = relationship(back_populates='reservations')
    borrower: Mapped['User'] = relationship(back_populates='reservations')

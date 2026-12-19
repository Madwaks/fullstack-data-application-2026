from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.favori import Favori
from app.models.item import Item


class FavoriRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_user_and_item(self, user_id: int, item_id: int) -> Favori | None:
        stmt = (
            select(Favori)
            .options(joinedload(Favori.item))
            .where(Favori.user_id == user_id, Favori.item_id == item_id)
        )
        return self.db.scalar(stmt)

    def list_by_user(self, user_id: int) -> list[Favori]:
        stmt = (
            select(Favori)
            .options(joinedload(Favori.item))
            .where(Favori.user_id == user_id)
            .order_by(Favori.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_active_for_item_for_update(self, item_id: int) -> list[Favori]:
        stmt = (
            select(Favori)
            .where(
                Favori.item_id == item_id,
                Favori.alerte_active.is_(True),
            )
            .order_by(Favori.id.asc())
            .with_for_update()
        )
        return list(self.db.scalars(stmt).all())

    def add(self, user_id: int, item: Item) -> Favori:
        favori = Favori(user_id=user_id, item_id=item.id, item=item)
        self.db.add(favori)
        self.db.flush()
        return favori

    def delete(self, favori: Favori) -> None:
        self.db.delete(favori)
        self.db.flush()

    def set_alert_active(self, favori: Favori, active: bool) -> Favori:
        favori.alerte_active = active
        self.db.flush()
        return favori

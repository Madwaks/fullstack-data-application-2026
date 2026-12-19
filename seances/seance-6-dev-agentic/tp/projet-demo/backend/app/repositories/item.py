from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.item import Item
from app.schemas.item import ItemCreate, ItemUpdate


class ItemRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, item_id: int) -> Item | None:
        stmt = select(Item).options(joinedload(Item.owner)).where(Item.id == item_id)
        return self.db.scalar(stmt)

    def get_for_update(self, item_id: int) -> Item | None:
        stmt = (
            select(Item)
            .where(Item.id == item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.db.scalar(stmt)

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        q: str | None = None,
        disponible: bool | None = None,
        owner_id: int | None = None,
    ) -> list[Item]:
        stmt = select(Item).options(joinedload(Item.owner))
        if q:
            stmt = stmt.where(Item.titre.ilike(f"%{q}%"))
        if disponible is not None:
            stmt = stmt.where(Item.disponible == disponible)
        if owner_id is not None:
            stmt = stmt.where(Item.owner_id == owner_id)
        stmt = stmt.order_by(Item.id.asc()).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def add(self, data: ItemCreate, owner_id: int) -> Item:
        item = Item(**data.model_dump(), owner_id=owner_id)
        self.db.add(item)
        self.db.flush()
        self.db.refresh(item)
        return item

    def update(self, item: Item, data: ItemUpdate) -> Item:
        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(item, field, value)
        self.db.flush()
        self.db.refresh(item)
        return item

    def delete(self, item: Item) -> None:
        self.db.delete(item)
        self.db.flush()
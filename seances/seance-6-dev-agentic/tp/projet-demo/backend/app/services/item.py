from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.item import Item
from app.repositories.item import ItemRepository
from app.schemas.item import ItemCreate, ItemUpdate


class ItemService:
    def __init__(self, db: Session) -> None:
        self.repo = ItemRepository(db)

    def get_item(self, item_id: int) -> Item:
        item = self.repo.get(item_id)
        if item is None:
            raise NotFoundError(f"Item {item_id} introuvable")
        return item

    def list_items(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
        q: str | None = None,
        disponible: bool | None = None,
        owner_id: int | None = None,
    ) -> list[Item]:
        return self.repo.list(
            skip=skip,
            limit=limit,
            q=q,
            disponible=disponible,
            owner_id=owner_id,
        )

    def create_item(self, data: ItemCreate, owner_id: int) -> Item:
        return self.repo.add(data, owner_id=owner_id)

    def update_item(self, item_id: int, data: ItemUpdate, user_id: int) -> Item:
        item = self.get_item(item_id)
        if item.owner_id != user_id:
            raise ForbiddenError("Vous n'êtes pas le propriétaire de cet objet")
        return self.repo.update(item, data)

    def delete_item(self, item_id: int, user_id: int) -> None:
        item = self.get_item(item_id)
        if item.owner_id != user_id:
            raise ForbiddenError("Vous n'êtes pas le propriétaire de cet objet")
        self.repo.delete(item)
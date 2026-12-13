from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ForbiddenError
from app.models.item import Item
from app.models.user import User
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
    ) -> list[Item]:
        return self.repo.list(skip=skip, limit=limit, q=q, disponible=disponible)

    def create_item(self, data: ItemCreate, owner_id: int) -> Item:
        return self.repo.add(data, owner_id=owner_id)

    def update_item(self, item_id: int, data: ItemUpdate, current_user: User) -> Item:
        item = self.get_item(item_id)
        if item.owner_id != current_user.id and current_user.role != "admin":
            raise ForbiddenError(f"Vous n'êtes pas autorisé à modifier cet item")
        return self.repo.update(item, data)

    def delete_item(self, item_id: int, current_user: User) -> None:
        item = self.get_item(item_id)
        if item.owner_id != current_user.id and current_user.role != "admin":
            raise ForbiddenError(f"Vous n'êtes pas autorisé à supprimer cet item")
        self.repo.delete(item)
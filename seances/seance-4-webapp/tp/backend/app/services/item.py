from app.core.exceptions import Forbidden, NotFound
from app.models import Item
from app.repositories.avis import AvisRepository
from app.repositories.item import ItemRepository


class ItemService:
    def __init__(self, db):
        self.db = db
        self.repository = ItemRepository(db)

    def get(self, item_id):
        item = self.repository.get(item_id)
        if item is None:
            raise NotFound(f"Item {item_id} introuvable")
        return item

    def detail(self, item_id):
        item = self.get(item_id)
        average, count = AvisRepository(self.db).lender_rating(item.owner_id)
        return item, average, count

    def list(self, **filters):
        return self.repository.list(**filters)

    def create(self, payload, *, current_user_id):
        return self.repository.add(Item(**payload.model_dump(), owner_id=current_user_id))

    def owned_item(self, item_id, current_user_id):
        item = self.get(item_id)
        if item.owner_id != current_user_id:
            raise Forbidden("Vous n'êtes pas le propriétaire de ce matériel.")
        return item

    def update(self, item_id, payload, *, current_user_id, replace=False):
        item = self.owned_item(item_id, current_user_id)
        for name, value in payload.model_dump(exclude_unset=not replace).items():
            setattr(item, name, value)
        self.db.flush()
        return item

    def delete(self, item_id, *, current_user_id):
        self.repository.delete(self.owned_item(item_id, current_user_id))

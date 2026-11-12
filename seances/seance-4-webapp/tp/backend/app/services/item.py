from app.repositories.user import UserRepository
from app.core.exceptions import NotFound
from app.models import Item
from app.repositories.item import ItemRepository

class ItemService:
    def __init__(self, db):
        self.db = db
        self.repository = ItemRepository(db)

    def get(self, item_id):
        item = self.repository.get(item_id)
        if item is None:
            raise NotFound(f'Item {item_id} introuvable')
        return item

    def list(self, **filters):
        return self.repository.list(**filters)

    def check_owner(self, owner_id):
        if UserRepository(self.db).get(owner_id) is None:
            raise NotFound(f'Propriétaire {owner_id} introuvable')

    def create(self, payload):
        self.check_owner(payload.owner_id)
        return self.repository.add(Item(**payload.model_dump()))

    def update(self, item_id, payload, *, replace=False):
        item = self.get(item_id)
        values = payload.model_dump(exclude_unset=not replace)
        if 'owner_id' in values:
            self.check_owner(values['owner_id'])
        for name, value in values.items():
            setattr(item, name, value)
        self.db.flush()
        if 'owner_id' in values:
            self.db.expire(item, ['owner'])
        return item

    def delete(self, item_id):
        self.repository.delete(self.get(item_id))

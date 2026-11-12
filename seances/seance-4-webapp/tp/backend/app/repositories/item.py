from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.models import Item

class ItemRepository:
    def __init__(self, db):
        self.db = db

    def get(self, item_id, *, lock=False):
        statement = select(Item).where(Item.id == item_id)
        if lock:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def list(self, skip=0, limit=20, q=None, disponible=None):
        statement = select(Item).options(joinedload(Item.owner)).order_by(Item.id)
        if q is not None:
            statement = statement.where(Item.titre.icontains(q, autoescape=True))
        if disponible is not None:
            statement = statement.where(Item.disponible == disponible)
        return list(self.db.scalars(statement.offset(skip).limit(limit)))

    def add(self, item):
        self.db.add(item)
        self.db.flush()
        return item

    def delete(self, item):
        self.db.delete(item)
        self.db.flush()

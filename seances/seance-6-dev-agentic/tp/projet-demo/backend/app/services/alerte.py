from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.alerte_disponibilite import AlerteDisponibilite
from app.repositories.alerte_disponibilite import (
    AlerteDisponibiliteRepository,
)
from app.repositories.favori import FavoriRepository
from app.repositories.item import ItemRepository


class AlerteService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AlerteDisponibiliteRepository(db)
        self.favori_repo = FavoriRepository(db)
        self.item_repo = ItemRepository(db)

    def list_alertes(self, user_id: int) -> list[AlerteDisponibilite]:
        return self.repo.list_by_user(user_id)

    def mark_as_read(self, alerte_id: int, user_id: int) -> AlerteDisponibilite:
        alerte = self.repo.get_by_id_for_user(alerte_id, user_id)
        if alerte is None:
            raise NotFoundError("Cette alerte est introuvable")
        return self.repo.mark_as_read(alerte)

    def notify_item_available(self, item_id: int) -> int:
        item = self.item_repo.get_for_update(item_id)
        if item is None:
            raise NotFoundError(f"Objet {item_id} introuvable")

        favoris = self.favori_repo.list_active_for_item_for_update(item_id)
        for favori in favoris:
            favori.alerte_active = False
            self.repo.add_for_favori(favori.id)
        self.db.flush()
        return len(favoris)

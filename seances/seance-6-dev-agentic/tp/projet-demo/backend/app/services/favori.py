from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.favori import Favori
from app.repositories.favori import FavoriRepository
from app.repositories.item import ItemRepository


class FavoriService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = FavoriRepository(db)
        self.item_repo = ItemRepository(db)

    def list_favoris(self, user_id: int) -> list[Favori]:
        return self.repo.list_by_user(user_id)

    def add_favori(self, item_id: int, user_id: int) -> Favori:
        item = self.item_repo.get(item_id)
        if item is None:
            raise NotFoundError(f"Objet {item_id} introuvable")
        if item.owner_id == user_id:
            raise ForbiddenError("Un propriétaire ne peut pas mettre son objet en favori")
        if self.repo.get_by_user_and_item(user_id, item_id) is not None:
            raise ConflictError("Cet objet est déjà dans vos favoris")

        try:
            with self.db.begin_nested():
                return self.repo.add(user_id, item)
        except IntegrityError as exc:
            diagnostic = getattr(exc.orig, "diag", None)
            constraint_name = getattr(diagnostic, "constraint_name", None)
            if constraint_name != "uq_favoris_user_id_item_id":
                raise
            raise ConflictError("Cet objet est déjà dans vos favoris") from exc

    def remove_favori(self, item_id: int, user_id: int) -> None:
        favori = self.repo.get_by_user_and_item(user_id, item_id)
        if favori is None:
            raise NotFoundError("Ce favori est introuvable")
        self.repo.delete(favori)

    def set_alert_active(
        self,
        item_id: int,
        user_id: int,
        active: bool,
    ) -> Favori:
        item = self.item_repo.get(item_id)
        if item is None:
            raise NotFoundError(f"Objet {item_id} introuvable")
        if item.owner_id == user_id:
            raise ForbiddenError("Un propriétaire ne peut pas activer une alerte sur son objet")

        favori = self.repo.get_by_user_and_item(user_id, item_id)
        if favori is None:
            raise NotFoundError("Cet objet doit être dans vos favoris pour activer une alerte")
        return self.repo.set_alert_active(favori, active)

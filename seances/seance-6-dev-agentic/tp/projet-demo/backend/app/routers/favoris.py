from fastapi import APIRouter, Path, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.favori import AlerteActivation, FavoriRead
from app.services.favori import FavoriService

router = APIRouter(tags=["favoris"])


@router.get("/favoris", response_model=list[FavoriRead])
def list_favoris(
    db: DbSession,
    current_user: CurrentUser,
) -> list[FavoriRead]:
    return FavoriService(db).list_favoris(current_user.id)


@router.post(
    "/items/{item_id}/favoris",
    response_model=FavoriRead,
    status_code=status.HTTP_201_CREATED,
)
def add_favori(
    db: DbSession,
    current_user: CurrentUser,
    item_id: int = Path(ge=1),
) -> FavoriRead:
    return FavoriService(db).add_favori(item_id, current_user.id)


@router.delete(
    "/items/{item_id}/favoris",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_favori(
    db: DbSession,
    current_user: CurrentUser,
    item_id: int = Path(ge=1),
) -> None:
    FavoriService(db).remove_favori(item_id, current_user.id)


@router.put(
    "/items/{item_id}/favoris/alerte",
    response_model=FavoriRead,
)
def set_favori_alert(
    payload: AlerteActivation,
    db: DbSession,
    current_user: CurrentUser,
    item_id: int = Path(ge=1),
) -> FavoriRead:
    return FavoriService(db).set_alert_active(
        item_id,
        current_user.id,
        payload.active,
    )

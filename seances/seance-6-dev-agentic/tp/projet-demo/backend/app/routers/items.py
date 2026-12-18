from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.item import ItemCreate, ItemRead, ItemUpdate
from app.services.item import ItemService

router = APIRouter(prefix="/items", tags=["items"])


@router.post("", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> ItemRead:
    return ItemService(db).create_item(payload, owner_id=current_user.id)


@router.get("", response_model=list[ItemRead])
def list_items(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    q: str | None = None,
    disponible: bool | None = None,
    owner_id: int | None = Query(default=None, ge=1),
) -> list[ItemRead]:
    return ItemService(db).list_items(
        skip=skip,
        limit=limit,
        q=q,
        disponible=disponible,
        owner_id=owner_id,
    )


@router.get("/{item_id}", response_model=ItemRead)
def get_item(item_id: int, db: DbSession) -> ItemRead:
    return ItemService(db).get_item(item_id)


@router.patch("/{item_id}", response_model=ItemRead)
def update_item(
    item_id: int,
    payload: ItemUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> ItemRead:
    return ItemService(db).update_item(item_id, payload, user_id=current_user.id)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    item_id: int,
    db: DbSession,
    current_user: CurrentUser,
) -> None:
    ItemService(db).delete_item(item_id, user_id=current_user.id)
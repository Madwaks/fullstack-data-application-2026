# from fastapi import APIRouter, HTTPException, Path, Query, Response

# from app.schemas.item import ItemCreate, ItemRead, ItemUpdate

# router = APIRouter(prefix="/items", tags=["items"])
# FAKE_DB: dict[int, dict] = {}


# @router.post("", response_model=ItemRead, status_code=201)
# def create_item(payload: ItemCreate):
#     new_id = max(FAKE_DB.keys(), default=0) + 1
#     item = {"id": new_id, **payload.model_dump()}
#     FAKE_DB[new_id] = item

#     return item


# @router.get("", response_model=list[ItemRead])
# def list_items(
#     skip: int = Query(default=0, ge=0),
#     limit: int = Query(default=20, ge=1, le=100),
#     q: str | None = None,
#     disponible: bool | None = None,
# ):
#     items = list(FAKE_DB.values())

#     if q is not None:
#         items = [
#             item
#             for item in items
#             if q.lower() in item["titre"].lower()
#             or (
#                 item["description"] is not None
#                 and q.lower() in item["description"].lower()
#             )
#         ]

#     if disponible is not None:
#         items = [
#             item
#             for item in items
#             if item["disponible"] == disponible
#         ]

#     return items[skip:skip + limit]


# @router.get("/{item_id}", response_model=ItemRead)
# def get_item(item_id: int = Path(ge=1)):
#     item = FAKE_DB.get(item_id)

#     if item is None:
#         raise HTTPException(
#             status_code=404,
#             detail=f"Item {item_id} introuvable"
#         )

#     return item


# @router.put("/{item_id}", response_model=ItemRead)
# def update_item(
#     item_id: int = Path(ge=1),
#     payload: ItemUpdate = ...,
# ):
#     item = FAKE_DB.get(item_id)

#     if item is None:
#         raise HTTPException(
#             status_code=404,
#             detail=f"Item {item_id} introuvable"
#         )

#     data = payload.model_dump()
#     item.update(data)

#     return item


# @router.patch("/{item_id}", response_model=ItemRead)
# def patch_item(
#     item_id: int = Path(ge=1),
#     payload: ItemUpdate = ...,
# ):
#     item = FAKE_DB.get(item_id)

#     if item is None:
#         raise HTTPException(
#             status_code=404,
#             detail=f"Item {item_id} introuvable"
#         )

#     data = payload.model_dump(exclude_unset=True)
#     item.update(data)

#     return item


# @router.delete("/{item_id}", status_code=204, response_class=Response)
# def delete_item(item_id: int = Path(ge=1)):
#     if item_id not in FAKE_DB:
#         raise HTTPException(
#             status_code=404,
#             detail=f"Item {item_id} introuvable"
#         )

#     del FAKE_DB[item_id]

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.item import ItemCreate, ItemRead, ItemUpdate
from app.services.item import ItemService

router = APIRouter(prefix="/items", tags=["items"])


@router.post("", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate, db: DbSession, current_user: CurrentUser) -> ItemRead:
    return ItemService(db).create_item(payload, owner_id=current_user.id)


@router.get("", response_model=list[ItemRead])
def list_items(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    q: str | None = None,
    disponible: bool | None = None,
) -> list[ItemRead]:
    return ItemService(db).list_items(skip=skip, limit=limit, q=q, disponible=disponible)


@router.get("/{item_id}", response_model=ItemRead)
def get_item(item_id: int, db: DbSession) -> ItemRead:
    return ItemService(db).get_item(item_id)


@router.patch("/{item_id}", response_model=ItemRead)
def update_item(item_id: int, payload: ItemUpdate, db: DbSession, current_user: CurrentUser) -> ItemRead:
    return ItemService(db).update_item(item_id, payload, current_user=current_user)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, db: DbSession, current_user: CurrentUser) -> None:
    ItemService(db).delete_item(item_id, current_user=current_user)
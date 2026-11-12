from fastapi import APIRouter, Path, Query, Response
from app.api.deps import DbSession
from app.schemas.item import ItemCreate, ItemRead, ItemUpdate
from app.services.item import ItemService

router = APIRouter(prefix='/items', tags=['items'])

@router.get('', response_model=list[ItemRead])
def list_items(db: DbSession, skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
               q: str | None = None, disponible: bool | None = None):
    return ItemService(db).list(skip=skip, limit=limit, q=q, disponible=disponible)

@router.post('', response_model=ItemRead, status_code=201)
def create_item(payload: ItemCreate, db: DbSession):
    return ItemService(db).create(payload)

@router.get('/{item_id}', response_model=ItemRead)
def get_item(db: DbSession, item_id: int = Path(ge=1)):
    return ItemService(db).get(item_id)

@router.put('/{item_id}', response_model=ItemRead)
def replace_item(payload: ItemCreate, db: DbSession, item_id: int = Path(ge=1)):
    return ItemService(db).update(item_id, payload, replace=True)

@router.patch('/{item_id}', response_model=ItemRead)
def update_item(payload: ItemUpdate, db: DbSession, item_id: int = Path(ge=1)):
    return ItemService(db).update(item_id, payload)

@router.delete('/{item_id}', status_code=204, response_class=Response)
def delete_item(db: DbSession, item_id: int = Path(ge=1)):
    ItemService(db).delete(item_id)
    return Response(status_code=204)

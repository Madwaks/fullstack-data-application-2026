from fastapi import APIRouter, Path, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.avis import AvisCreate, AvisListRead, AvisRead
from app.services.avis import AvisService

router = APIRouter(tags=["avis"])


@router.post(
    "/reservations/{reservation_id}/avis",
    response_model=AvisRead,
    status_code=status.HTTP_201_CREATED,
)
def create_avis(
    payload: AvisCreate,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> AvisRead:
    return AvisService(db).create_avis(
        reservation_id,
        payload,
        user_id=current_user.id,
    )


@router.get(
    "/items/{item_id}/avis",
    response_model=AvisListRead,
)
def get_avis_by_item(
    db: DbSession,
    item_id: int = Path(ge=1),
) -> AvisListRead:
    return AvisService(db).get_avis_by_item(item_id)

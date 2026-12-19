from fastapi import APIRouter, Path

from app.api.deps import CurrentUser, DbSession
from app.schemas.alerte import AlerteRead
from app.services.alerte import AlerteService

router = APIRouter(prefix="/alertes", tags=["alertes"])


@router.get("", response_model=list[AlerteRead])
def list_alertes(
    db: DbSession,
    current_user: CurrentUser,
) -> list[AlerteRead]:
    return AlerteService(db).list_alertes(current_user.id)


@router.patch("/{alerte_id}/lue", response_model=AlerteRead)
def mark_alerte_as_read(
    db: DbSession,
    current_user: CurrentUser,
    alerte_id: int = Path(ge=1),
) -> AlerteRead:
    return AlerteService(db).mark_as_read(alerte_id, current_user.id)

from fastapi import APIRouter, Path, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.prolongation_pret import ProlongationCreate, ProlongationRead
from app.services.prolongation_pret import ProlongationService

router = APIRouter(tags=["prolongations"])


@router.post(
    "/reservations/{reservation_id}/prolongations",
    response_model=ProlongationRead,
    status_code=status.HTTP_201_CREATED,
)
def request_prolongation(
    payload: ProlongationCreate,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> ProlongationRead:
    return ProlongationService(db).request_extension(
        reservation_id,
        payload,
        user_id=current_user.id,
    )


@router.get(
    "/reservations/{reservation_id}/prolongations",
    response_model=list[ProlongationRead],
)
def list_prolongations(
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> list[ProlongationRead]:
    return ProlongationService(db).list_for_reservation(
        reservation_id,
        user_id=current_user.id,
    )


@router.post(
    "/prolongations/{prolongation_id}/accepter",
    response_model=ProlongationRead,
)
def accept_prolongation(
    db: DbSession,
    current_user: CurrentUser,
    prolongation_id: int = Path(ge=1),
) -> ProlongationRead:
    return ProlongationService(db).accept(
        prolongation_id,
        user_id=current_user.id,
    )


@router.post(
    "/prolongations/{prolongation_id}/refuser",
    response_model=ProlongationRead,
)
def refuse_prolongation(
    db: DbSession,
    current_user: CurrentUser,
    prolongation_id: int = Path(ge=1),
) -> ProlongationRead:
    return ProlongationService(db).refuse(
        prolongation_id,
        user_id=current_user.id,
    )

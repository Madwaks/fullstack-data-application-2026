from fastapi import APIRouter, Path, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.passation import PassationCodePayload, PassationRead
from app.schemas.reservation import ReservationCreate, ReservationRead, ReservationUpdate
from app.services.passation import PassationService
from app.services.reservation import ReservationService

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.get(
    "/{reservation_id}/passation",
    response_model=PassationRead,
    response_model_exclude_none=True,
)
def get_passation(
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> PassationRead:
    return PassationService(db).get_passation(reservation_id, current_user.id)


@router.post(
    "/{reservation_id}/passation/retrait",
    response_model=PassationRead,
    response_model_exclude_none=True,
)
def validate_retrait(
    payload: PassationCodePayload,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> PassationRead:
    return PassationService(db).validate_retrait(
        reservation_id,
        current_user.id,
        payload.code,
    )


@router.post(
    "/{reservation_id}/passation/restitution",
    response_model=PassationRead,
    response_model_exclude_none=True,
)
def validate_restitution(
    payload: PassationCodePayload,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> PassationRead:
    return PassationService(db).validate_restitution(
        reservation_id,
        current_user.id,
        payload.code,
    )


@router.post("", response_model=ReservationRead, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> ReservationRead:
    return ReservationService(db).create_reservation(
        payload, borrower_id=current_user.id
    )


@router.get("", response_model=list[ReservationRead])
def list_reservations(
    db: DbSession,
    current_user: CurrentUser,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    item_id: int | None = Query(default=None, ge=1),
    borrower_id: int | None = Query(default=None, ge=1),
) -> list[ReservationRead]:
    return ReservationService(db).list_reservations(
        skip=skip,
        limit=limit,
        item_id=item_id,
        borrower_id=borrower_id,
        user_id=current_user.id,
    )


@router.get("/{reservation_id}", response_model=ReservationRead)
def get_reservation(
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> ReservationRead:
    return ReservationService(db).get_reservation(
        reservation_id, user_id=current_user.id
    )


@router.post("/{reservation_id}/annuler", response_model=ReservationRead)
def cancel_reservation(
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> ReservationRead:
    return ReservationService(db).cancel_reservation(
        reservation_id, user_id=current_user.id
    )


@router.post("/{reservation_id}/terminer", response_model=ReservationRead)
def complete_reservation(
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> ReservationRead:
    return ReservationService(db).complete_reservation(
        reservation_id, user_id=current_user.id
    )


@router.patch("/{reservation_id}", response_model=ReservationRead)
def patch_reservation(
    payload: ReservationUpdate,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> ReservationRead:
    return ReservationService(db).cancel_reservation(
        reservation_id, user_id=current_user.id
    )
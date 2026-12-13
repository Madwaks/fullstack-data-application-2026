from fastapi import APIRouter, Path, Query, status, Depends

from app.api.deps import DbSession, get_current_user
from app.schemas.reservation import ReservationCreate, ReservationRead, ReservationUpdate
from app.services.reservation import ReservationService

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.post("", response_model=ReservationRead, status_code=status.HTTP_201_CREATED)
def create_reservation(payload: ReservationCreate, db: DbSession, current_user: int = Depends(get_current_user)) -> ReservationRead:
    return ReservationService(db).create_reservation(payload, borrower_id=current_user.id)


@router.get("", response_model=list[ReservationRead])
def list_reservations(
    db: DbSession,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    item_id: int | None = Query(default=None, ge=1),
    borrower_id: int | None = Query(default=None, ge=1),
) -> list[ReservationRead]:
    return ReservationService(db).list_reservations(
        skip=skip, limit=limit, item_id=item_id, borrower_id=borrower_id
    )


@router.get("/{reservation_id}", response_model=ReservationRead)
def get_reservation(
    db: DbSession,
    reservation_id: int = Path(ge=1),
) -> ReservationRead:
    return ReservationService(db).get_reservation(reservation_id)


@router.post("/{reservation_id}/annuler", response_model=ReservationRead)
def cancel_reservation(
    db: DbSession,
    reservation_id: int = Path(ge=1),current_user: int = Depends(get_current_user)
) -> ReservationRead:
    return ReservationService(db).cancel_reservation(reservation_id, current_user)

@router.patch("/{reservation_id}", response_model=ReservationRead)
def patch_reservation(
    payload: ReservationUpdate,
    db: DbSession,
    reservation_id: int = Path(ge=1),
    current_user: int = Depends(get_current_user)
) -> ReservationRead:
    return ReservationService(db).cancel_reservation(reservation_id, current_user)
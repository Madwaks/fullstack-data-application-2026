from fastapi import APIRouter, Path, Query
from app.api.deps import CurrentUser, DbSession
from app.schemas.avis import AvisCreate, AvisRead
from app.schemas.reservation import ReservationCreate, ReservationListEntry, ReservationRead, ReservationUpdate
from app.services.avis import AvisService
from app.services.reservation import ReservationService

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.post("", response_model=ReservationRead, status_code=201)
def create_reservation(payload: ReservationCreate, current_user: CurrentUser, db: DbSession):
    return ReservationService(db).create(payload, current_user_id=current_user.id)


@router.get("", response_model=list[ReservationListEntry])
def list_reservations(current_user: CurrentUser, db: DbSession, item_id: int | None = Query(None, ge=1),
                      skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return ReservationService(db).list(current_user_id=current_user.id, item_id=item_id, skip=skip, limit=limit)


@router.get("/{reservation_id}", response_model=ReservationRead)
def get_reservation(current_user: CurrentUser, db: DbSession, reservation_id: int = Path(ge=1)):
    return ReservationService(db).get(reservation_id, current_user_id=current_user.id)


@router.patch("/{reservation_id}", response_model=ReservationRead)
def update_reservation(payload: ReservationUpdate, current_user: CurrentUser, db: DbSession,
                       reservation_id: int = Path(ge=1)):
    return ReservationService(db).cancel(reservation_id, current_user_id=current_user.id)


@router.post("/{reservation_id}/annuler", response_model=ReservationRead, deprecated=True)
def cancel_reservation(current_user: CurrentUser, db: DbSession, reservation_id: int = Path(ge=1)):
    return ReservationService(db).cancel(reservation_id, current_user_id=current_user.id)


@router.post("/{reservation_id}/complete", response_model=ReservationRead)
def complete_reservation(current_user: CurrentUser, db: DbSession, reservation_id: int = Path(ge=1)):
    return ReservationService(db).complete(reservation_id, current_user_id=current_user.id)


@router.post("/{reservation_id}/avis", response_model=AvisRead, status_code=201)
def create_review(payload: AvisCreate, current_user: CurrentUser, db: DbSession,
                  reservation_id: int = Path(ge=1)):
    return AvisService(db).create(
        reservation_id, current_user_id=current_user.id, note=payload.note, commentaire=payload.commentaire
    )

from fastapi import APIRouter, Path, Query
from app.api.deps import DbSession
from app.schemas.reservation import ReservationCreate, ReservationRead, ReservationUpdate
from app.services.reservation import ReservationService

router = APIRouter(prefix='/reservations', tags=['reservations'])

@router.post('', response_model=ReservationRead, status_code=201)
def create_reservation(payload: ReservationCreate, db: DbSession):
    return ReservationService(db).create(payload)

@router.get('', response_model=list[ReservationRead])
def list_reservations(db: DbSession, item_id: int | None = Query(None, ge=1),
                      skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    return ReservationService(db).list(item_id=item_id, skip=skip, limit=limit)

@router.get('/{reservation_id}', response_model=ReservationRead)
def get_reservation(db: DbSession, reservation_id: int = Path(ge=1)):
    return ReservationService(db).get(reservation_id)

@router.patch('/{reservation_id}', response_model=ReservationRead)
def update_reservation(payload: ReservationUpdate, db: DbSession, reservation_id: int = Path(ge=1)):
    return ReservationService(db).cancel(reservation_id)

@router.post('/{reservation_id}/annuler', response_model=ReservationRead, deprecated=True)
def cancel_reservation(db: DbSession, reservation_id: int = Path(ge=1)):
    return ReservationService(db).cancel(reservation_id)

from fastapi import APIRouter, Path, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.etat_des_lieux import (
    EtatDesLieuxDepartCreate,
    EtatDesLieuxRead,
    EtatDesLieuxRetourCreate,
    EtatsDesLieuxReservationRead,
    LitigeReponseCreate,
)
from app.services.etat_des_lieux import EtatDesLieuxService

router = APIRouter(prefix="/reservations", tags=["etats-des-lieux"])


@router.post(
    "/{reservation_id}/etats-des-lieux/depart",
    response_model=EtatDesLieuxRead,
    status_code=status.HTTP_201_CREATED,
)
def create_depart(
    payload: EtatDesLieuxDepartCreate,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> EtatDesLieuxRead:
    return EtatDesLieuxService(db).create_depart(
        reservation_id,
        payload,
        user_id=current_user.id,
    )


@router.post(
    "/{reservation_id}/etats-des-lieux/retour",
    response_model=EtatDesLieuxRead,
    status_code=status.HTTP_201_CREATED,
)
def create_retour(
    payload: EtatDesLieuxRetourCreate,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> EtatDesLieuxRead:
    return EtatDesLieuxService(db).create_retour(
        reservation_id,
        payload,
        user_id=current_user.id,
    )


@router.post(
    "/{reservation_id}/litige/reponse",
    response_model=EtatDesLieuxRead,
    status_code=status.HTTP_201_CREATED,
)
def create_litige_reponse(
    payload: LitigeReponseCreate,
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> EtatDesLieuxRead:
    return EtatDesLieuxService(db).add_litige_reponse(
        reservation_id,
        payload,
        user_id=current_user.id,
    )


@router.get(
    "/{reservation_id}/etats-des-lieux",
    response_model=EtatsDesLieuxReservationRead,
)
def get_etats_des_lieux(
    db: DbSession,
    current_user: CurrentUser,
    reservation_id: int = Path(ge=1),
) -> EtatsDesLieuxReservationRead:
    return EtatDesLieuxService(db).get_etats_des_lieux(
        reservation_id,
        user_id=current_user.id,
    )

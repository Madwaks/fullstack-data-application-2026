from fastapi import APIRouter, Path, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.demande_urgente import DemandeUrgenteCreate, DemandeUrgenteRead
from app.schemas.proposition_pret import PropositionPretCreate, PropositionPretRead
from app.services.demande_urgente import DemandeUrgenteService

router = APIRouter(tags=["demandes-urgentes"])


@router.get("/demandes", response_model=list[DemandeUrgenteRead])
def list_demandes(
    db: DbSession,
    current_user: CurrentUser,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[DemandeUrgenteRead]:
    return DemandeUrgenteService(db).list_demandes(skip=skip, limit=limit)


@router.post(
    "/demandes",
    response_model=DemandeUrgenteRead,
    status_code=status.HTTP_201_CREATED,
)
def create_demande(
    payload: DemandeUrgenteCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> DemandeUrgenteRead:
    return DemandeUrgenteService(db).create_demande(
        payload,
        demandeur_id=current_user.id,
    )


@router.get("/demandes/{demande_id}", response_model=DemandeUrgenteRead)
def get_demande(
    db: DbSession,
    current_user: CurrentUser,
    demande_id: int = Path(ge=1),
) -> DemandeUrgenteRead:
    return DemandeUrgenteService(db).get_demande(demande_id)


@router.post(
    "/demandes/{demande_id}/annuler",
    response_model=DemandeUrgenteRead,
)
def cancel_demande(
    db: DbSession,
    current_user: CurrentUser,
    demande_id: int = Path(ge=1),
) -> DemandeUrgenteRead:
    return DemandeUrgenteService(db).cancel_demande(
        demande_id,
        user_id=current_user.id,
    )


@router.post(
    "/demandes/{demande_id}/propositions",
    response_model=PropositionPretRead,
    status_code=status.HTTP_201_CREATED,
)
def create_proposition(
    payload: PropositionPretCreate,
    db: DbSession,
    current_user: CurrentUser,
    demande_id: int = Path(ge=1),
) -> PropositionPretRead:
    return DemandeUrgenteService(db).create_proposition(
        demande_id,
        payload,
        preteur_id=current_user.id,
    )


@router.post(
    "/propositions/{proposition_id}/accepter",
    response_model=PropositionPretRead,
)
def accept_proposition(
    db: DbSession,
    current_user: CurrentUser,
    proposition_id: int = Path(ge=1),
) -> PropositionPretRead:
    return DemandeUrgenteService(db).accept_proposition(
        proposition_id,
        demandeur_id=current_user.id,
    )

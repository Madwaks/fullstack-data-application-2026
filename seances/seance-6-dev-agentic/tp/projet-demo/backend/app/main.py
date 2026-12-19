from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import DbSession
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidPassationCodeError,
    LockedError,
    InvalidInputError,
    NotFoundError,
)
from app.routers.avis import router as avis_router
from app.routers.alertes import router as alertes_router
from app.routers.demandes_urgentes import router as demandes_urgentes_router
from app.routers.etats_des_lieux import router as etats_des_lieux_router
from app.routers.favoris import router as favoris_router
from app.routers.items import router as items_router
from app.routers.prolongations import router as prolongations_router
from app.routers.reservations import router as reservations_router
from app.routers.auth import router as auth_router

app = FastAPI(title="GearShare API")


@app.exception_handler(InvalidInputError)
async def invalid_input_handler(_: Request, exc: InvalidInputError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.message},
    )


@app.exception_handler(NotFoundError)
async def not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(ConflictError)
async def conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(ForbiddenError)
async def forbidden_handler(_: Request, exc: ForbiddenError) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": exc.message})


@app.exception_handler(LockedError)
async def locked_handler(_: Request, exc: LockedError) -> JSONResponse:
    return JSONResponse(status_code=423, content={"detail": exc.message})


@app.exception_handler(InvalidPassationCodeError)
async def invalid_passation_code_handler(
    _: Request, exc: InvalidPassationCodeError
) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": exc.message})


@app.get("/health")
def health(db: DbSession) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Base de données indisponible",
        ) from exc
    return {"status": "ok", "db": "ok"}


app.include_router(items_router)
app.include_router(demandes_urgentes_router)
app.include_router(reservations_router)
app.include_router(prolongations_router)
app.include_router(auth_router)
app.include_router(avis_router)
app.include_router(etats_des_lieux_router)
app.include_router(favoris_router)
app.include_router(alertes_router)
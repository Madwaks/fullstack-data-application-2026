from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession, credentials_error
from app.core.config import settings
from app.core.security import create_access_token
from app.schemas.user import TokenRead, UserCreate, UserRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=201)
def register(payload: UserCreate, db: DbSession):
    return AuthService(db).register(payload)


@router.post("/login", response_model=TokenRead)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = AuthService(db).authenticate(form.username, form.password)
    if user is None:
        raise credentials_error()
    return TokenRead(access_token=create_access_token(user.id),
                     expires_in=settings.jwt_expire_minutes * 60)


@router.get("/me", response_model=UserRead)
def me(current_user: CurrentUser):
    return current_user

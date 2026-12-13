from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from app.schemas.user import Token, UserCreate, UserRead
from app.services.auth import AuthService
from app.repositories.user import UserRepository
from app.api.deps import DbSession, CurrentUser
from app.core.security import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])

def get_auth_service(db: DbSession) -> AuthService:
    return AuthService(UserRepository(db))

@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserCreate,
    auth_service: AuthService = Depends(get_auth_service),
):
    return auth_service.register_user(payload)

@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    auth_service: AuthService = Depends(get_auth_service),
):
    user = auth_service.authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token, expiration = create_access_token(user.id)
    return Token(
        access_token=access_token, 
        token_type="bearer", 
        expires_in=expiration,
    )
    
@router.get("/me", response_model=UserRead)
def read_current_user(current_user: CurrentUser):
    return current_user
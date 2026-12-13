from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.user import User
from app.core.security import hash_password, verify_password
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate

class EmailAlreadyUsedError(HTTPException):
    def __init__(self, email: str) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"L'email {email} est déjà utilisé."
        )

class AuthService:
    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo
        
    def register_user(self, user_create: UserCreate) -> User:
        if self.user_repo.get_by_email(user_create.email) is not None:
            raise EmailAlreadyUsedError(f"L'email {user_create.email} est déjà utilisé.")
        
        hashed_password = hash_password(user_create.password)
        user = self.user_repo.create(
            email=user_create.email,
            display_name=user_create.display_name,
            password_hash=hashed_password
        )
        return user

    def authenticate_user(self, email: str, password: str) -> User | None:
        user = self.user_repo.get_by_email(email)
        if user is None or verify_password(password, user.password_hash) is False:
            return None
        
        return user
    
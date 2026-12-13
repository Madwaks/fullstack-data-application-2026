from sqlalchemy.orm import Session

from app.core.exceptions import EmailAlreadyExistsError
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate

_DUMMY_HASH = "pbkdf2_sha256$600000$00000000000000000000000000000000$0000000000000000000000000000000000000000000000000000000000000000"
class AuthService:
    def __init__(self, db: Session) -> None:
        self.repo = UserRepository(db)

    def register(self, payload: UserCreate) -> User:
        normalized_email = payload.email.strip().lower()
        if self.repo.get_by_email(normalized_email) is not None:
            raise EmailAlreadyExistsError("Un compte existe déjà avec cette adresse email")

        hashed = hash_password(payload.password)
        return self.repo.create(
            email=normalized_email,
            password_hash=hashed,
            display_name=payload.display_name.strip(),
        )
        
    def authenticate(self, email: str, password: str) -> User | None:
        normalized_email = email.strip().lower()
        user = self.repo.get_by_email(normalized_email)
        if user is None:
            verify_password(password, _DUMMY_HASH)
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user
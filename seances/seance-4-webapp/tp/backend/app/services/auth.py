from sqlalchemy.exc import IntegrityError

from app.core.exceptions import EmailAlreadyUsed
from app.core.security import hash_password, verify_password
from app.models import User
from app.repositories.user import UserRepository

# Unknown users still pay the normal password-verification cost.
DUMMY_HASH = hash_password("not-a-user-password")


class AuthService:
    def __init__(self, db):
        self.db = db
        self.users = UserRepository(db)

    def register(self, payload):
        if self.users.get_by_email(str(payload.email)) is not None:
            raise EmailAlreadyUsed("Cet email est déjà utilisé.")
        user = User(email=str(payload.email), display_name=payload.display_name,
                    password_hash=hash_password(payload.password.get_secret_value()))
        try:
            # A savepoint also handles simultaneous registrations of the same email.
            with self.db.begin_nested():
                return self.users.add(user)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise EmailAlreadyUsed("Cet email est déjà utilisé.") from exc
            raise

    def authenticate(self, email, password):
        user = self.users.get_by_email(email)
        valid = verify_password(password, user.password_hash if user else DUMMY_HASH)
        return user if user is not None and valid else None

from typing import Annotated
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
import jwt
from app.core.security import decode_access_token
from app.models import User
from app.repositories.user import UserRepository
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.exceptions import Conflict
from app.db.session import SessionLocal


def get_db():
    with SessionLocal() as session:
        try:
            yield session
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise Conflict('Opération incompatible avec les données existantes.') from exc
        except Exception:
            session.rollback()
            raise

DbSession = Annotated[Session, Depends(get_db)]


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def credentials_error():
    return HTTPException(status_code=401, detail="Authentification requise ou invalide.",
                         headers={"WWW-Authenticate": "Bearer"})


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User:
    if token is None:
        raise credentials_error()
    try:
        user_id = decode_access_token(token)
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise credentials_error() from None
    user = UserRepository(db).get(user_id)
    if user is None:
        raise credentials_error()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

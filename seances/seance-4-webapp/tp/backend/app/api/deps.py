from typing import Annotated
from fastapi import Depends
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

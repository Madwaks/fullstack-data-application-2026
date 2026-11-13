from sqlalchemy import select
from app.models import User


class UserRepository:
    def __init__(self, db):
        self.db = db

    def get(self, user_id):
        return self.db.get(User, user_id)

    def get_by_email(self, email):
        return self.db.scalar(select(User).where(User.email == email.strip().casefold()))

    def add(self, user):
        self.db.add(user)
        self.db.flush()
        return user

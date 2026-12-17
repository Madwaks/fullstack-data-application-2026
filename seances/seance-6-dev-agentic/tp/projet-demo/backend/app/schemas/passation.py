from datetime import datetime

from pydantic import BaseModel, Field


class PassationCodePayload(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class PassationRead(BaseModel):
    reservation_id: int
    code_retrait: str | None = None
    code_restitution: str | None = None
    tentatives_retrait: int
    tentatives_restitution: int
    retrait_valide_at: datetime | None
    restitution_valide_at: datetime | None

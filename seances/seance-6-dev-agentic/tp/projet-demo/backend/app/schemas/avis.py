from datetime import datetime

from pydantic import BaseModel, Field, StrictInt


class AvisCreate(BaseModel):
    note: StrictInt = Field(ge=1, le=5)
    commentaire: str | None = Field(default=None, max_length=500)


class AvisRead(BaseModel):
    id: int
    reservation_id: int
    note: int
    commentaire: str | None
    created_at: datetime
    auteur: str


class AvisListRead(BaseModel):
    moyenne: float | None
    nombre_avis: int
    avis: list[AvisRead]

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.item import ItemRead


class PropositionPretCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: int = Field(ge=1)
    message: str | None = None


class PropositionPretRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    demande_id: int
    item_id: int
    preteur_id: int
    message: str | None
    statut: Literal["en_attente", "acceptee", "declinee"]
    created_at: datetime
    item: ItemRead

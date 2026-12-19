from pydantic import BaseModel, ConfigDict, StrictBool

from app.schemas.item import ItemRead


class FavoriRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item: ItemRead
    alerte_active: bool


class AlerteActivation(BaseModel):
    active: StrictBool

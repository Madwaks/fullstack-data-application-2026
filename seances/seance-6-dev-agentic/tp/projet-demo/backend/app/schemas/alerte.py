from datetime import datetime

from pydantic import AliasPath, BaseModel, ConfigDict, Field

from app.schemas.item import ItemRead


class AlerteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item: ItemRead = Field(validation_alias=AliasPath("favori", "item"))
    created_at: datetime
    lue: bool

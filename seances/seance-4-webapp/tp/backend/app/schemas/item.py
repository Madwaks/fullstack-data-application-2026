from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator


def reject_boolean_price(value):
    if isinstance(value, bool):
        raise ValueError("tarif_jour must be a positive finite number, not a boolean")
    return value


DailyRate = Annotated[
    float,
    Field(gt=0, le=999999.99, multiple_of=0.01, allow_inf_nan=False),
    BeforeValidator(reject_boolean_price),
]


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owner_id: int = Field(ge=1)
    titre: str = Field(min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    tarif_jour: DailyRate
    disponible: bool = True


class ItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_id: int | None = Field(default=None, ge=1)
    titre: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    tarif_jour: DailyRate | None = None
    disponible: bool | None = None

    @field_validator("owner_id", "titre", "tarif_jour", "disponible")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class OwnerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    display_name: str


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    owner_id: int
    owner: OwnerRead
    id: int
    titre: str
    description: str | None
    tarif_jour: float
    disponible: bool

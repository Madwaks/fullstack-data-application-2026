from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
)


class ProlongationCreate(BaseModel):
    nouvelle_date_fin: date
    motif: str = Field(min_length=1, max_length=500)

    @field_validator("motif")
    @classmethod
    def strip_motif(cls, value: str) -> str:
        motif = value.strip()
        if not motif:
            raise ValueError("Le motif ne peut pas être vide")
        return motif


class ProlongationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reservation_id: int
    ancienne_date_fin: date
    nouvelle_date_fin: date
    motif: str
    statut: Literal["en_attente", "acceptee", "refusee"]
    created_at: datetime
    traitee_at: datetime | None
    reservation_date_debut: date = Field(
        validation_alias=AliasPath("reservation", "date_debut"),
        exclude=True,
    )
    tarif_jour: Decimal = Field(
        validation_alias=AliasPath("reservation", "item", "tarif_jour"),
        exclude=True,
    )

    @computed_field
    @property
    def total_avant(self) -> Decimal:
        jours = (self.ancienne_date_fin - self.reservation_date_debut).days
        return self.tarif_jour * jours

    @computed_field
    @property
    def total_propose(self) -> Decimal:
        jours = (self.nouvelle_date_fin - self.reservation_date_debut).days
        return self.tarif_jour * jours

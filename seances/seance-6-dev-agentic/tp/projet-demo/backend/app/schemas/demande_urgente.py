from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.proposition_pret import PropositionPretRead


class DemandeUrgenteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titre: str = Field(min_length=1, max_length=120)
    description: str | None = None
    date_debut: date
    date_fin: date
    budget_max_jour: Decimal = Field(gt=0, max_digits=8, decimal_places=2)

    @field_validator("titre", mode="before")
    @classmethod
    def strip_titre(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def check_dates(self) -> "DemandeUrgenteCreate":
        if self.date_fin <= self.date_debut:
            raise ValueError("La date de fin doit être strictement postérieure à la date de début")
        return self


class DemandeUrgenteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    demandeur_id: int
    titre: str
    description: str | None
    date_debut: date
    date_fin: date
    budget_max_jour: Decimal
    statut: Literal["ouverte", "satisfaite", "annulee"]
    created_at: datetime
    propositions: list[PropositionPretRead] = Field(default_factory=list)

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

EtatGeneral = Literal["neuf", "bon", "usure_normale", "endommage"]


class EtatDesLieuxDepartCreate(BaseModel):
    etat_general: EtatGeneral
    accessoires: list[str]
    observations: str | None = Field(default=None, max_length=500)


class EtatDesLieuxRetourCreate(BaseModel):
    etat_general: EtatGeneral
    accessoires: list[str]
    observations: str | None = Field(default=None, max_length=500)
    conforme: StrictBool
    motif_litige: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def require_motif_for_non_conformity(self) -> "EtatDesLieuxRetourCreate":
        if not self.conforme and (
            self.motif_litige is None or not self.motif_litige.strip()
        ):
            raise ValueError("Un motif est obligatoire si l'objet n'est pas conforme")
        return self


class LitigeReponseCreate(BaseModel):
    reponse_emprunteur: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def reject_blank_response(self) -> "LitigeReponseCreate":
        if not self.reponse_emprunteur.strip():
            raise ValueError("La réponse ne peut pas être vide")
        return self


class EtatDesLieuxRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type_etape: Literal["depart", "retour"]
    etat_general: EtatGeneral | None
    accessoires: list[str] | None
    observations: str | None
    conforme: bool | None
    motif_litige: str | None
    reponse_emprunteur: str | None
    created_at: datetime


class EtatsDesLieuxReservationRead(BaseModel):
    depart: EtatDesLieuxRead | None = None
    retour: EtatDesLieuxRead | None = None

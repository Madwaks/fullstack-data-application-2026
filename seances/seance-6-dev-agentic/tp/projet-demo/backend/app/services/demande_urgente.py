from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.demande_urgente import DemandeUrgente
from app.models.proposition_pret import PropositionPret
from app.repositories.demande_urgente import DemandeUrgenteRepository
from app.repositories.item import ItemRepository
from app.repositories.proposition_pret import PropositionPretRepository
from app.repositories.reservation import ReservationRepository
from app.schemas.demande_urgente import DemandeUrgenteCreate
from app.schemas.proposition_pret import PropositionPretCreate
from app.schemas.reservation import ReservationCreate
from app.services.reservation import ReservationService


class DemandeUrgenteService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.demande_repo = DemandeUrgenteRepository(db)
        self.proposition_repo = PropositionPretRepository(db)
        self.item_repo = ItemRepository(db)
        self.reservation_repo = ReservationRepository(db)

    def create_demande(
        self, data: DemandeUrgenteCreate, demandeur_id: int
    ) -> DemandeUrgente:
        return self.demande_repo.add(
            demandeur_id=demandeur_id,
            titre=data.titre,
            description=data.description,
            date_debut=data.date_debut,
            date_fin=data.date_fin,
            budget_max_jour=data.budget_max_jour,
        )

    def list_demandes(
        self, *, skip: int = 0, limit: int = 20
    ) -> list[DemandeUrgente]:
        return self.demande_repo.list_open(skip=skip, limit=limit)

    def get_demande(self, demande_id: int) -> DemandeUrgente:
        demande = self.demande_repo.get(demande_id)
        if demande is None:
            raise NotFoundError(f"Demande urgente {demande_id} introuvable")
        return demande

    def cancel_demande(self, demande_id: int, user_id: int) -> DemandeUrgente:
        demande = self.demande_repo.get_for_update(demande_id)
        if demande is None:
            raise NotFoundError(f"Demande urgente {demande_id} introuvable")
        if demande.demandeur_id != user_id:
            raise ForbiddenError("Seul le demandeur peut annuler cette demande")
        if demande.statut != "ouverte":
            raise ConflictError("Seule une demande ouverte peut être annulée")
        return self.demande_repo.update_status(demande, "annulee")

    def create_proposition(
        self,
        demande_id: int,
        data: PropositionPretCreate,
        preteur_id: int,
    ) -> PropositionPret:
        demande = self.demande_repo.get_for_update(demande_id)
        if demande is None:
            raise NotFoundError(f"Demande urgente {demande_id} introuvable")
        if demande.statut != "ouverte":
            raise ConflictError("Cette demande urgente n'est plus ouverte")
        if demande.demandeur_id == preteur_id:
            raise ForbiddenError("Le demandeur ne peut pas proposer un objet à sa demande")

        item = self.item_repo.get_for_update(data.item_id)
        if item is None:
            raise NotFoundError(f"Objet {data.item_id} introuvable")
        if item.owner_id != preteur_id:
            raise ForbiddenError("Vous ne pouvez proposer que vos propres objets")
        if not item.disponible:
            raise ConflictError("Cet objet n'est pas disponible à la location")
        if self.reservation_repo.has_overlap(
            item.id,
            demande.date_debut,
            demande.date_fin,
        ):
            raise ConflictError("Cet objet est déjà réservé sur ce créneau")

        try:
            with self.db.begin_nested():
                return self.proposition_repo.add(
                    demande_id=demande.id,
                    item_id=item.id,
                    preteur_id=preteur_id,
                    message=data.message,
                )
        except IntegrityError as exc:
            diagnostic = getattr(exc.orig, "diag", None)
            if (
                getattr(diagnostic, "constraint_name", None)
                == "uq_propositions_pret_demande_item"
            ):
                raise ConflictError(
                    "Cet objet a déjà été proposé pour cette demande"
                ) from exc
            raise

    def accept_proposition(
        self,
        proposition_id: int,
        demandeur_id: int,
    ) -> PropositionPret:
        existing = self.proposition_repo.get(proposition_id)
        if existing is None:
            raise NotFoundError(f"Proposition {proposition_id} introuvable")

        demande = self.demande_repo.get_for_update(existing.demande_id)
        if demande is None:
            raise NotFoundError(f"Demande urgente {existing.demande_id} introuvable")
        if demande.demandeur_id != demandeur_id:
            raise ForbiddenError("Seul le demandeur peut accepter une proposition")

        proposition = self.proposition_repo.get_for_update(proposition_id)
        if proposition is None:
            raise NotFoundError(f"Proposition {proposition_id} introuvable")
        if proposition.demande_id != demande.id:
            raise ConflictError("La proposition n'appartient plus à cette demande")
        if demande.statut != "ouverte":
            raise ConflictError("Cette demande urgente n'est plus ouverte")
        if proposition.statut != "en_attente":
            raise ConflictError("Cette proposition n'est plus en attente")

        ReservationService(self.db).create_reservation(
            ReservationCreate(
                item_id=proposition.item_id,
                date_debut=demande.date_debut,
                date_fin=demande.date_fin,
            ),
            borrower_id=demandeur_id,
        )

        for other in self.proposition_repo.list_for_demande(demande.id):
            if other.id == proposition.id:
                self.proposition_repo.update_status(other, "acceptee")
            elif other.statut == "en_attente":
                self.proposition_repo.update_status(other, "declinee")
        self.demande_repo.update_status(demande, "satisfaite")
        return proposition

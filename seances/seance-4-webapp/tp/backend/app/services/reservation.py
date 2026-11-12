from app.repositories.user import UserRepository
from app.core.exceptions import Conflict, NotFound
from app.models import Reservation
from app.repositories.item import ItemRepository
from app.repositories.reservation import ReservationRepository

class ReservationService:
    def __init__(self, db):
        self.db = db
        self.repository = ReservationRepository(db)

    def get(self, reservation_id):
        reservation = self.repository.get(reservation_id)
        if reservation is None:
            raise NotFound(f'Réservation {reservation_id} introuvable')
        return reservation

    def list(self, **filters):
        return self.repository.list(**filters)

    def create(self, payload):
        # Serialize booking checks for the same item, including concurrent requests.
        item = ItemRepository(self.db).get(payload.item_id, lock=True)
        if item is None:
            raise NotFound(f'Item {payload.item_id} introuvable')
        if not item.disponible:
            raise Conflict('Cet objet est indisponible.')
        if UserRepository(self.db).get(payload.borrower_id) is None:
            raise NotFound(f'Emprunteur {payload.borrower_id} introuvable')
        if self.repository.overlaps(item.id, payload.date_debut, payload.date_fin):
            raise Conflict('Ce créneau est déjà réservé.')
        return self.repository.add(Reservation(**payload.model_dump(), statut='active'))

    def cancel(self, reservation_id):
        reservation = self.repository.get(reservation_id, lock=True)
        if reservation is None:
            raise NotFound(f'Réservation {reservation_id} introuvable')
        if reservation.statut != 'active':
            raise Conflict('Cette réservation est déjà annulée ou terminée.')
        reservation.statut = 'annulee'
        self.db.flush()
        return reservation

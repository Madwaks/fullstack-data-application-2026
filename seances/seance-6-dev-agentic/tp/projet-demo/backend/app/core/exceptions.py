class DomainError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class NotFoundError(DomainError):
    """Ressource introuvable."""


class ConflictError(DomainError):
    """Conflit métier (doublon, indisponibilité, chevauchement, état invalide)."""


class ForbiddenError(DomainError):
    """Accès refusé."""
    
class EmailAlreadyExistsError(ConflictError):
    """Adresse email déjà utilisée."""
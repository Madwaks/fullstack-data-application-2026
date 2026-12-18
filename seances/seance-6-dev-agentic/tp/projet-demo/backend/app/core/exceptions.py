class DomainError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class InvalidInputError(DomainError):
    """Donnée métier invalide."""


class NotFoundError(DomainError):
    """Ressource introuvable."""


class ConflictError(DomainError):
    """Conflit métier (doublon, indisponibilité, chevauchement, état invalide)."""


class ForbiddenError(DomainError):
    """Accès refusé."""


class LockedError(DomainError):
    """Passation PIN verrouillée après trop de tentatives."""


class InvalidPassationCodeError(DomainError):
    """Code PIN de passation incorrect."""


class EmailAlreadyExistsError(ConflictError):
    """Adresse email déjà utilisée."""
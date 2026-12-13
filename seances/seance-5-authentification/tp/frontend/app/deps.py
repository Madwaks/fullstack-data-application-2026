import os
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Cookie

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"


def get_access_token(
    access_token: Annotated[str | None, Cookie()] = None,
) -> str | None:
    return access_token


AccessToken = Annotated[str | None, Cookie(alias="access_token")]


def safe_redirect_target(suivant: str | None, default: str = "/items") -> str:
    """Vérifie que l'URL de retour désigne bien une page locale du site."""
    if not suivant:
        return default
    parsed = urlparse(suivant)
    # Refuse tout schéma (http, https, javascript...) ou nom de domaine (//evil.com)
    if parsed.scheme or parsed.netloc:
        return default
    if not suivant.startswith("/") or suivant.startswith("//"):
        return default
    return suivant
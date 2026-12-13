from typing import Annotated

from fastapi import Depends, Request


def get_token(request: Request) -> str | None:
    return request.cookies.get("access_token")


TokenDep = Annotated[str | None, Depends(get_token)]


def safe_redirect_target(suivant: str | None, default: str = "/items") -> str:
    """Vérifie que `suivant` est un chemin relatif interne au site (anti-open-redirect)."""
    if not suivant:
        return default
    if not suivant.startswith("/") or suivant.startswith("//") or "\\" in suivant:
        return default
    return suivant
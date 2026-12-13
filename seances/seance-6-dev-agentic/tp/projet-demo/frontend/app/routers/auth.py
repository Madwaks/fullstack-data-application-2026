import os
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import safe_redirect_target
from app.templating import templates

router = APIRouter()

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"


def _set_auth_cookie(response: RedirectResponse, token: str, expires_in: int) -> None:
    response.set_cookie(
        key="access_token",
        value=token,
        max_age=expires_in,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )


@router.get("/connexion", response_class=HTMLResponse)
def login_page(request: Request, suivant: str | None = None):
    cible = safe_redirect_target(suivant)
    return templates.TemplateResponse(
        request,
        "auth/login.html",
        {"suivant": cible, "email": ""},
    )


@router.post("/connexion")
def login_action(
    request: Request,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    suivant: Annotated[str | None, Form()] = None,
):
    cible = safe_redirect_target(suivant)
    try:
        token_data = api_client.login(email=email, password=password)
    except ApiError as exc:
        if exc.status_code in (401, 422):
            return templates.TemplateResponse(
                request,
                "auth/login.html",
                {
                    "erreurs": exc.messages(),
                    "email": email,
                    "suivant": cible,
                },
                status_code=exc.status_code,
            )
        raise exc

    response = RedirectResponse(url=cible, status_code=303)
    _set_auth_cookie(
        response,
        token=token_data["access_token"],
        expires_in=int(token_data.get("expires_in", 3600)),
    )
    return response


@router.get("/inscription", response_class=HTMLResponse)
def register_page(request: Request, suivant: str | None = None):
    cible = safe_redirect_target(suivant)
    return templates.TemplateResponse(
        request,
        "auth/register.html",
        {"suivant": cible, "email": "", "display_name": ""},
    )


@router.post("/inscription")
def register_action(
    request: Request,
    display_name: Annotated[str, Form()],
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    suivant: Annotated[str | None, Form()] = None,
):
    cible = safe_redirect_target(suivant)
    try:
        api_client.register(email=email, password=password, display_name=display_name)
        token_data = api_client.login(email=email, password=password)
    except ApiError as exc:
        if exc.status_code in (400, 409, 422):
            return templates.TemplateResponse(
                request,
                "auth/register.html",
                {
                    "erreurs": exc.messages(),
                    "email": email,
                    "display_name": display_name,
                    "suivant": cible,
                },
                status_code=exc.status_code,
            )
        raise exc

    response = RedirectResponse(url=cible, status_code=303)
    _set_auth_cookie(
        response,
        token=token_data["access_token"],
        expires_in=int(token_data.get("expires_in", 3600)),
    )
    return response


@router.post("/deconnexion")
def logout_action():
    response = RedirectResponse(url="/items", status_code=303)
    response.delete_cookie(key="access_token", path="/")
    return response
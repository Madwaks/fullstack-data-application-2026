from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import COOKIE_SECURE, safe_redirect_target
from app.templating import templates

router = APIRouter()


@router.get("/connexion", response_class=HTMLResponse)
def login_page(
    request: Request,
    suivant: Annotated[str | None, Query()] = None,
):
    return templates.TemplateResponse(
        request,
        "auth/connexion.html",
        {
            "suivant": safe_redirect_target(suivant, default="/items"),
            "email": "",
        },
    )


@router.post("/connexion")
def login_action(
    request: Request,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    suivant: Annotated[str | None, Form()] = None,
):
    cible = safe_redirect_target(suivant, default="/items")
    try:
        token_data = api_client.login(email=email, password=password)
    except ApiError as exc:
        if exc.status_code in (401, 422):
            return templates.TemplateResponse(
                request,
                "auth/connexion.html",
                {
                    "erreurs": exc.messages(),
                    "email": email,  # Jamais le mot de passe
                    "suivant": cible,
                },
                status_code=exc.status_code,
            )
        raise exc

    response = RedirectResponse(url=cible, status_code=303)
    response.set_cookie(
        key="access_token",
        value=token_data["access_token"],
        max_age=token_data["expires_in"],
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )
    return response


@router.get("/inscription", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(
        request,
        "auth/inscription.html",
        {"email": "", "display_name": ""},
    )


@router.post("/inscription")
def register_action(
    request: Request,
    email: Annotated[str, Form()],
    display_name: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    try:
        api_client.register(
            email=email,
            display_name=display_name,
            password=password,
        )
    except ApiError as exc:
        if exc.status_code in (409, 422):
            return templates.TemplateResponse(
                request,
                "auth/inscription.html",
                {
                    "erreurs": exc.messages(),
                    "email": email,
                    "display_name": display_name,  # Jamais le mot de passe
                },
                status_code=exc.status_code,
            )
        raise exc

    return RedirectResponse(url="/connexion", status_code=303)


@router.post("/deconnexion")
def logout_action():
    response = RedirectResponse(url="/items", status_code=303)
    response.delete_cookie(key="access_token", path="/")
    return response
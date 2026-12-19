from collections.abc import Callable
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse, Response

from app.api_client import ApiError, api_client
from app.deps import TokenDep, safe_redirect_target
from app.routers.items import load_item_detail_context
from app.templating import templates

router = APIRouter()


def _login_redirect(target: str) -> RedirectResponse:
    suivant = safe_redirect_target(target)
    return RedirectResponse(
        f"/connexion?suivant={quote(suivant, safe='/?=&')}",
        status_code=303,
    )


def _render_item_error(
    request: Request,
    item_id: int,
    token: str,
    exc: ApiError,
) -> Response:
    context = load_item_detail_context(item_id, token)
    context["erreur_globale"] = "; ".join(exc.messages())
    return templates.TemplateResponse(
        request,
        "items/detail.html",
        context,
        status_code=exc.status_code,
    )


def _render_favoris_error(
    request: Request,
    token: str,
    exc: ApiError,
) -> Response:
    favoris = api_client.list_favoris(token=token)
    return templates.TemplateResponse(
        request,
        "favoris/list.html",
        {
            "favoris": favoris,
            "erreurs": exc.messages(),
        },
        status_code=exc.status_code,
    )


def _render_alertes_error(
    request: Request,
    token: str,
    exc: ApiError,
) -> Response:
    alertes = api_client.list_alertes(token=token)
    return templates.TemplateResponse(
        request,
        "alertes/list.html",
        {
            "alertes": alertes,
            "erreurs": exc.messages(),
            "nombre_non_lues": sum(not alerte["lue"] for alerte in alertes),
        },
        status_code=exc.status_code,
    )


def _handle_item_action(
    request: Request,
    item_id: int,
    token: str | None,
    operation: Callable[[str], object],
    success_query: str,
) -> Response:
    if not token:
        return _login_redirect(f"/items/{item_id}")
    try:
        operation(token)
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_item_error(request, item_id, token, exc)
        raise
    return RedirectResponse(
        f"/items/{item_id}?{success_query}=ok",
        status_code=303,
    )


@router.get("/favoris")
def list_favoris_page(request: Request, token: TokenDep):
    if not token:
        return _login_redirect("/favoris")
    return templates.TemplateResponse(
        request,
        "favoris/list.html",
        {
            "favoris": api_client.list_favoris(token=token),
            "erreurs": [],
        },
    )


@router.post("/items/{item_id}/favoris")
def add_favori_action(
    request: Request,
    item_id: int,
    token: TokenDep,
):
    return _handle_item_action(
        request,
        item_id,
        token,
        lambda auth_token: api_client.add_favori(item_id, token=auth_token),
        "ajout",
    )


@router.post("/items/{item_id}/favoris/supprimer")
def remove_favori_from_item_action(
    request: Request,
    item_id: int,
    token: TokenDep,
):
    return _handle_item_action(
        request,
        item_id,
        token,
        lambda auth_token: api_client.remove_favori(item_id, token=auth_token),
        "favori_retrait",
    )


@router.post("/favoris/{item_id}/supprimer")
def remove_favori_action(
    request: Request,
    item_id: int,
    token: TokenDep,
):
    if not token:
        return _login_redirect("/favoris")
    try:
        api_client.remove_favori(item_id, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_favoris_error(request, token, exc)
        raise
    return RedirectResponse("/favoris?retrait=ok", status_code=303)


@router.post("/items/{item_id}/favoris/alerte")
def set_favori_alert_from_item_action(
    request: Request,
    item_id: int,
    token: TokenDep,
    active: Annotated[bool, Form()],
):
    return _handle_item_action(
        request,
        item_id,
        token,
        lambda auth_token: api_client.set_favori_alert(
            item_id,
            active,
            token=auth_token,
        ),
        "alerte",
    )


@router.post("/favoris/{item_id}/alerte")
def set_favori_alert_action(
    request: Request,
    item_id: int,
    token: TokenDep,
    active: Annotated[bool, Form()],
):
    if not token:
        return _login_redirect("/favoris")
    try:
        api_client.set_favori_alert(item_id, active, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_favoris_error(request, token, exc)
        raise
    return RedirectResponse("/favoris?alerte=ok", status_code=303)


@router.post("/alertes/{alerte_id}/lue")
def mark_alerte_as_read_action(
    request: Request,
    alerte_id: int,
    token: TokenDep,
):
    if not token:
        return _login_redirect("/alertes")
    try:
        api_client.mark_alerte_as_read(alerte_id, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_alertes_error(request, token, exc)
        raise
    return RedirectResponse("/alertes?lecture=ok", status_code=303)


@router.get("/alertes")
def list_alertes_page(request: Request, token: TokenDep):
    if not token:
        return _login_redirect("/alertes")
    alertes = api_client.list_alertes(token=token)
    return templates.TemplateResponse(
        request,
        "alertes/list.html",
        {
            "alertes": alertes,
            "erreurs": [],
            "nombre_non_lues": sum(not alerte["lue"] for alerte in alertes),
        },
    )


@router.post("/items/{item_id}/disponibilite")
def make_item_available_action(
    request: Request,
    item_id: int,
    token: TokenDep,
):
    return _handle_item_action(
        request,
        item_id,
        token,
        lambda auth_token: api_client.update_item(
            item_id,
            {"disponible": True},
            token=auth_token,
        ),
        "disponibilite",
    )

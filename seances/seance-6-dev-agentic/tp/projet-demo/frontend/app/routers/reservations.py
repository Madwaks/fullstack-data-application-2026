# from datetime import date
# from typing import Annotated
# from fastapi import APIRouter, Form, Request
# from fastapi.responses import RedirectResponse

# from app.api_client import ApiError, api_client
# from app.templating import templates

# router = APIRouter()


# @router.post("/items/{item_id}/reservations")
# def create_reservation_action(
#     request: Request,
#     item_id: int,
#     date_debut: Annotated[date, Form()],
#     date_fin: Annotated[date, Form()],
# ):
#     try:
#         api_client.create_reservation(item_id, date_debut, date_fin)
#     except ApiError as exc:
#         if exc.status_code in (403, 409, 422):
#             item = api_client.get_item(item_id)
#             reservations = api_client.list_item_reservations(item_id)
#             return templates.TemplateResponse(
#                 request,
#                 "items/detail.html",
#                 {
#                     "item": item,
#                     "reservations": reservations,
#                     "erreurs_reservation": exc.messages(),
#                     "saisie": {"date_debut": date_debut, "date_fin": date_fin},
#                 },
#                 status_code=exc.status_code,
#             )
#         raise exc

#     return RedirectResponse(f"/items/{item_id}?reservation=ok", status_code=303)


# @router.post("/reservations/{reservation_id}")
# def cancel_reservation_action(
#     request: Request,
#     reservation_id: int,
#     item_id: Annotated[int, Form()],
# ):
#     try:
#         api_client.cancel_reservation(reservation_id)
#     except ApiError as exc:
#         if exc.status_code == 409:
#             item = api_client.get_item(item_id)
#             reservations = api_client.list_item_reservations(item_id)
#             return templates.TemplateResponse(
#                 request,
#                 "items/detail.html",
#                 {
#                     "item": item,
#                     "reservations": reservations,
#                     "erreur_globale": "Cette réservation est déjà annulée.",
#                 },
#                 status_code=409,
#             )
#         raise exc

#     return RedirectResponse(f"/items/{item_id}?annulation=ok", status_code=303)

from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.routers.items import build_item_detail_context
from app.deps import TokenDep, safe_redirect_target
from app.templating import templates

router = APIRouter()


@router.post("/items/{item_id}/reservations")
def create_reservation_action(
    request: Request,
    item_id: int,
    token: TokenDep,
    date_debut: Annotated[date, Form()],
    date_fin: Annotated[date, Form()],
):
    try:
        api_client.create_reservation(item_id, date_debut, date_fin, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 409, 422):
            item = api_client.get_item(item_id)
            reservations = (
                api_client.list_item_reservations(item_id, token=token) if token else []
            )
            return templates.TemplateResponse(
                request,
                "items/detail.html",
                {
                    "item": item,
                    "reservations": reservations,
                    "erreurs_reservation": exc.messages(),
                    "saisie": {"date_debut": date_debut, "date_fin": date_fin},
                },
                status_code=exc.status_code,
            )
        raise exc

    return RedirectResponse(f"/items/{item_id}?reservation=ok", status_code=303)


@router.post("/reservations/{reservation_id}")
def cancel_reservation_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
):
    try:
        api_client.cancel_reservation(reservation_id, token=token)
    except ApiError as exc:
        if exc.status_code == 409:
            item = api_client.get_item(item_id)
            reservations = (
                api_client.list_item_reservations(item_id, token=token) if token else []
            )
            return templates.TemplateResponse(
                request,
                "items/detail.html",
                {
                    "item": item,
                    "reservations": reservations,
                    "erreur_globale": "Cette réservation est déjà annulée.",
                },
                status_code=409,
            )
        raise exc

    return RedirectResponse(f"/items/{item_id}?annulation=ok", status_code=303)


@router.post("/reservations/{reservation_id}/terminer")
def complete_reservation_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
):
    if not token:
        return RedirectResponse(
            f"/connexion?suivant=/items/{item_id}", status_code=303
        )

    try:
        api_client.complete_reservation(reservation_id, token=token)
    except ApiError as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                f"/connexion?suivant=/items/{item_id}", status_code=303
            )
        if exc.status_code in (403, 404, 409):
            item = api_client.get_item(item_id)
            avis = api_client.get_item_avis(item_id)
            avis_reservation_ids = {
                entry["reservation_id"] for entry in avis["avis"]
            }
            current_user = api_client.get_me(token)
            reservations = api_client.list_item_reservations(item_id, token=token)
            return templates.TemplateResponse(
                request,
                "items/detail.html",
                {
                    "item": item,
                    "avis": avis,
                    "avis_reservation_ids": avis_reservation_ids,
                    "reservations": reservations,
                    "current_user_id": current_user["id"],
                    "erreur_globale": "; ".join(exc.messages()),
                },
                status_code=exc.status_code,
            )
        raise

    return RedirectResponse(f"/items/{item_id}?cloture=ok", status_code=303)


@router.post("/reservations/{reservation_id}/avis")
def create_avis_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
    note: Annotated[int, Form()],
    commentaire: Annotated[str | None, Form()] = None,
):
    target = safe_redirect_target(f"/items/{item_id}")
    if not token:
        return RedirectResponse(
            f"/connexion?suivant={quote(target, safe='/?=&')}",
            status_code=303,
        )

    try:
        api_client.create_avis(
            reservation_id,
            note,
            commentaire,
            token=token,
        )
    except ApiError as exc:
        if exc.status_code == 401:
            raise
        if exc.status_code in (403, 404, 409, 422):
            item = api_client.get_item(item_id)
            avis = api_client.get_item_avis(item_id)
            current_user = api_client.get_me(token)
            reservations = api_client.list_item_reservations(
                item_id, token=token
            )
            avis_reservation_ids = {
                entry["reservation_id"] for entry in avis["avis"]
            }
            return templates.TemplateResponse(
                request,
                "items/detail.html",
                {
                    "item": item,
                    "avis": avis,
                    "avis_reservation_ids": avis_reservation_ids,
                    "reservations": reservations,
                    "current_user_id": current_user["id"],
                    "erreurs_avis": exc.messages(),
                    "saisie_avis": {
                        "note": note,
                        "commentaire": commentaire,
                    },
                },
                status_code=exc.status_code,
            )
        raise

    return RedirectResponse(f"/items/{item_id}?avis=ok", status_code=303)


def _login_redirect(item_id: int) -> RedirectResponse:
    target = safe_redirect_target(f"/items/{item_id}")
    return RedirectResponse(
        f"/connexion?suivant={quote(target, safe='/?=&')}",
        status_code=303,
    )


def _prolongation_error_response(
    request: Request,
    item_id: int,
    token: str,
    exc: ApiError,
    saisie_prolongation: dict | None = None,
):
    context = build_item_detail_context(item_id, token)
    context["erreurs_prolongation"] = exc.messages()
    context["saisie_prolongation"] = saisie_prolongation
    return templates.TemplateResponse(
        request,
        "items/detail.html",
        context,
        status_code=exc.status_code,
    )


@router.post("/reservations/{reservation_id}/prolongations")
def create_prolongation_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
    nouvelle_date_fin: Annotated[date, Form()],
    motif: Annotated[str, Form()],
):
    if not token:
        return _login_redirect(item_id)

    try:
        api_client.create_prolongation(
            reservation_id,
            nouvelle_date_fin,
            motif,
            token=token,
        )
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _prolongation_error_response(
                request,
                item_id,
                token,
                exc,
                saisie_prolongation={
                    "nouvelle_date_fin": nouvelle_date_fin,
                    "motif": motif,
                },
            )
        raise

    return RedirectResponse(
        f"/items/{item_id}?prolongation=ok",
        status_code=303,
    )


def _arbitrate_prolongation_action(
    request: Request,
    prolongation_id: int,
    item_id: int,
    token: str | None,
    *,
    accepter: bool,
):
    if not token:
        return _login_redirect(item_id)

    try:
        if accepter:
            api_client.accept_prolongation(prolongation_id, token=token)
            decision = "acceptee"
        else:
            api_client.refuse_prolongation(prolongation_id, token=token)
            decision = "refusee"
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _prolongation_error_response(
                request,
                item_id,
                token,
                exc,
            )
        raise

    return RedirectResponse(
        f"/items/{item_id}?prolongation={decision}",
        status_code=303,
    )


@router.post("/prolongations/{prolongation_id}/accepter")
def accept_prolongation_action(
    request: Request,
    prolongation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
):
    return _arbitrate_prolongation_action(
        request,
        prolongation_id,
        item_id,
        token,
        accepter=True,
    )


@router.post("/prolongations/{prolongation_id}/refuser")
def refuse_prolongation_action(
    request: Request,
    prolongation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
):
    return _arbitrate_prolongation_action(
        request,
        prolongation_id,
        item_id,
        token,
        accepter=False,
    )
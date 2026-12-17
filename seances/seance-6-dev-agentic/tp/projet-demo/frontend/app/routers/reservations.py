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
from app.deps import TokenDep, safe_redirect_target
from app.routers.items import build_item_detail_context
from app.templating import templates

router = APIRouter()


def _submit_passation_code(
    request: Request,
    reservation_id: int,
    item_id: int,
    code: str,
    token: str | None,
    *,
    retrait: bool,
):
    target = safe_redirect_target(f"/items/{item_id}")
    if not token:
        return RedirectResponse(
            f"/connexion?suivant={quote(target, safe='/?=&')}",
            status_code=303,
        )

    try:
        if retrait:
            api_client.validate_passation_retrait(
                reservation_id,
                code,
                token=token,
            )
        else:
            api_client.validate_passation_restitution(
                reservation_id,
                code,
                token=token,
            )
    except ApiError as exc:
        if exc.status_code == 401:
            return RedirectResponse(
                f"/connexion?suivant={quote(target, safe='/?=&')}",
                status_code=303,
            )
        if exc.status_code in (400, 403, 404, 409, 422, 423):
            context = build_item_detail_context(item_id, token)
            context["erreur_globale"] = "; ".join(exc.messages())
            return templates.TemplateResponse(
                request,
                "items/detail.html",
                context,
                status_code=exc.status_code,
            )
        raise

    resultat = "retrait" if retrait else "restitution"
    return RedirectResponse(
        f"/items/{item_id}?{resultat}=ok",
        status_code=303,
    )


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


@router.post("/reservations/{reservation_id}/passation/retrait")
def validate_passation_retrait_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
    code: Annotated[str, Form()],
):
    return _submit_passation_code(
        request,
        reservation_id,
        item_id,
        code,
        token,
        retrait=True,
    )


@router.post("/reservations/{reservation_id}/passation/restitution")
def validate_passation_restitution_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
    code: Annotated[str, Form()],
):
    return _submit_passation_code(
        request,
        reservation_id,
        item_id,
        code,
        token,
        retrait=False,
    )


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
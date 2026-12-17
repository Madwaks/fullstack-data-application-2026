# from typing import Annotated, Optional
# from fastapi import APIRouter, Form, Request
# from fastapi.responses import HTMLResponse, RedirectResponse

# from app.api_client import ApiError, api_client
# from app.templating import templates

# router = APIRouter()


# @router.get("/items", response_class=HTMLResponse)
# def list_items_page(request: Request):
#     items = api_client.list_items()
#     return templates.TemplateResponse(request, "items/list.html", {"items": items})


# @router.get("/items/new", response_class=HTMLResponse)
# def new_item_page(request: Request):
#     return templates.TemplateResponse(request, "items/form.html")


# @router.post("/items")
# def create_item_action(
#     request: Request,
#     titre: Annotated[str, Form()],
#     tarif_jour: Annotated[float, Form()],
#     description: Annotated[Optional[str], Form()] = None,
#     disponible: Annotated[bool, Form()] = False,
# ):
#     payload = {
#         # TODO séance 5 : propriétaire déduit du jeton par le backend
#         "owner_id": 1,
#         "titre": titre,
#         "tarif_jour": tarif_jour,
#         "description": description if description else None,
#         "disponible": disponible,
#     }
#     try:
#         new_item = api_client.create_item(payload)
#     except ApiError as exc:
#         if exc.status_code == 422:
#             return templates.TemplateResponse(
#                 request,
#                 "items/form.html",
#                 {
#                     "erreurs": exc.messages(),
#                     "saisie": payload,
#                 },
#                 status_code=422,
#             )
#         raise exc

#     return RedirectResponse(f"/items/{new_item['id']}", status_code=303)

# @router.get("/items/{item_id}", response_class=HTMLResponse)
# def item_detail_page(request: Request, item_id: int):
#     item = api_client.get_item(item_id)
#     reservations = api_client.list_item_reservations(item_id)
#     return templates.TemplateResponse(
#         request,
#         "items/detail.html",
#         {"item": item, "reservations": reservations},
#     )

from typing import Annotated, Any, Optional
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import TokenDep
from app.templating import templates

router = APIRouter()


def build_item_detail_context(
    item_id: int, token: str | None
) -> dict[str, Any]:
    item = api_client.get_item(item_id)
    avis = api_client.get_item_avis(item_id)
    reservations: list[dict[str, Any]] = []
    passations: dict[int, dict[str, Any]] = {}
    current_user_id = None

    if token:
        try:
            current_user_id = api_client.get_me(token)["id"]
        except ApiError as exc:
            if exc.status_code != 401:
                raise
        else:
            try:
                reservations = api_client.list_item_reservations(
                    item_id, token=token
                )
            except ApiError as exc:
                if exc.status_code != 401:
                    raise
                current_user_id = None
            else:
                owner_id = item["owner"]["id"]
                for reservation in reservations:
                    is_participant = (
                        reservation["borrower_id"] == current_user_id
                        or owner_id == current_user_id
                    )
                    if not is_participant or reservation["statut"] != "active":
                        continue
                    try:
                        passations[reservation["id"]] = api_client.get_passation(
                            reservation["id"], token=token
                        )
                    except ApiError as exc:
                        if exc.status_code == 401:
                            current_user_id = None
                            reservations = []
                            passations = {}
                            break
                        raise

    avis_reservation_ids = {
        entry["reservation_id"] for entry in avis["avis"]
    }
    return {
        "item": item,
        "avis": avis,
        "avis_reservation_ids": avis_reservation_ids,
        "reservations": reservations,
        "passations": passations,
        "current_user_id": current_user_id,
    }


@router.get("/items", response_class=HTMLResponse)
def list_items_page(request: Request):
    items = api_client.list_items()
    return templates.TemplateResponse(request, "items/list.html", {"items": items})


@router.get("/items/new", response_class=HTMLResponse)
def new_item_page(request: Request, token: TokenDep):
    if not token:
        return RedirectResponse(url="/connexion?suivant=/items/new", status_code=303)
    return templates.TemplateResponse(request, "items/form.html")


@router.post("/items")
def create_item_action(
    request: Request,
    token: TokenDep,
    titre: Annotated[str, Form()],
    tarif_jour: Annotated[float, Form()],
    description: Annotated[Optional[str], Form()] = None,
    disponible: Annotated[bool, Form()] = False,
):
    payload = {
        "titre": titre,
        "tarif_jour": tarif_jour,
        "description": description if description else None,
        "disponible": disponible,
    }
    try:
        new_item = api_client.create_item(payload, token=token)
    except ApiError as exc:
        if exc.status_code == 422:
            return templates.TemplateResponse(
                request,
                "items/form.html",
                {
                    "erreurs": exc.messages(),
                    "saisie": payload,
                },
                status_code=422,
            )
        raise exc

    return RedirectResponse(f"/items/{new_item['id']}", status_code=303)


@router.get("/items/{item_id}", response_class=HTMLResponse)
def item_detail_page(request: Request, item_id: int, token: TokenDep):
    return templates.TemplateResponse(
        request,
        "items/detail.html",
        build_item_detail_context(item_id, token),
    )
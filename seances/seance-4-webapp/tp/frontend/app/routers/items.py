from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from app.api_client import ApiError, api_client
from app.auth import Token
from app.templating import templates

router = APIRouter()


def detail_page(request, item_id, *, token=None, errors=None, values=None, message=None, status_code=200):
    return templates.TemplateResponse(request, "items/detail.html", {
        "item": api_client.get_item(item_id),
        "viewer": api_client.me(token=token) if token else None,
        "reservations": api_client.list_reservations(item_id, token=token) if token else [],
        "errors": errors or [], "values": values or {}, "message": message,
    }, status_code=status_code)


@router.get("/items")
def list_items(request: Request):
    return templates.TemplateResponse(request, "items/list.html", {"items": api_client.list_items()})


@router.get("/items/new")
def new_item(request: Request):
    return templates.TemplateResponse(request, "items/form.html", {"values": {"disponible": True}, "errors": []})


@router.post("/items")
def create_item(request: Request, token: Token, titre: str = Form(""), description: str = Form(""),
                tarif_jour: str = Form(""), disponible: bool = Form(False)):
    values = {"titre": titre, "description": description or None,
              "tarif_jour": tarif_jour, "disponible": disponible}
    try:
        item = api_client.create_item(values, token=token)
    except ApiError as exc:
        if exc.status_code != 422:
            raise
        return templates.TemplateResponse(request, "items/form.html",
            {"values": values, "errors": exc.messages()}, status_code=422)
    return RedirectResponse(f"/items/{item['id']}", status_code=303)


@router.get("/items/{item_id}")
def get_item(request: Request, item_id: int, token: Token, message: str | None = None):
    return detail_page(request, item_id, token=token, message=message)

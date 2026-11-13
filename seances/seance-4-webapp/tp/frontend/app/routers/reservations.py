from urllib.parse import urlencode
from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from app.api_client import ApiError, api_client
from app.auth import Token
from app.routers.items import detail_page

router = APIRouter()


@router.post("/items/{item_id}/reservations")
def create_reservation(request: Request, item_id: int, token: Token,
                       date_debut: str = Form(""), date_fin: str = Form("")):
    values = {"date_debut": date_debut, "date_fin": date_fin}
    try:
        api_client.create_reservation({"item_id": item_id, **values}, token=token)
    except ApiError as exc:
        if exc.status_code not in (403, 409, 422):
            raise
        return detail_page(request, item_id, token=token, errors=exc.messages(), values=values,
                           status_code=exc.status_code)
    return RedirectResponse(f"/items/{item_id}?" + urlencode({"message": "Réservation confirmée."}), status_code=303)


@router.post("/reservations/{reservation_id}")
def cancel_reservation(reservation_id: int, token: Token, item_id: int = Form(...), statut: str = Form(...)):
    message = "Réservation annulée."
    try:
        api_client.cancel_reservation(reservation_id, statut, token=token)
    except ApiError as exc:
        if exc.status_code != 409:
            raise
        message = "Cette réservation est déjà annulée ou terminée."
    return RedirectResponse(f"/items/{item_id}?" + urlencode({"message": message}), status_code=303)

from urllib.parse import urlencode

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.auth import Token
from app.routers.items import detail_page

router = APIRouter()


def return_to_item(item_id, message):
    return RedirectResponse(f"/items/{item_id}?" + urlencode({"message": message}), status_code=303)


@router.post("/items/{item_id}/reservations")
def create_reservation(request: Request, item_id: int, token: Token,
                       date_debut: str = Form(""), date_fin: str = Form("")):
    values = {"date_debut": date_debut, "date_fin": date_fin}
    try:
        api_client.create_reservation({"item_id": item_id, **values}, token=token)
    except ApiError as exc:
        messages = {
            403: "You cannot reserve your own item.",
            409: "This item is unavailable for those dates.",
            422: "Choose a valid start date and a later end date.",
        }
        if exc.status_code not in messages:
            raise
        return detail_page(request, item_id, token=token, errors=[messages[exc.status_code]],
                           values=values, status_code=exc.status_code)
    return return_to_item(item_id, "Reservation confirmed.")


@router.post("/reservations/{reservation_id}")
def cancel_reservation(reservation_id: int, token: Token, item_id: int = Form(...), statut: str = Form(...)):
    try:
        api_client.cancel_reservation(reservation_id, statut, token=token)
    except ApiError as exc:
        if exc.status_code != 409:
            raise
        return return_to_item(item_id, "This reservation has already been cancelled or completed.")
    return return_to_item(item_id, "Reservation cancelled.")


@router.post("/items/{item_id}/reservations/{reservation_id}/complete")
def complete_loan(request: Request, item_id: int, reservation_id: int, token: Token):
    try:
        api_client.complete_reservation(reservation_id, token=token)
    except ApiError as exc:
        if exc.status_code not in (403, 404, 409):
            raise
        return detail_page(request, item_id, token=token, errors=exc.messages(), status_code=exc.status_code)
    return return_to_item(item_id, "Loan completed.")


@router.post("/items/{item_id}/reservations/{reservation_id}/avis")
def review_loan(request: Request, item_id: int, reservation_id: int, token: Token,
                note: str = Form(""), commentaire: str = Form("")):
    # 只转换表单中的整数选项，其他输入交由后端严格校验。
    rating = int(note) if note in ("1", "2", "3", "4", "5") else note
    try:
        api_client.create_review(reservation_id, rating, commentaire.strip() or None, token=token)
    except ApiError as exc:
        if exc.status_code not in (403, 404, 409, 422):
            raise
        errors = ["Select a whole number from 1 to 5."] if exc.status_code == 422 else exc.messages()
        return detail_page(request, item_id, token=token, errors=errors, status_code=exc.status_code,
                           values={"reservation_id": reservation_id, "commentaire": commentaire})
    return return_to_item(item_id, "Thank you for your review.")

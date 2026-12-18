from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.api_client import ApiError, api_client
from app.deps import TokenDep, safe_redirect_target
from app.routers.items import build_item_detail_context
from app.routers.items import load_item_detail_context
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
  
def _render_detail_error(
    request: Request,
    item_id: int,
    token: str | None,
    status_code: int,
    **context_updates,
):
    context = load_item_detail_context(item_id, token)
    context.update(context_updates)
    return templates.TemplateResponse(
        request,
        "items/detail.html",
        context,
        status_code=status_code,
    )


def _redirect_to_item_login(item_id: int) -> RedirectResponse:
    target = safe_redirect_target(f"/items/{item_id}")
    return RedirectResponse(
        f"/connexion?suivant={quote(target, safe='/?=&')}",
        status_code=303,
    )


def _parse_accessoires(accessoires: str) -> list[str]:
    return [entry.strip() for entry in accessoires.split(",") if entry.strip()]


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
            return _render_detail_error(
                request,
                item_id,
                token,
                exc.status_code,
                erreurs_reservation=exc.messages(),
                saisie={"date_debut": date_debut, "date_fin": date_fin},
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
            return _render_detail_error(
                request,
                item_id,
                token,
                409,
                erreur_globale="Cette réservation est déjà annulée.",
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
            return _redirect_to_item_login(item_id)
        if exc.status_code in (403, 404, 409):
            return _render_detail_error(
                request,
                item_id,
                token,
                exc.status_code,
                erreur_globale="; ".join(exc.messages()),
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
            return _redirect_to_item_login(item_id)
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(
                request,
                item_id,
                token,
                exc.status_code,
                erreurs_avis=exc.messages(),
                saisie_avis={"note": note, "commentaire": commentaire},
            )
        raise

    return RedirectResponse(f"/items/{item_id}?avis=ok", status_code=303)


@router.post("/reservations/{reservation_id}/etats-des-lieux/depart")
def create_etat_des_lieux_depart_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form(ge=1)],
    etat_general: Annotated[str, Form()],
    accessoires: Annotated[str, Form()] = "",
    observations: Annotated[str | None, Form()] = None,
):
    if not token:
        return _redirect_to_item_login(item_id)

    form_values = {
        "reservation_id": reservation_id,
        "type_etape": "depart",
        "etat_general": etat_general,
        "accessoires": accessoires,
        "observations": observations or "",
    }
    try:
        api_client.create_etat_des_lieux_depart(
            reservation_id,
            {
                "etat_general": etat_general,
                "accessoires": _parse_accessoires(accessoires),
                "observations": observations or None,
            },
            token=token,
        )
    except ApiError as exc:
        if exc.status_code == 401:
            return _redirect_to_item_login(item_id)
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(
                request,
                item_id,
                token,
                exc.status_code,
                erreurs_etat_des_lieux=exc.messages(),
                saisie_etat_des_lieux=form_values,
            )
        raise

    return RedirectResponse(
        f"/items/{item_id}?etat_des_lieux=ok",
        status_code=303,
    )


@router.post("/reservations/{reservation_id}/etats-des-lieux/retour")
def create_etat_des_lieux_retour_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form(ge=1)],
    etat_general: Annotated[str, Form()],
    conforme: Annotated[bool, Form()] = False,
    accessoires: Annotated[str, Form()] = "",
    observations: Annotated[str | None, Form()] = None,
    motif_litige: Annotated[str | None, Form()] = None,
):
    if not token:
        return _redirect_to_item_login(item_id)

    form_values = {
        "reservation_id": reservation_id,
        "type_etape": "retour",
        "etat_general": etat_general,
        "accessoires": accessoires,
        "observations": observations or "",
        "conforme": conforme,
        "motif_litige": motif_litige or "",
    }
    try:
        api_client.create_etat_des_lieux_retour(
            reservation_id,
            {
                "etat_general": etat_general,
                "accessoires": _parse_accessoires(accessoires),
                "observations": observations or None,
                "conforme": conforme,
                "motif_litige": motif_litige or None,
            },
            token=token,
        )
    except ApiError as exc:
        if exc.status_code == 401:
            return _redirect_to_item_login(item_id)
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(
                request,
                item_id,
                token,
                exc.status_code,
                erreurs_etat_des_lieux=exc.messages(),
                saisie_etat_des_lieux=form_values,
            )
        raise

    return RedirectResponse(
        f"/items/{item_id}?etat_des_lieux=ok",
        status_code=303,
    )


@router.post("/reservations/{reservation_id}/litige/reponse")
def create_litige_reponse_action(
    request: Request,
    reservation_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form(ge=1)],
    reponse_emprunteur: Annotated[str, Form()],
):
    if not token:
        return _redirect_to_item_login(item_id)

    form_values = {
        "reservation_id": reservation_id,
        "type_etape": "reponse",
        "reponse_emprunteur": reponse_emprunteur,
    }
    try:
        api_client.create_litige_reponse(
            reservation_id,
            reponse_emprunteur,
            token=token,
        )
    except ApiError as exc:
        if exc.status_code == 401:
            return _redirect_to_item_login(item_id)
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(
                request,
                item_id,
                token,
                exc.status_code,
                erreurs_etat_des_lieux=exc.messages(),
                saisie_etat_des_lieux=form_values,
            )

        raise

    return RedirectResponse(
          f"/items/{item_id}?etat_des_lieux=ok",
          status_code=303,
      )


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
    context = load_item_detail_context(item_id, token)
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
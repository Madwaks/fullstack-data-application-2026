from decimal import Decimal
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse, Response

from app.api_client import ApiClient, ApiError, api_client
from app.deps import TokenDep, safe_redirect_target
from app.templating import templates

router = APIRouter()


def _login_redirect(target: str) -> RedirectResponse:
    suivant = safe_redirect_target(target)
    return RedirectResponse(
        f"/connexion?suivant={quote(suivant, safe='/?=&')}",
        status_code=303,
    )


def build_demande_detail_context(
    demande_id: int,
    token: str,
    client: ApiClient = api_client,
) -> dict[str, Any]:
    demande = client.get_demande(demande_id, token=token)
    current_user_id = client.get_me(token=token)["id"]
    est_demandeur = current_user_id == demande["demandeur_id"]
    items: list[dict[str, Any]] = []

    if not est_demandeur and demande["statut"] == "ouverte":
        ids_proposes = {
            proposition["item_id"] for proposition in demande.get("propositions", [])
        }
        budget = Decimal(str(demande["budget_max_jour"]))
        for item in client.list_items(
            owner_id=current_user_id,
            disponible=True,
            token=token,
        ):
            if item["id"] in ids_proposes:
                continue
            items.append(
                {
                    **item,
                    "depasse_budget": Decimal(str(item["tarif_jour"])) > budget,
                }
            )

    return {
        "demande": demande,
        "current_user_id": current_user_id,
        "est_demandeur": est_demandeur,
        "peut_annuler": est_demandeur and demande["statut"] == "ouverte",
        "items_proposables": items,
        "peut_proposer": (
            not est_demandeur
            and demande["statut"] == "ouverte"
            and bool(items)
        ),
    }


def _render_list_error(
    request: Request,
    token: str,
    status_code: int,
    erreurs: list[str],
    *,
    saisie: dict[str, Any] | None = None,
) -> Response:
    try:
        demandes = api_client.list_demandes(token=token)
    except ApiError as exc:
        if exc.status_code == 401:
            raise
        return templates.TemplateResponse(
            request,
            "erreur.html",
            {"message": "; ".join(exc.messages())},
            status_code=exc.status_code,
        )
    return templates.TemplateResponse(
        request,
        "demandes/list.html",
        {"demandes": demandes, "erreurs": erreurs, "saisie": saisie or {}},
        status_code=status_code,
    )


def _render_detail_error(
    request: Request,
    demande_id: int,
    token: str,
    exc: ApiError,
    *,
    saisie_proposition: dict[str, Any] | None = None,
) -> Response:
    try:
        context = build_demande_detail_context(demande_id, token)
    except ApiError as detail_error:
        if detail_error.status_code == 401:
            raise
        return templates.TemplateResponse(
            request,
            "erreur.html",
            {"message": "; ".join(detail_error.messages())},
            status_code=detail_error.status_code,
        )
    context["erreurs"] = exc.messages()
    context["saisie_proposition"] = saisie_proposition or {}
    return templates.TemplateResponse(
        request,
        "demandes/detail.html",
        context,
        status_code=exc.status_code,
    )


@router.get("/demandes")
def list_demandes(request: Request, token: TokenDep):
    if not token:
        return _login_redirect("/demandes")
    return templates.TemplateResponse(
        request,
        "demandes/list.html",
        {
            "demandes": api_client.list_demandes(token=token),
            "erreurs": [],
            "saisie": {},
        },
    )


@router.post("/demandes")
def create_demande(
    request: Request,
    token: TokenDep,
    titre: Annotated[str, Form()],
    date_debut: Annotated[str, Form()],
    date_fin: Annotated[str, Form()],
    budget_max_jour: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
):
    if not token:
        return _login_redirect("/demandes")

    saisie = {
        "titre": titre,
        "description": description or "",
        "date_debut": date_debut,
        "date_fin": date_fin,
        "budget_max_jour": budget_max_jour,
    }
    try:
        demande = api_client.create_demande(
            {
                **saisie,
                "description": description,
            },
            token=token,
        )
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_list_error(
                request,
                token,
                exc.status_code,
                exc.messages(),
                saisie=saisie,
            )
        raise

    return RedirectResponse(
        f"/demandes/{demande['id']}?creation=ok",
        status_code=303,
    )


@router.get("/demandes/{demande_id}")
def get_demande(request: Request, demande_id: int, token: TokenDep):
    if not token:
        return _login_redirect(f"/demandes/{demande_id}")

    context = build_demande_detail_context(demande_id, token)
    context["erreurs"] = []
    context["saisie_proposition"] = {}
    return templates.TemplateResponse(request, "demandes/detail.html", context)


@router.post("/demandes/{demande_id}/annuler")
def cancel_demande(
    request: Request,
    demande_id: int,
    token: TokenDep,
):
    if not token:
        return _login_redirect(f"/demandes/{demande_id}")
    try:
        api_client.cancel_demande(demande_id, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(request, demande_id, token, exc)
        raise
    return RedirectResponse(
        f"/demandes/{demande_id}?annulation=ok",
        status_code=303,
    )


@router.post("/demandes/{demande_id}/propositions")
def create_proposition(
    request: Request,
    demande_id: int,
    token: TokenDep,
    item_id: Annotated[int, Form()],
    message: Annotated[str | None, Form()] = None,
):
    if not token:
        return _login_redirect(f"/demandes/{demande_id}")
    saisie = {"item_id": item_id, "message": message or ""}
    try:
        api_client.create_proposition(
            demande_id,
            item_id,
            message,
            token=token,
        )
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(
                request,
                demande_id,
                token,
                exc,
                saisie_proposition=saisie,
            )
        raise
    return RedirectResponse(
        f"/demandes/{demande_id}?proposition=ok",
        status_code=303,
    )


@router.post("/propositions/{proposition_id}/accepter")
def accept_proposition(
    request: Request,
    proposition_id: int,
    token: TokenDep,
    demande_id: Annotated[int, Form()],
):
    target = f"/demandes/{demande_id}"
    if not token:
        return _login_redirect(target)
    try:
        api_client.accept_proposition(proposition_id, token=token)
    except ApiError as exc:
        if exc.status_code in (403, 404, 409, 422):
            return _render_detail_error(request, demande_id, token, exc)
        raise
    return RedirectResponse(f"{target}?acceptation=ok", status_code=303)

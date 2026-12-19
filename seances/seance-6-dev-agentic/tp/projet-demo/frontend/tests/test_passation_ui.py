from html import unescape

import pytest
from fastapi.testclient import TestClient

from app.api_client import ApiError
from app.main import app
from app.routers import items as items_router
from app.routers import reservations as reservations_router

ITEM_ID = 11
RESERVATION_ID = 22
OWNER_ID = 33
BORROWER_ID = 44


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _configure_detail_mocks(
    monkeypatch,
    *,
    current_user_id: int,
    passation: dict,
    statut: str = "active",
) -> None:
    item = {
        "id": ITEM_ID,
        "titre": "Appareil photo",
        "description": "Objet de test",
        "tarif_jour": "12.00",
        "disponible": True,
        "owner": {"id": OWNER_ID, "display_name": "Prêteur"},
    }
    reservation = {
        "id": RESERVATION_ID,
        "item_id": ITEM_ID,
        "borrower_id": BORROWER_ID,
        "date_debut": "2026-12-17",
        "date_fin": "2026-12-19",
        "statut": statut,
    }
    api_client = items_router.api_client
    monkeypatch.setattr(api_client, "get_item", lambda _item_id: item)
    monkeypatch.setattr(
        api_client,
        "get_item_avis",
        lambda _item_id: {"moyenne": None, "nombre_avis": 0, "avis": []},
    )
    monkeypatch.setattr(
        api_client,
        "get_me",
        lambda _token: {"id": current_user_id},
    )
    monkeypatch.setattr(api_client, "list_favoris", lambda **_kwargs: [])
    monkeypatch.setattr(
        api_client,
        "list_item_reservations",
        lambda _item_id, **_kwargs: [reservation],
    )
    monkeypatch.setattr(
        api_client,
        "get_etats_des_lieux",
        lambda _reservation_id, **_kwargs: {},
    )
    monkeypatch.setattr(
        api_client,
        "list_prolongations",
        lambda _reservation_id, **_kwargs: [],
    )
    monkeypatch.setattr(
        api_client,
        "get_passation",
        lambda _reservation_id, **_kwargs: dict(passation),
    )


def _base_passation() -> dict:
    return {
        "reservation_id": RESERVATION_ID,
        "tentatives_retrait": 0,
        "tentatives_restitution": 0,
        "retrait_valide_at": None,
        "restitution_valide_at": None,
    }


def test_ac_ui_emprunteur_ne_voit_que_code_retrait(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passation = {
        **_base_passation(),
        "code_retrait": "123456",
        "code_restitution": "654321",
        "retrait_valide_at": "2026-12-17T10:00:00+00:00",
    }
    _configure_detail_mocks(
        monkeypatch,
        current_user_id=BORROWER_ID,
        passation=passation,
    )

    response = client.get(
        f"/items/{ITEM_ID}",
        cookies={"access_token": "borrower-token"},
    )

    assert response.status_code == 200
    assert "123456" in response.text
    assert "654321" not in response.text
    assert f"/reservations/{RESERVATION_ID}/passation/restitution" in response.text


def test_ac_ui_preteur_ne_voit_que_code_restitution(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passation = {
        **_base_passation(),
        "code_retrait": "123456",
        "code_restitution": "654321",
    }
    _configure_detail_mocks(
        monkeypatch,
        current_user_id=OWNER_ID,
        passation=passation,
    )

    response = client.get(
        f"/items/{ITEM_ID}",
        cookies={"access_token": "owner-token"},
    )

    assert response.status_code == 200
    assert "654321" in response.text
    assert "123456" not in response.text
    assert f"/reservations/{RESERVATION_ID}/passation/retrait" in response.text


def test_ac_ui_tiers_ne_voit_aucun_code_ni_formulaire_pin(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passation_calls = []
    _configure_detail_mocks(
        monkeypatch,
        current_user_id=55,
        passation={
            **_base_passation(),
            "code_retrait": "123456",
            "code_restitution": "654321",
        },
    )
    monkeypatch.setattr(
        items_router.api_client,
        "get_passation",
        lambda reservation_id, **_kwargs: passation_calls.append(reservation_id),
    )

    response = client.get(
        f"/items/{ITEM_ID}",
        cookies={"access_token": "third-party-token"},
    )

    assert response.status_code == 200
    assert "123456" not in response.text
    assert "654321" not in response.text
    assert "Passation par code PIN" not in response.text
    assert "/passation/retrait" not in response.text
    assert "/passation/restitution" not in response.text
    assert passation_calls == []


def test_ac_ui_preteur_soumission_verrouillee_affiche_erreur(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passation = {
        **_base_passation(),
        "code_restitution": "654321",
        "tentatives_retrait": 3,
    }
    _configure_detail_mocks(
        monkeypatch,
        current_user_id=OWNER_ID,
        passation=passation,
    )

    def reject_retrait(_reservation_id, _code, **_kwargs):
        raise ApiError(423, "Code de retrait verrouillé après 3 tentatives")

    monkeypatch.setattr(
        reservations_router.api_client,
        "validate_passation_retrait",
        reject_retrait,
    )

    response = client.post(
        f"/reservations/{RESERVATION_ID}/passation/retrait",
        data={"item_id": ITEM_ID, "code": "000000"},
        cookies={"access_token": "owner-token"},
    )

    assert response.status_code == 423
    assert "verrouillé après 3 tentatives" in response.text
    assert "654321" in response.text
    assert "/reservations/22/terminer" not in response.text


def test_ac_ui_emprunteur_restitution_hors_statut_active_affiche_conflit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_detail_mocks(
        monkeypatch,
        current_user_id=BORROWER_ID,
        passation=_base_passation(),
        statut="terminee",
    )

    def reject_restitution(_reservation_id, _code, **_kwargs):
        raise ApiError(409, "La réservation n'est pas active")

    monkeypatch.setattr(
        reservations_router.api_client,
        "validate_passation_restitution",
        reject_restitution,
    )

    response = client.post(
        f"/reservations/{RESERVATION_ID}/passation/restitution",
        data={"item_id": ITEM_ID, "code": "000000"},
        cookies={"access_token": "borrower-token"},
    )

    assert response.status_code == 409
    assert "La réservation n'est pas active" in unescape(response.text)
    assert "Passation par code PIN" not in response.text

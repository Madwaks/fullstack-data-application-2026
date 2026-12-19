import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app

ITEM = {
    "id": 8,
    "titre": "Perceuse",
    "description": "Perceuse sans fil",
    "tarif_jour": "12.00",
    "disponible": False,
    "owner": {"id": 2, "display_name": "Prêteur"},
}
FAVORI = {"id": 13, "item": ITEM, "alerte_active": True}
ALERTE = {
    "id": 17,
    "item": ITEM,
    "created_at": "2026-12-19T10:00:00",
    "lue": False,
}


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def _mock_item_detail(monkeypatch, *, user_id: int, item: dict = ITEM) -> None:
    monkeypatch.setattr(api_client, "get_item", lambda _item_id: item)
    monkeypatch.setattr(
        api_client,
        "get_item_avis",
        lambda _item_id: {"moyenne": None, "nombre_avis": 0, "avis": []},
    )
    monkeypatch.setattr(api_client, "get_me", lambda _token: {"id": user_id})
    monkeypatch.setattr(api_client, "list_favoris", lambda **_kwargs: [FAVORI])
    monkeypatch.setattr(
        api_client,
        "list_item_reservations",
        lambda _item_id, **_kwargs: [],
    )


def test_api_client_favoris_alertes_et_disponibilite_transmet_les_jetons() -> None:
    requests = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "DELETE":
            return httpx.Response(204)
        if request.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json={"id": 8})

    client = ApiClient("http://backend")
    previous_http = client._http
    client._http = httpx.Client(
        base_url="http://backend",
        transport=httpx.MockTransport(handle_request),
    )
    previous_http.close()
    try:
        client.list_favoris(token="member-token")
        client.add_favori(8, token="member-token")
        client.remove_favori(8, token="member-token")
        client.set_favori_alert(8, True, token="member-token")
        client.list_alertes(token="member-token")
        client.mark_alerte_as_read(17, token="member-token")
        client.update_item(8, {"disponible": True}, token="member-token")
    finally:
        client._http.close()

    assert [(request.method, request.url.path) for request in requests] == [
        ("GET", "/favoris"),
        ("POST", "/items/8/favoris"),
        ("DELETE", "/items/8/favoris"),
        ("PUT", "/items/8/favoris/alerte"),
        ("GET", "/alertes"),
        ("PATCH", "/alertes/17/lue"),
        ("PATCH", "/items/8"),
    ]
    assert all(
        request.headers["Authorization"] == "Bearer member-token"
        for request in requests
    )
    assert json.loads(requests[3].read()) == {"active": True}
    assert json.loads(requests[6].read()) == {"disponible": True}


def test_pages_personnelles_invitent_les_visiteurs_a_se_connecter(
    client: TestClient,
) -> None:
    for path in ("/favoris", "/alertes"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == f"/connexion?suivant={path}"


def test_favoris_et_alertes_affichent_etat_et_nombre_non_lu(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_client, "list_favoris", lambda **_kwargs: [FAVORI])
    monkeypatch.setattr(api_client, "list_alertes", lambda **_kwargs: [ALERTE])

    favoris = client.get("/favoris", cookies={"access_token": "member-token"})
    assert favoris.status_code == 200
    assert "Perceuse" in favoris.text
    assert "Désactiver" in favoris.text

    alertes = client.get("/alertes", cookies={"access_token": "member-token"})
    assert alertes.status_code == 200
    assert "1 alerte non lue" in alertes.text
    assert "Non lue" in alertes.text
    assert 'action="/alertes/17/lue"' in alertes.text

    monkeypatch.setattr(
        api_client,
        "list_alertes",
        lambda **_kwargs: [{**ALERTE, "lue": True}],
    )
    lues = client.get("/alertes", cookies={"access_token": "member-token"})
    assert "0 alertes non lues" in lues.text
    assert "Lue" in lues.text
    assert 'action="/alertes/17/lue"' not in lues.text


def test_detail_propose_favori_alerte_et_action_proprietaire(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_item_detail(monkeypatch, user_id=4)
    emprunteur = client.get(
        "/items/8",
        cookies={"access_token": "member-token"},
    )
    assert emprunteur.status_code == 200
    assert "Retirer des favoris" in emprunteur.text
    assert "Alerte de disponibilité : active" in emprunteur.text

    item_indisponible = {**ITEM, "disponible": False}
    _mock_item_detail(monkeypatch, user_id=2, item=item_indisponible)
    proprietaire = client.get(
        "/items/8",
        cookies={"access_token": "owner-token"},
    )
    assert proprietaire.status_code == 200
    assert "Remettre l'objet en disponibilité" in proprietaire.text
    assert "Ajouter aux favoris" not in proprietaire.text

    calls = []
    monkeypatch.setattr(
        api_client,
        "update_item",
        lambda item_id, data, token: calls.append((item_id, data, token)),
    )
    response = client.post(
        "/items/8/disponibilite",
        cookies={"access_token": "owner-token"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/items/8?disponibilite=ok"
    assert calls == [(8, {"disponible": True}, "owner-token")]


def test_actions_ajout_favori_et_acquittement_alertes(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_item_detail(monkeypatch, user_id=4)
    monkeypatch.setattr(api_client, "add_favori", lambda *_args, **_kwargs: FAVORI)
    ajout = client.post(
        "/items/8/favoris",
        cookies={"access_token": "member-token"},
        follow_redirects=False,
    )
    assert ajout.status_code == 303
    assert ajout.headers["location"] == "/items/8?ajout=ok"

    calls = []
    monkeypatch.setattr(
        api_client,
        "mark_alerte_as_read",
        lambda alerte_id, token: calls.append((alerte_id, token)),
    )
    lecture = client.post(
        "/alertes/17/lue",
        cookies={"access_token": "member-token"},
        follow_redirects=False,
    )
    assert lecture.status_code == 303
    assert lecture.headers["location"] == "/alertes?lecture=ok"
    assert calls == [(17, "member-token")]


def test_actions_retrait_et_activation_alerte(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []
    monkeypatch.setattr(
        api_client,
        "remove_favori",
        lambda item_id, token: calls.append(("remove", item_id, token)),
    )
    monkeypatch.setattr(
        api_client,
        "set_favori_alert",
        lambda item_id, active, token: calls.append(
            ("alert", item_id, active, token)
        ),
    )

    retrait = client.post(
        "/favoris/8/supprimer",
        cookies={"access_token": "member-token"},
        follow_redirects=False,
    )
    assert retrait.status_code == 303
    assert retrait.headers["location"] == "/favoris?retrait=ok"

    activation = client.post(
        "/favoris/8/alerte",
        data={"active": "true"},
        cookies={"access_token": "member-token"},
        follow_redirects=False,
    )
    assert activation.status_code == 303
    assert activation.headers["location"] == "/favoris?alerte=ok"
    assert calls == [
        ("remove", 8, "member-token"),
        ("alert", 8, True, "member-token"),
    ]


def test_refus_api_est_affiche_sur_la_fiche_objet(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_item_detail(monkeypatch, user_id=4)

    def reject_add(*_args, **_kwargs):
        raise ApiError(409, "Objet déjà dans les favoris")

    monkeypatch.setattr(
        api_client,
        "add_favori",
        reject_add,
    )

    response = client.post(
        "/items/8/favoris",
        cookies={"access_token": "member-token"},
    )
    assert response.status_code == 409
    assert "Objet déjà dans les favoris" in response.text


def test_detail_visiteur_est_invite_a_se_connecter(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_client, "get_item", lambda _item_id: ITEM)
    monkeypatch.setattr(
        api_client,
        "get_item_avis",
        lambda _item_id: {"moyenne": None, "nombre_avis": 0, "avis": []},
    )

    response = client.get("/items/8")
    assert response.status_code == 200
    assert "Connectez-vous" in response.text
    assert "Ajouter aux favoris" not in response.text

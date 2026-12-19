import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


DEMANDE = {
    "id": 31,
    "demandeur_id": 7,
    "titre": "Perceuse urgente",
    "description": "Pour monter une étagère",
    "date_debut": "2026-07-10",
    "date_fin": "2026-07-12",
    "budget_max_jour": "10.00",
    "statut": "ouverte",
    "propositions": [
        {
            "id": 41,
            "demande_id": 31,
            "item_id": 51,
            "preteur_id": 8,
            "message": "Batterie incluse",
            "statut": "en_attente",
            "item": {
                "id": 51,
                "titre": "Perceuse déjà proposée",
                "tarif_jour": "8.00",
                "owner": {"id": 8, "display_name": "Sam"},
            },
        }
    ],
}
ITEM = {
    "id": 52,
    "titre": "Perceuse premium",
    "tarif_jour": "20.00",
    "disponible": True,
    "owner": {"id": 9, "display_name": "Alex"},
}


class DemandesUiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()

    def _mock_detail(
        self,
        stack: ExitStack,
        *,
        user_id: int,
        demande: dict | None = None,
        items: list[dict] | None = None,
    ) -> None:
        stack.enter_context(
            patch.object(
                api_client,
                "get_demande",
                return_value=demande if demande is not None else dict(DEMANDE),
            )
        )
        stack.enter_context(
            patch.object(api_client, "get_me", return_value={"id": user_id})
        )
        stack.enter_context(
            patch.object(
                api_client,
                "list_items",
                return_value=items if items is not None else [dict(ITEM)],
            )
        )

    def test_api_client_demandes_transmet_les_jetons_par_appel(self) -> None:
        requests = []

        def handle_request(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if request.method == "GET" and request.url.path in ("/demandes", "/items"):
                return httpx.Response(200, json=[])
            return httpx.Response(200, json={"id": 31})

        client = ApiClient("http://backend")
        previous_http = client._http
        client._http = httpx.Client(
            base_url="http://backend",
            transport=httpx.MockTransport(handle_request),
        )
        previous_http.close()
        try:
            client.list_demandes(token="requester-token")
            client.create_demande({"titre": "Test"}, token="requester-token")
            client.get_demande(31, token="requester-token")
            client.cancel_demande(31, token="requester-token")
            client.create_proposition(
                31, 52, "Message", token="lender-token"
            )
            client.accept_proposition(41, token="requester-token")
            client.list_items(owner_id=9, disponible=True, token="lender-token")
        finally:
            client._http.close()

        self.assertEqual(
            [(request.method, request.url.path) for request in requests],
            [
                ("GET", "/demandes"),
                ("POST", "/demandes"),
                ("GET", "/demandes/31"),
                ("POST", "/demandes/31/annuler"),
                ("POST", "/demandes/31/propositions"),
                ("POST", "/propositions/41/accepter"),
                ("GET", "/items"),
            ],
        )
        self.assertEqual(
            [request.headers["Authorization"] for request in requests],
            [
                "Bearer requester-token",
                "Bearer requester-token",
                "Bearer requester-token",
                "Bearer requester-token",
                "Bearer lender-token",
                "Bearer requester-token",
                "Bearer lender-token",
            ],
        )
        self.assertEqual(
            json.loads(requests[4].content),
            {"item_id": 52, "message": "Message"},
        )
        self.assertEqual(
            dict(requests[6].url.params),
            {"owner_id": "9", "disponible": "true"},
        )
        self.assertNotIn("token", vars(client))

    def test_ui_demandes_liste_et_formulaire_publication_authentifie(self) -> None:
        with patch.object(api_client, "list_demandes", return_value=[DEMANDE]):
            response = self.client.get(
                "/demandes",
                cookies={"access_token": "requester-token"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Perceuse urgente", response.text)
        self.assertIn("Recherche urgente", response.text)

        with patch.object(
            api_client, "create_demande", return_value={"id": 32}
        ) as create:
            response = self.client.post(
                "/demandes",
                data={
                    "titre": "Nouvelle demande",
                    "description": "",
                    "date_debut": "2026-07-10",
                    "date_fin": "2026-07-12",
                    "budget_max_jour": "25.00",
                },
                cookies={"access_token": "requester-token"},
                follow_redirects=False,
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/demandes/32?creation=ok")
        self.assertEqual(create.call_args.kwargs["token"], "requester-token")
        self.assertIsNone(create.call_args.args[0]["description"])

    def test_ui_demande_detail_actions_visibles_selon_role_et_statut(self) -> None:
        stack = ExitStack()
        self.addCleanup(stack.close)
        self._mock_detail(stack, user_id=7)

        response = self.client.get(
            "/demandes/31",
            cookies={"access_token": "requester-token"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/demandes/31/annuler"', response.text)
        self.assertIn('action="/propositions/41/accepter"', response.text)
        self.assertNotIn('action="/demandes/31/propositions"', response.text)

        closed_demande = {**DEMANDE, "statut": "annulee"}
        stack.enter_context(
            patch.object(api_client, "get_demande", return_value=closed_demande)
        )
        stack.enter_context(
            patch.object(api_client, "get_me", return_value={"id": 9})
        )
        closed = self.client.get(
            "/demandes/31",
            cookies={"access_token": "lender-token"},
        )
        self.assertEqual(closed.status_code, 200)
        self.assertNotIn('action="/demandes/31/annuler"', closed.text)
        self.assertNotIn('action="/demandes/31/propositions"', closed.text)
        self.assertNotIn('action="/propositions/41/accepter"', closed.text)

    def test_ui_proposition_limitee_aux_objets_du_preteur_et_affiche_budget(self) -> None:
        list_items = patch.object(
            api_client,
            "list_items",
            return_value=[dict(ITEM), {**ITEM, "id": 51}],
        )
        stack = ExitStack()
        self.addCleanup(stack.close)
        self._mock_detail(stack, user_id=9)
        mocked_list_items = stack.enter_context(list_items)

        response = self.client.get(
            "/demandes/31",
            cookies={"access_token": "lender-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('action="/demandes/31/propositions"', response.text)
        self.assertIn("au-dessus du budget de", response.text)
        self.assertIn("dépasse le budget", response.text)
        self.assertNotIn('<option value="51"', response.text)
        mocked_list_items.assert_called_once_with(
            owner_id=9,
            disponible=True,
            token="lender-token",
        )

    def test_utilisateur_sans_item_ne_voit_pas_le_formulaire_de_proposition(self) -> None:
        stack = ExitStack()
        self.addCleanup(stack.close)
        self._mock_detail(stack, user_id=12, items=[])

        response = self.client.get(
            "/demandes/31",
            cookies={"access_token": "third-party-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('action="/demandes/31/propositions"', response.text)
        self.assertIn("aucun objet disponible", response.text)

    def test_actions_demande_redirigent_apres_succes(self) -> None:
        with patch.object(api_client, "cancel_demande", return_value=DEMANDE):
            response = self.client.post(
                "/demandes/31/annuler",
                cookies={"access_token": "requester-token"},
                follow_redirects=False,
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/demandes/31?annulation=ok")

        with patch.object(
            api_client, "create_proposition", return_value={"id": 42}
        ):
            response = self.client.post(
                "/demandes/31/propositions",
                data={"item_id": "52", "message": "Disponible demain"},
                cookies={"access_token": "lender-token"},
                follow_redirects=False,
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/demandes/31?proposition=ok")

        with patch.object(
            api_client, "accept_proposition", return_value={"id": 41}
        ):
            response = self.client.post(
                "/propositions/41/accepter",
                data={"demande_id": "31"},
                cookies={"access_token": "requester-token"},
                follow_redirects=False,
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/demandes/31?acceptation=ok")

    def test_ui_actions_demandes_affichent_erreurs_api_et_redirigent_303(self) -> None:
        stack = ExitStack()
        self.addCleanup(stack.close)
        self._mock_detail(stack, user_id=9)

        for status_code in (403, 404, 409, 422):
            with patch.object(
                api_client,
                "create_proposition",
                side_effect=ApiError(status_code, f"Erreur {status_code}"),
            ):
                response = self.client.post(
                    "/demandes/31/propositions",
                    data={"item_id": "52", "message": ""},
                    cookies={"access_token": "lender-token"},
                )
            self.assertEqual(response.status_code, status_code)
            self.assertIn(f"Erreur {status_code}", response.text)

    def test_creation_invalide_affiche_erreur_422_sur_la_liste(self) -> None:
        with patch.object(
            api_client,
            "create_demande",
            side_effect=ApiError(422, "Le budget doit être supérieur à zéro"),
        ), patch.object(api_client, "list_demandes", return_value=[]):
            response = self.client.post(
                "/demandes",
                data={
                    "titre": "Demande invalide",
                    "date_debut": "2026-07-12",
                    "date_fin": "2026-07-10",
                    "budget_max_jour": "0",
                },
                cookies={"access_token": "requester-token"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("Le budget doit être supérieur à zéro", response.text)
        self.assertIn('value="Demande invalide"', response.text)

    def test_pages_demandes_redirigent_les_utilisateurs_anonymes(self) -> None:
        response = self.client.get("/demandes", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(
            response.headers["location"],
            "/connexion?suivant=/demandes",
        )

        response = self.client.get("/demandes/31", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(
            response.headers["location"],
            "/connexion?suivant=/demandes/31",
        )

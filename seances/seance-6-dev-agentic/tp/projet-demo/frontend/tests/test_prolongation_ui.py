import json
import unittest
from contextlib import ExitStack
from datetime import date
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.main import app


ITEM = {
    "id": 7,
    "titre": "Caméra",
    "description": "Caméra de test",
    "tarif_jour": "25.00",
    "disponible": True,
    "owner": {"id": 1, "display_name": "Alice"},
}
AVIS = {"moyenne": None, "nombre_avis": 0, "avis": []}
RESERVATION = {
    "id": 70,
    "item_id": 7,
    "borrower_id": 2,
    "date_debut": "2026-12-10",
    "date_fin": "2026-12-12",
    "statut": "active",
}
DEMANDE_EN_ATTENTE = {
    "id": 71,
    "reservation_id": 70,
    "ancienne_date_fin": "2026-12-12",
    "nouvelle_date_fin": "2026-12-15",
    "motif": "Projet prolongé",
    "statut": "en_attente",
    "total_avant": "50.00",
    "total_propose": "125.00",
}


class ProlongationUiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()

    def _mock_detail_api(
        self,
        *,
        user_id: int,
        reservations: list[dict],
        histories: dict[int, list[dict]],
    ):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(api_client, "get_item", return_value=ITEM))
        stack.enter_context(
            patch.object(api_client, "get_item_avis", return_value=AVIS)
        )
        stack.enter_context(
            patch.object(
                api_client,
                "get_me",
                side_effect=lambda token: {"id": user_id},
            )
        )
        stack.enter_context(
            patch.object(api_client, "list_favoris", return_value=[])
        )
        stack.enter_context(
            patch.object(
                api_client,
                "list_item_reservations",
                return_value=reservations,
            )
        )
        stack.enter_context(
            patch.object(api_client, "get_etats_des_lieux", return_value={})
        )
        stack.enter_context(
            patch.object(
                api_client,
                "get_passation",
                return_value={
                    "reservation_id": 70,
                    "tentatives_retrait": 0,
                    "tentatives_restitution": 0,
                    "retrait_valide_at": None,
                    "restitution_valide_at": None,
                },
            )
        )
        return stack.enter_context(
            patch.object(
                api_client,
                "list_prolongations",
                side_effect=lambda reservation_id, token: histories.get(
                    reservation_id,
                    [],
                ),
            )
        )

    def test_api_client_prolongation_methods_transmit_token_per_call(self) -> None:
        requests = []

        def handle_request(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if request.method == "GET":
                return httpx.Response(200, json=[])
            return httpx.Response(200, json={"id": 71})

        client = ApiClient("http://backend")
        previous_http = client._http
        client._http = httpx.Client(
            base_url="http://backend",
            transport=httpx.MockTransport(handle_request),
        )
        previous_http.close()
        try:
            client.create_prolongation(
                70,
                date(2026, 12, 15),
                "Projet prolongé",
                token="borrower-token",
            )
            client.list_prolongations(70, token="borrower-token")
            client.accept_prolongation(71, token="owner-token")
            client.refuse_prolongation(71, token="owner-token")
        finally:
            client._http.close()

        self.assertEqual(
            [(request.method, request.url.path) for request in requests],
            [
                ("POST", "/reservations/70/prolongations"),
                ("GET", "/reservations/70/prolongations"),
                ("POST", "/prolongations/71/accepter"),
                ("POST", "/prolongations/71/refuser"),
            ],
        )
        self.assertEqual(
            [request.headers["Authorization"] for request in requests],
            [
                "Bearer borrower-token",
                "Bearer borrower-token",
                "Bearer owner-token",
                "Bearer owner-token",
            ],
        )
        self.assertEqual(
            json.loads(requests[0].content),
            {
                "nouvelle_date_fin": "2026-12-15",
                "motif": "Projet prolongé",
            },
        )

    def test_ui_prolongation_formulaire_visible_uniquement_emprunteur_eligible(
        self,
    ) -> None:
        reservations = [dict(RESERVATION)]
        histories: dict[int, list[dict]] = {70: []}
        self._mock_detail_api(
            user_id=2,
            reservations=reservations,
            histories=histories,
        )

        eligible = self.client.get(
            "/items/7",
            cookies={"access_token": "borrower-token"},
        )
        self.assertEqual(eligible.status_code, 200)
        self.assertIn('action="/reservations/70/prolongations"', eligible.text)

        histories[70] = [dict(DEMANDE_EN_ATTENTE)]
        pending = self.client.get(
            "/items/7",
            cookies={"access_token": "borrower-token"},
        )
        self.assertNotIn('action="/reservations/70/prolongations"', pending.text)

        histories[70] = []
        reservations[0]["statut"] = "terminee"
        inactive = self.client.get(
            "/items/7",
            cookies={"access_token": "borrower-token"},
        )
        self.assertNotIn('action="/reservations/70/prolongations"', inactive.text)

    def test_ui_prolongation_actions_visibles_uniquement_proprietaire(self) -> None:
        user = {"id": 1}
        histories = {70: [dict(DEMANDE_EN_ATTENTE)]}
        reservation = dict(RESERVATION)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(api_client, "get_item", return_value=ITEM))
        stack.enter_context(
            patch.object(api_client, "get_item_avis", return_value=AVIS)
        )
        stack.enter_context(
            patch.object(
                api_client,
                "get_me",
                side_effect=lambda token: user,
            )
        )
        stack.enter_context(
            patch.object(api_client, "list_favoris", return_value=[])
        )
        stack.enter_context(
            patch.object(
                api_client,
                "list_item_reservations",
                return_value=[reservation],
            )
        )
        stack.enter_context(
            patch.object(api_client, "get_etats_des_lieux", return_value={})
        )
        stack.enter_context(
            patch.object(
                api_client,
                "get_passation",
                return_value={
                    "reservation_id": 70,
                    "tentatives_retrait": 0,
                    "tentatives_restitution": 0,
                    "retrait_valide_at": None,
                    "restitution_valide_at": None,
                },
            )
        )
        stack.enter_context(
            patch.object(
                api_client,
                "list_prolongations",
                side_effect=lambda reservation_id, token: histories.get(
                    reservation_id,
                    [],
                ),
            )
        )

        owner_page = self.client.get(
            "/items/7",
            cookies={"access_token": "owner-token"},
        )
        self.assertIn('action="/prolongations/71/accepter"', owner_page.text)
        self.assertIn('action="/prolongations/71/refuser"', owner_page.text)
        self.assertNotIn('action="/reservations/70/prolongations"', owner_page.text)

        reservation["statut"] = "terminee"
        inactive_owner_page = self.client.get(
            "/items/7",
            cookies={"access_token": "owner-token"},
        )
        self.assertNotIn('action="/prolongations/71/accepter"', inactive_owner_page.text)
        self.assertNotIn('action="/prolongations/71/refuser"', inactive_owner_page.text)

        reservation["statut"] = "active"
        user["id"] = 2
        borrower_page = self.client.get(
            "/items/7",
            cookies={"access_token": "borrower-token"},
        )
        self.assertNotIn('action="/prolongations/71/accepter"', borrower_page.text)
        self.assertNotIn('action="/prolongations/71/refuser"', borrower_page.text)

        user["id"] = 99
        third_party_page = self.client.get(
            "/items/7",
            cookies={"access_token": "third-party-token"},
        )
        self.assertNotIn('action="/prolongations/71/accepter"', third_party_page.text)
        self.assertNotIn('action="/prolongations/71/refuser"', third_party_page.text)

    def test_ui_prolongation_historique_visible_uniquement_aux_parties(self) -> None:
        history_mock = self._mock_detail_api(
            user_id=99,
            reservations=[dict(RESERVATION)],
            histories={70: [dict(DEMANDE_EN_ATTENTE)]},
        )

        anonymous_page = self.client.get("/items/7")
        self.assertNotIn("Projet prolongé", anonymous_page.text)
        self.assertNotIn(
            'action="/reservations/70/prolongations"',
            anonymous_page.text,
        )

        third_party_page = self.client.get(
            "/items/7",
            cookies={"access_token": "third-party-token"},
        )
        self.assertNotIn("Projet prolongé", third_party_page.text)
        self.assertNotIn(
            'action="/reservations/70/prolongations"',
            third_party_page.text,
        )
        history_mock.assert_not_called()

    def test_ui_prolongation_affiche_totaux_et_erreurs_de_conflit(self) -> None:
        self._mock_detail_api(
            user_id=2,
            reservations=[dict(RESERVATION)],
            histories={70: [{**DEMANDE_EN_ATTENTE, "statut": "refusee"}]},
        )
        create_mock = patch.object(
            api_client,
            "create_prolongation",
            side_effect=ApiError(409, "Ce créneau est déjà réservé."),
        )
        create_method = create_mock.start()
        self.addCleanup(create_mock.stop)

        detail = self.client.get(
            "/items/7",
            cookies={"access_token": "borrower-token"},
        )
        self.assertIn("Total avant : 50.00 €", detail.text)
        self.assertIn("total proposé : 125.00 €", detail.text)

        conflict = self.client.post(
            "/reservations/70/prolongations",
            data={
                "item_id": "7",
                "nouvelle_date_fin": "2026-12-15",
                "motif": "Projet prolongé",
            },
            cookies={"access_token": "borrower-token"},
        )

        self.assertEqual(conflict.status_code, 409)
        self.assertIn("Ce créneau est déjà réservé.", conflict.text)
        self.assertIn("Projet prolongé", conflict.text)
        create_method.assert_called_once_with(
            70,
            date(2026, 12, 15),
            "Projet prolongé",
            token="borrower-token",
        )

    def test_ui_prolongation_affiche_erreur_validation_422(self) -> None:
        self._mock_detail_api(
            user_id=2,
            reservations=[dict(RESERVATION)],
            histories={70: []},
        )
        with patch.object(
            api_client,
            "create_prolongation",
            side_effect=ApiError(422, "Le motif ne peut pas être vide."),
        ):
            response = self.client.post(
                "/reservations/70/prolongations",
                data={
                    "item_id": "7",
                    "nouvelle_date_fin": "2026-12-15",
                    "motif": "   ",
                },
                cookies={"access_token": "borrower-token"},
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("Le motif ne peut pas être vide.", response.text)
        self.assertIn('value="2026-12-15"', response.text)

    def test_ui_actions_prolongation_redirigent_apres_succes(self) -> None:
        with (
            patch.object(api_client, "create_prolongation") as create_mock,
            patch.object(api_client, "accept_prolongation") as accept_mock,
            patch.object(api_client, "refuse_prolongation") as refuse_mock,
        ):
            created = self.client.post(
                "/reservations/70/prolongations",
                data={
                    "item_id": "7",
                    "nouvelle_date_fin": "2026-12-15",
                    "motif": "Projet prolongé",
                },
                cookies={"access_token": "borrower-token"},
                follow_redirects=False,
            )
            accepted = self.client.post(
                "/prolongations/71/accepter",
                data={"item_id": "7"},
                cookies={"access_token": "owner-token"},
                follow_redirects=False,
            )
            refused = self.client.post(
                "/prolongations/71/refuser",
                data={"item_id": "7"},
                cookies={"access_token": "owner-token"},
                follow_redirects=False,
            )

        self.assertEqual(created.status_code, 303)
        self.assertEqual(created.headers["location"], "/items/7?prolongation=ok")
        self.assertEqual(accepted.status_code, 303)
        self.assertEqual(
            accepted.headers["location"],
            "/items/7?prolongation=acceptee",
        )
        self.assertEqual(refused.status_code, 303)
        self.assertEqual(
            refused.headers["location"],
            "/items/7?prolongation=refusee",
        )
        create_mock.assert_called_once_with(
            70,
            date(2026, 12, 15),
            "Projet prolongé",
            token="borrower-token",
        )
        accept_mock.assert_called_once_with(71, token="owner-token")
        refuse_mock.assert_called_once_with(71, token="owner-token")


if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.api_client import ApiClient, ApiError, api_client
from app.auth import local_path
from app.main import app


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, follow_redirects=False)
        self.addCleanup(self.client.close)

    def test_public_pages_and_post_only_logout(self):
        for path in ("/connexion", "/inscription"):
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/deconnexion").status_code, 405)
        with patch.object(api_client, "list_items", return_value=[]):
            self.assertIn("Se connecter", self.client.get("/items").text)

    def test_cookie_flags_secure_option_and_local_redirect(self):
        for secure in (False, True):
            with self.subTest(secure=secure), patch("app.routers.auth.COOKIE_SECURE", secure), patch.object(
                api_client, "login", return_value={"access_token": "opaque-token", "expires_in": 3600}
            ):
                response = self.client.post("/connexion", data={
                    "email": "alice@esiee.fr", "password": "motdepasse-alice", "suivant": "/items/new",
                })
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers["location"], "/items/new")
                cookie = response.headers["set-cookie"]
                for attribute in ("HttpOnly", "SameSite=lax", "Max-Age=3600", "Path=/"):
                    self.assertIn(attribute, cookie)
                self.assertEqual("Secure" in cookie, secure)

    def test_external_and_encoded_redirects_rejected(self):
        for target in ("https://example.com", "//example.com", "/\\example.com", "/%2fexample.com",
                       "%2f%2fexample.com", "/%255cexample.com", "/%0d%0aLocation:evil", "javascript:alert(1)"):
            with self.subTest(target=target), patch.object(api_client, "login", return_value={
                "access_token": "opaque-token", "expires_in": 3600,
            }):
                self.assertEqual(local_path(target), "/items")
                response = self.client.post("/connexion", data={
                    "email": "alice@esiee.fr", "password": "motdepasse-alice", "suivant": target,
                })
                self.assertEqual(response.headers["location"], "/items")
        self.assertEqual(local_path("/items/3?message=ok"), "/items/3?message=ok")

    def test_failed_login_keeps_email_never_password(self):
        password = "private-login-password"
        with patch.object(api_client, "login", side_effect=ApiError(401, "Invalid")):
            response = self.client.post("/connexion", data={"email": "alice@esiee.fr", "password": password})
        self.assertEqual(response.status_code, 401)
        self.assertIn("alice@esiee.fr", response.text)
        self.assertNotIn(password, response.text)
        self.assertIn("Max-Age=0", response.headers["set-cookie"])

    def test_register_prg_and_no_password_echo_on_error(self):
        payload = {"email": "alice@esiee.fr", "password": "private-register-password", "display_name": "Alice"}
        with patch.object(api_client, "register", return_value={"id": 1}):
            response = self.client.post("/inscription", data=payload)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["location"].startswith("/connexion?"))
        with patch.object(api_client, "register", side_effect=ApiError(409, "Email déjà utilisé")):
            response = self.client.post("/inscription", data=payload)
        self.assertEqual(response.status_code, 409)
        self.assertIn(payload["email"], response.text)
        self.assertNotIn(payload["password"], response.text)

    def test_backend_401_clears_cookie_and_preserves_return_page(self):
        self.client.cookies.set("access_token", "expired-token")
        with patch.object(api_client, "create_reservation", side_effect=ApiError(401, "Expired")):
            response = self.client.post("/items/7/reservations", data={
                "date_debut": "2026-12-01", "date_fin": "2026-12-05",
            })
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/connexion?suivant=%2Fitems%2F7")
        self.assertIn("Max-Age=0", response.headers["set-cookie"])

    def test_two_sessions_send_their_own_token(self):
        with TestClient(app, follow_redirects=False) as alice, TestClient(app, follow_redirects=False) as bob:
            alice.cookies.set("access_token", "alice-token")
            bob.cookies.set("access_token", "bob-token")
            with patch.object(api_client, "create_item", return_value={"id": 5}) as create:
                for client in (alice, bob, alice):
                    response = client.post("/items", data={"titre": "Objet", "tarif_jour": "5"})
                    self.assertEqual(response.status_code, 303)
            self.assertEqual([call.kwargs["token"] for call in create.call_args_list],
                             ["alice-token", "bob-token", "alice-token"])
            for call in create.call_args_list:
                self.assertNotIn("owner_id", call.args[0])

    def test_api_client_does_not_store_authorization(self):
        client = ApiClient("http://backend:8000")
        with patch("app.api_client.httpx.request", return_value=httpx.Response(200, json={"id": 1})) as send:
            for token in ("alice-token", "bob-token", None):
                client.create_item({"titre": "Objet", "tarif_jour": 5}, token=token)
        headers = [call.kwargs["headers"] for call in send.call_args_list]
        self.assertEqual(headers, [{"Authorization": "Bearer alice-token"},
                                   {"Authorization": "Bearer bob-token"}, {}])
        self.assertEqual(vars(client), {"base_url": "http://backend:8000"})

    def test_logout_deletes_cookie(self):
        self.client.cookies.set("access_token", "alice-token")
        response = self.client.post("/deconnexion")
        self.assertEqual(response.status_code, 303)
        self.assertIn("Max-Age=0", response.headers["set-cookie"])


if __name__ == "__main__":
    unittest.main()

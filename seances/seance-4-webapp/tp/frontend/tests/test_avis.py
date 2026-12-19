import unittest
from html.parser import HTMLParser
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api_client import ApiError, api_client
from app.main import app


class LoanForms(HTMLParser):
    """Read the form actions and controls rendered on an item page."""

    def __init__(self, html):
        super().__init__()
        self.forms = {}
        self.current = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.current = {**attrs, "scores": []}
            self.forms[attrs["action"]] = self.current
        elif self.current is not None:
            if tag in ("select", "textarea"):
                self.current[tag] = attrs["name"]
            elif tag == "option" and attrs.get("value"):
                self.current["scores"].append(attrs["value"])

    def handle_endtag(self, tag):
        if tag == "form":
            self.current = None


class LoanTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, follow_redirects=False)
        self.addCleanup(self.client.close)
        self.path = "/items/7/reservations/9"
        self.item = {
            "id": 7, "owner_id": 1, "owner": {"display_name": "Alice"}, "titre": "Camera",
            "tarif_jour": 8, "disponible": True, "rating_average": None, "review_count": 0,
        }
        self.loan = {
            "id": 9, "borrower_id": 2, "statut": "active", "has_review": False,
            "date_debut": "2026-01-01", "date_fin": "2026-01-02",
        }
        self.mock_api("get_item", return_value=self.item)
        self.me = self.mock_api("me", return_value={"id": 2})
        self.loans = self.mock_api("list_reservations", return_value=[self.loan])

    def mock_api(self, method, **options):
        mock = patch.object(api_client, method, **options)
        self.addCleanup(mock.stop)
        return mock.start()

    def test_public_rating(self):
        for count, average, text in [
            (0, None, "No reviews yet"),
            (1, 4, "Lender rating: 4.0/5 · 1 review"),
            (2, 4.5, "Lender rating: 4.5/5 · 2 reviews"),
            (3, 4, "Lender rating: 4.0/5 · 3 reviews"),
        ]:
            with self.subTest(count=count):
                self.item.update(review_count=count, rating_average=average)
                page = self.client.get("/items/7")
                self.assertEqual(page.status_code, 200)
                self.assertIn(f"<p>{text}</p>", page.text)
                if not count:
                    self.assertNotIn("Lender rating:", page.text)
                self.assertNotIn("Complete loan", page.text)
                self.assertNotIn("Leave a review", page.text)
        self.me.assert_not_called()
        self.loans.assert_not_called()

    def test_loan_actions_by_role_and_status(self):
        self.client.cookies.set("access_token", "token")
        for viewer, status, reviewed, complete, review in [
            (1, "active", False, True, False),
            (2, "active", False, False, False),
            (1, "terminee", False, False, False),
            (2, "terminee", False, False, True),
            (2, "terminee", True, False, False),
            (2, "annulee", False, False, False),
            (1, "annulee", False, False, False),
        ]:
            with self.subTest(viewer=viewer, status=status, reviewed=reviewed):
                self.me.return_value = {"id": viewer}
                self.loan.update(statut=status, has_review=reviewed)
                page = self.client.get("/items/7")
                self.assertEqual(page.status_code, 200)
                self.assertEqual("Complete loan" in page.text, complete)
                self.assertEqual("Leave a review" in page.text, review)
                forms = LoanForms(page.text).forms
                self.assertEqual(self.path + "/complete" in forms, complete)
                self.assertEqual(self.path + "/avis" in forms, review)
                if review:
                    form = forms[self.path + "/avis"]
                    self.assertEqual(form["select"], "note")
                    self.assertEqual(form["textarea"], "commentaire")
                    self.assertEqual(form["scores"], ["1", "2", "3", "4", "5"])
                self.assertEqual("Cancel reservation" in page.text, status == "active")
                self.assertEqual("Completed" in page.text, status == "terminee")
                self.assertEqual("Review submitted" in page.text, reviewed)
                self.me.assert_called_with(token="token")
                self.loans.assert_called_with(7, token="token")

    def test_authenticated_actions_forward_token_and_redirect(self):
        self.client.cookies.set("access_token", "token")
        send = self.mock_api("_request", return_value={})
        self.me.return_value = {"id": 1}
        form = LoanForms(self.client.get("/items/7").text).forms[self.path + "/complete"]
        response = self.client.request(form["method"], form["action"])
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["location"].startswith("/items/7?"))
        send.assert_called_once_with("POST", "/reservations/9/complete", token="token")
        self.me.return_value = {"id": 2}
        self.loan["statut"] = "terminee"
        form = LoanForms(self.client.get("/items/7").text).forms[self.path + "/avis"]
        for comment in ["", "Helpful"]:
            data = {form["select"]: form["scores"][-1], form["textarea"]: comment}
            response = self.client.request(form["method"], form["action"], data=data)
            self.assertEqual(response.status_code, 303)
            self.assertTrue(response.headers["location"].startswith("/items/7?"))
            send.assert_called_with("POST", "/reservations/9/avis", token="token",
                                    json={"note": 5, "commentaire": comment or None})

    def test_login_required_for_both_actions(self):
        for action, method in [("complete", "complete_reservation"), ("avis", "create_review")]:
            with patch.object(api_client, method, side_effect=ApiError(401, "Sign in")):
                response = self.client.post(f"{self.path}/{action}", data={"note": "5"})
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers["location"], "/connexion?suivant=%2Fitems%2F7")
                self.assertIn("Max-Age=0", response.headers["set-cookie"])

    def test_rejected_actions_show_errors(self):
        self.client.cookies.set("access_token", "token")
        for action, method, status, message in [
            ("complete", "complete_reservation", 403, "Only the lender can complete this loan."),
            ("complete", "complete_reservation", 404, "Reservation not found."),
            ("complete", "complete_reservation", 409, "Only active loans can be completed."),
            ("avis", "create_review", 403, "Only the borrower can review this loan."),
            ("avis", "create_review", 404, "Reservation not found."),
            ("avis", "create_review", 409, "You can only review a completed loan."),
            ("avis", "create_review", 409, "You have already reviewed this loan."),
        ]:
            with self.subTest(action=action, message=message):
                with patch.object(api_client, method, side_effect=ApiError(status, message)):
                    response = self.client.post(f"{self.path}/{action}", data={"note": "4"})
                    self.assertEqual(response.status_code, status)
                    self.assertIn(message, response.text)

    def test_bad_rating_keeps_comment_for_retry(self):
        self.client.cookies.set("access_token", "token")
        self.loan["statut"] = "terminee"
        self.mock_api("create_review", side_effect=ApiError(422, [{"loc": ["body", "note"]}]))
        response = self.client.post(self.path + "/avis", data={"note": "3.5", "commentaire": "Helpful"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("Select a whole number from 1 to 5.", response.text)
        self.assertIn("Helpful</textarea>", response.text)

    def test_bad_comment_does_not_report_a_rating_error(self):
        self.client.cookies.set("access_token", "token")
        self.loan["statut"] = "terminee"
        error = {"loc": ["body", "commentaire"], "type": "string_pattern_mismatch"}
        self.mock_api("create_review", side_effect=ApiError(422, [error]))
        response = self.client.post(self.path + "/avis", data={"note": "4", "commentaire": "a\x00b"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("Remove the null character from your comment.", response.text)
        self.assertNotIn("Select a whole number", response.text)


class ReservationPaginationTests(unittest.TestCase):
    def test_latest_loan_remains_accessible(self):
        with patch.object(api_client, "_request", side_effect=[list(range(100)), [100]]) as send:
            self.assertEqual(api_client.list_reservations(7, token="token"), list(range(101)))
            send.assert_called_with("GET", "/reservations", token="token",
                                    params={"item_id": 7, "skip": 100, "limit": 100})

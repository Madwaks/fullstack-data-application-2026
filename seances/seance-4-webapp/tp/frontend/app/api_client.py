import os
from typing import Any
import httpx

class ApiError(Exception):
    def __init__(self, status_code: int, detail: Any):
        super().__init__(str(detail))
        self.status_code, self.detail = status_code, detail

    def messages(self):
        if isinstance(self.detail, list):
            return [f"{e.get('loc', ['requête'])[-1]} : {e.get('msg', 'Valeur invalide')}" for e in self.detail]
        return [str(self.detail)]

class ApiClient:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')

    def _request(self, method, path, *, token=None, **kwargs):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            response = httpx.request(method, self.base_url + path, timeout=10, headers=headers, **kwargs)
        except httpx.RequestError as exc:
            raise ApiError(503, 'Service indisponible') from exc
        if response.is_error:
            try:
                detail = response.json().get('detail', response.text)
            except ValueError:
                detail = response.text
            raise ApiError(response.status_code, detail)
        return response.json() if response.content else None

    def list_items(self):
        return self._request('GET', '/items')

    def get_item(self, item_id):
        return self._request('GET', f'/items/{item_id}')

    def create_item(self, data, *, token):
        return self._request('POST', '/items', token=token, json=data)

    def list_reservations(self, item_id, *, token):
        return self._request('GET', '/reservations', token=token, params={'item_id': item_id})

    def create_reservation(self, data, *, token):
        return self._request('POST', '/reservations', token=token, json=data)

    def cancel_reservation(self, reservation_id, statut, *, token):
        return self._request('PATCH', f'/reservations/{reservation_id}', token=token, json={'statut': statut})

    def login(self, email, password):
        return self._request("POST", "/auth/login", data={"username": email, "password": password})

    def register(self, email, password, display_name):
        return self._request("POST", "/auth/register", json={
            "email": email, "password": password, "display_name": display_name,
        })

    def me(self, *, token):
        return self._request("GET", "/auth/me", token=token)

api_client = ApiClient(os.environ['API_BASE_URL'])

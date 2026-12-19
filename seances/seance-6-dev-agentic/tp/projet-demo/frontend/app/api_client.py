import os
from datetime import date
from typing import Any, List

import httpx


class ApiError(Exception):
    """Erreur levée lors d'un échec de l'API REST."""

    def __init__(self, status_code: int, detail: Any) -> None:
        super().__init__(f"{status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail

    def messages(self) -> List[str]:
        """Transforme le détail d'erreur en liste de messages lisibles."""
        if isinstance(self.detail, str):
            return [self.detail]
        if isinstance(self.detail, list):
            res = []
            for err in self.detail:
                if isinstance(err, dict):
                    loc = err.get("loc", [])
                    field = loc[-1] if loc else "Champ"
                    msg = err.get("msg", "Valeur invalide")
                    res.append(f"{field} : {msg}")
                else:
                    res.append(str(err))
            return res
        return ["Une erreur est survenue."]


class ApiClient:
    """Porte d'entrée unique du frontend vers l'API du backend (sans état utilisateur)."""

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self._http = httpx.Client(base_url=base_url, timeout=timeout)

    @staticmethod
    def _auth_headers(token: str | None) -> dict[str, str]:
        if not token:
            return {}
        return {"Authorization": f"Bearer {token}"}

    def _send(
        self,
        method: str,
        url: str,
        *,
        token: str | None = None,
        **kwargs: Any,
    ) -> Any:
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.update(self._auth_headers(token))

        try:
            response = self._http.request(method, url, headers=headers, **kwargs)
        except httpx.RequestError as exc:
            raise ApiError(503, "Le service backend est indisponible.") from exc

        if response.is_error:
            try:
                detail = response.json().get("detail")
            except Exception:
                detail = response.text
            raise ApiError(response.status_code, detail)

        return response.json() if response.content else None

    def register(self, email: str, password: str, display_name: str) -> dict[str, Any]:
        return self._send(
            "POST",
            "/auth/register",
            json={
                "email": email,
                "password": password,
                "display_name": display_name,
            },
        )

    def login(self, email: str, password: str) -> dict[str, Any]:
        return self._send(
            "POST",
            "/auth/login",
            data={"username": email, "password": password},
        )

    def get_me(self, token: str) -> dict[str, Any]:
        return self._send("GET", "/auth/me", token=token)

    def list_items(
        self,
        owner_id: int | None = None,
        disponible: bool | None = None,
        token: str | None = None,
    ) -> List[dict[str, Any]]:
        params = {}
        if owner_id is not None:
            params["owner_id"] = owner_id
        if disponible is not None:
            params["disponible"] = disponible
        return self._send("GET", "/items", params=params or None, token=token)

    def list_demandes(self, token: str | None) -> List[dict[str, Any]]:
        return self._send("GET", "/demandes", token=token)

    def create_demande(
        self, data: dict[str, Any], token: str | None
    ) -> dict[str, Any]:
        return self._send("POST", "/demandes", json=data, token=token)

    def get_demande(self, demande_id: int, token: str | None) -> dict[str, Any]:
        return self._send("GET", f"/demandes/{demande_id}", token=token)

    def cancel_demande(self, demande_id: int, token: str | None) -> dict[str, Any]:
        return self._send(
            "POST", f"/demandes/{demande_id}/annuler", token=token
        )

    def create_proposition(
        self,
        demande_id: int,
        item_id: int,
        message: str | None,
        token: str | None,
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/demandes/{demande_id}/propositions",
            json={"item_id": item_id, "message": message},
            token=token,
        )

    def accept_proposition(
        self, proposition_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST", f"/propositions/{proposition_id}/accepter", token=token
        )

    def get_item(self, item_id: int) -> dict[str, Any]:
        return self._send("GET", f"/items/{item_id}")

    def update_item(
        self, item_id: int, data: dict[str, Any], token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "PATCH",
            f"/items/{item_id}",
            json=data,
            token=token,
        )

    def get_item_avis(self, item_id: int) -> dict[str, Any]:
        return self._send("GET", f"/items/{item_id}/avis")

    def list_favoris(self, token: str | None) -> List[dict[str, Any]]:
        return self._send("GET", "/favoris", token=token)

    def add_favori(self, item_id: int, token: str | None) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/items/{item_id}/favoris",
            token=token,
        )

    def remove_favori(self, item_id: int, token: str | None) -> None:
        self._send("DELETE", f"/items/{item_id}/favoris", token=token)

    def set_favori_alert(
        self, item_id: int, active: bool, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "PUT",
            f"/items/{item_id}/favoris/alerte",
            json={"active": active},
            token=token,
        )

    def list_alertes(self, token: str | None) -> List[dict[str, Any]]:
        return self._send("GET", "/alertes", token=token)

    def mark_alerte_as_read(
        self, alerte_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "PATCH",
            f"/alertes/{alerte_id}/lue",
            token=token,
        )

    def create_item(self, data: dict[str, Any], token: str | None) -> dict[str, Any]:
        return self._send("POST", "/items", json=data, token=token)

    def list_item_reservations(
        self, item_id: int, token: str | None = None
    ) -> List[dict[str, Any]]:
        return self._send(
            "GET", "/reservations", params={"item_id": item_id}, token=token
        )

    def create_reservation(
        self,
        item_id: int,
        date_debut: date,
        date_fin: date,
        token: str | None,
    ) -> dict[str, Any]:
        payload = {
            "item_id": item_id,
            "date_debut": date_debut.isoformat(),
            "date_fin": date_fin.isoformat(),
        }
        return self._send("POST", "/reservations", json=payload, token=token)

    def cancel_reservation(
        self, reservation_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST", f"/reservations/{reservation_id}/annuler", token=token
        )

    def complete_reservation(
        self, reservation_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST", f"/reservations/{reservation_id}/terminer", token=token
        )

    def get_passation(
        self, reservation_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "GET",
            f"/reservations/{reservation_id}/passation",
            token=token,
        )

    def validate_passation_retrait(
        self, reservation_id: int, code: str, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/passation/retrait",
            json={"code": code},
            token=token,
        )

    def validate_passation_restitution(
        self, reservation_id: int, code: str, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/passation/restitution",
            json={"code": code},
            token=token,
        )

    def get_etats_des_lieux(
        self, reservation_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "GET",
            f"/reservations/{reservation_id}/etats-des-lieux",
            token=token,
        )
     
    def create_etat_des_lieux_depart(
        self,
        reservation_id: int,
        data: dict[str, Any],
        token: str | None,
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/etats-des-lieux/depart",
            json=data,
            token=token,
        )
      
    def create_etat_des_lieux_retour(
        self,
        reservation_id: int,
        data: dict[str, Any],
        token: str | None,
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/etats-des-lieux/retour",
            json=data,
            token=token,
        )

    def create_litige_reponse(
        self,
        reservation_id: int,
        reponse_emprunteur: str,
        token: str | None,
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/litige/reponse",
            json={"reponse_emprunteur": reponse_emprunteur},
            token=token,
        )

    def create_avis(
        self,
        reservation_id: int,
        note: int,
        commentaire: str | None,
        token: str | None,
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/avis",
            json={"note": note, "commentaire": commentaire},
            token=token,
        )

    def create_prolongation(
        self,
        reservation_id: int,
        nouvelle_date_fin: date,
        motif: str,
        token: str | None,
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/reservations/{reservation_id}/prolongations",
            json={
                "nouvelle_date_fin": nouvelle_date_fin.isoformat(),
                "motif": motif,
            },
            token=token,
        )

    def list_prolongations(
        self, reservation_id: int, token: str | None
    ) -> List[dict[str, Any]]:
        return self._send(
            "GET",
            f"/reservations/{reservation_id}/prolongations",
            token=token,
        )

    def accept_prolongation(
        self, prolongation_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/prolongations/{prolongation_id}/accepter",
            token=token,
        )

    def refuse_prolongation(
        self, prolongation_id: int, token: str | None
    ) -> dict[str, Any]:
        return self._send(
            "POST",
            f"/prolongations/{prolongation_id}/refuser",
            token=token,
        )


api_client = ApiClient(base_url=os.getenv("API_BASE_URL", "http://backend:8000"))
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.exceptions import Forbidden
from app.core.security import create_access_token, verify_password
from app.models import User
from app.services.item import ItemService

PASSWORD = "motdepasse-alice"
REGISTER = {"email": "new@esiee.fr", "password": PASSWORD, "display_name": "Nouveau"}


def assert_unauthorized(response):
    assert response.status_code == 401, response.text
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json() == {"detail": "Authentification requise ou invalide."}


def test_registration_hash_and_duplicate(client, db):
    response = client.post("/auth/register", json=REGISTER)
    assert response.status_code == 201
    assert set(response.json()) == {"id", "email", "display_name"}
    user = db.scalar(select(User).where(User.email == REGISTER["email"]))
    assert user.password_hash != PASSWORD
    assert verify_password(PASSWORD, user.password_hash)
    assert client.post("/auth/register", json=REGISTER).status_code == 409
    assert client.post("/auth/register", json={**REGISTER, "email": "NEW@ESIEE.FR"}).status_code == 409


@pytest.mark.parametrize("changes", [{"email": "pas-un-email"}, {"password": "1234"},
    {"password": "x" * 200}, {"display_name": ""}, {"display_name": "   "}, {"display_name": "x" * 81}])
def test_invalid_registration_never_echoes_password(client, changes):
    response = client.post("/auth/register", json={**REGISTER, **changes})
    assert response.status_code == 422
    assert REGISTER["password"] not in response.text
    assert changes.get("password", "not-present") not in response.text


def test_successful_login_and_me(client):
    user = client.post("/auth/register", json=REGISTER).json()
    response = client.post("/auth/login", data={"username": REGISTER["email"], "password": PASSWORD})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["token_type"] == "bearer" and result["expires_in"] == 3600
    me = client.get("/auth/me", headers={"Authorization": "Bearer " + result["access_token"]})
    assert me.status_code == 200 and me.json() == user


@pytest.mark.parametrize("email,password", [(REGISTER["email"], "wrong-password"),
    ("absent@esiee.fr", PASSWORD), ("demo@esiee.fr", PASSWORD)])
def test_login_failures_identical(client, db, email, password):
    client.post("/auth/register", json=REGISTER)
    db.add(User(email="demo@esiee.fr", display_name="Démo", password_hash="x"))
    db.flush()
    assert_unauthorized(client.post("/auth/login", data={"username": email, "password": password}))


@pytest.mark.parametrize("role", ["anonymous", "alice", "bob"])
@pytest.mark.parametrize("action", ["list", "detail", "create", "put", "patch", "delete", "me"])
def test_item_authorization_matrix(request, role, action, item_velo):
    client = request.getfixturevalue("client" if role == "anonymous" else "client_" + role)
    path = f"/items/{item_velo['id']}"
    payload = {"titre": "Tente", "tarif_jour": 12}
    method, url, body = {
        "list": ("get", "/items", None), "detail": ("get", path, None),
        "create": ("post", "/items", payload), "put": ("put", path, payload),
        "patch": ("patch", path, {"titre": "Tente"}), "delete": ("delete", path, None),
        "me": ("get", "/auth/me", None),
    }[action]
    response = client.request(method, url, **({"json": body} if body is not None else {}))
    if action in ("list", "detail"):
        assert response.status_code == 200
    elif role == "anonymous":
        assert_unauthorized(response)
    elif action in ("put", "patch", "delete") and role == "bob":
        assert response.status_code == 403
    else:
        assert response.status_code == (201 if action == "create" else 204 if action == "delete" else 200)


@pytest.mark.parametrize("role", ["anonymous", "alice", "bob", "charlie"])
@pytest.mark.parametrize("action", ["list", "detail", "cancel", "legacy_cancel"])
def test_reservation_authorization_matrix(request, role, action, reservation_active):
    client = request.getfixturevalue("client" if role == "anonymous" else "client_" + role)
    path = f"/reservations/{reservation_active['id']}"
    if action == "list":
        response = client.get("/reservations")
    elif action == "detail":
        response = client.get(path)
    elif action == "cancel":
        response = client.patch(path, json={"statut": "annulee"})
    else:
        response = client.post(path + "/annuler")
    if role == "anonymous":
        assert_unauthorized(response)
    elif role == "charlie" and action != "list":
        assert response.status_code == 403
    else:
        assert response.status_code == 200
        if action == "list":
            assert response.json() == ([] if role == "charlie" else [{**reservation_active, "has_review": False}])


@pytest.mark.parametrize("role,status", [("anonymous", 401), ("alice", 403), ("bob", 201), ("charlie", 201)])
def test_booking_identity_and_own_item(request, role, status, item_velo):
    client = request.getfixturevalue("client" if role == "anonymous" else "client_" + role)
    response = client.post("/reservations", json={"item_id": item_velo["id"],
        "date_debut": "2026-12-01", "date_fin": "2026-12-05"})
    assert response.status_code == status
    if status == 401:
        assert_unauthorized(response)
    elif status == 201:
        assert response.json()["borrower_id"] == request.getfixturevalue(role).id


def test_identity_fields_cannot_be_spoofed(client_alice, client_bob, alice, bob, item_velo):
    # extra=forbid was already enabled in TP4: forged identity is explicitly rejected.
    for method in ("post", "put", "patch"):
        path = "/items" if method == "post" else f"/items/{item_velo['id']}"
        assert client_alice.request(method, path, json={"titre": "Autre objet", "tarif_jour": 5,
            "owner_id": bob.id}).status_code == 422
    response = client_alice.post("/items", json={"titre": "Mon objet", "tarif_jour": 5})
    assert response.status_code == 201 and response.json()["owner_id"] == alice.id
    assert client_bob.post("/reservations", json={"borrower_id": alice.id, "item_id": item_velo["id"],
        "date_debut": "2026-12-01", "date_fin": "2026-12-05"}).status_code == 422


def test_service_checks_ownership_without_http(db, item_velo, bob):
    with pytest.raises(Forbidden):
        ItemService(db).delete(item_velo["id"], current_user_id=bob.id)
    assert ItemService(db).get(item_velo["id"]).owner_id != bob.id


def test_clients_really_are_distinct(client, client_alice, client_bob, alice, bob):
    assert len({id(client), id(client_alice), id(client_bob)}) == 3
    assert_unauthorized(client.get("/auth/me"))
    assert client_alice.get("/auth/me").json()["id"] == alice.id
    assert client_bob.get("/auth/me").json()["id"] == bob.id


@pytest.mark.parametrize("kind", ["absent", "basic", "junk", "expired", "wrong-key", "none", "HS384",
    "no-exp", "no-iat", "no-sub", "bad-sub", "large-sub", "integer-sub", "future"])
def test_token_rejections_share_one_401(client, alice, kind):
    now = datetime.now(timezone.utc)
    payload = {"sub": str(alice.id), "iat": now, "exp": now + timedelta(minutes=1)}
    key = settings.jwt_secret.get_secret_value()
    algorithm = "HS256"
    if kind == "absent":
        headers = {}
    elif kind == "basic":
        headers = {"Authorization": "Basic YTpi"}
    elif kind == "junk":
        headers = {"Authorization": "Bearer invalid"}
    else:
        if kind == "expired": payload["exp"] = now - timedelta(seconds=1)
        if kind == "wrong-key": key = "wrong-key-for-test-" * 4
        if kind in ("none", "HS384"): algorithm = kind
        if kind == "none": key = None
        if kind.startswith("no-"): del payload[kind[3:]]
        if kind == "bad-sub": payload["sub"] = "not-a-number"
        if kind == "large-sub": payload["sub"] = "9" * 100
        if kind == "integer-sub": payload["sub"] = alice.id
        if kind == "future": payload["iat"] = now + timedelta(minutes=5)
        token = jwt.encode(payload, key, algorithm=algorithm)
        headers = {"Authorization": "Bearer " + token}
    assert_unauthorized(client.get("/auth/me", headers=headers))


def test_deleted_user_token_is_rejected(client, db):
    user = User(email="carol@esiee.fr", display_name="Carol", password_hash="x")
    db.add(user); db.flush()
    token = create_access_token(user.id)
    db.delete(user); db.flush()
    assert_unauthorized(client.get("/auth/me", headers={"Authorization": "Bearer " + token}))


def test_weak_secret_allows_forgery_and_real_key_rejects_it(client, bob, monkeypatch):
    from pydantic import SecretStr
    now = datetime.now(timezone.utc)
    with monkeypatch.context() as context:
        context.setattr(settings, "jwt_secret", SecretStr("secret"))
        forged = jwt.encode({"sub": str(bob.id), "iat": now, "exp": now + timedelta(minutes=1)},
                            "secret", algorithm="HS256")
        response = client.get("/auth/me", headers={"Authorization": "Bearer " + forged})
        assert response.status_code == 200 and response.json()["id"] == bob.id
    assert_unauthorized(client.get("/auth/me", headers={"Authorization": "Bearer " + forged}))


def test_openapi_marks_protected_routes_and_removes_identity_inputs(client):
    schema = client.get("/openapi.json").json()
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            protected = path.startswith("/reservations") or path == "/auth/me" or (
                path.startswith("/items") and method in ("post", "put", "patch", "delete"))
            assert bool(operation.get("security")) == protected, (method, path)
    models = schema["components"]["schemas"]
    for name in ("ItemCreate", "ItemUpdate"):
        assert "owner_id" not in models[name]["properties"]
    assert "borrower_id" not in models["ReservationCreate"]["properties"]
    assert not {"password", "password_hash"}.intersection(models["UserRead"]["properties"])

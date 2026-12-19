import pytest


PAYLOAD = {'item_id': 999, 'date_debut': '2026-09-01', 'date_fin': '2026-09-05'}


def test_reservation_exige_item_existant(client_bob):
    response = client_bob.post('/reservations', json=PAYLOAD)
    assert response.status_code == 404
    assert client_bob.get('/reservations').json() == []


def test_liste_reservations_initialement_vide(client_bob):
    response = client_bob.get('/reservations')
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize('changes', [
    {'date_fin': '2026-09-01'}, {'date_fin': '2026-08-31'},
    {'date_debut': 'invalide'}, {'date_fin': '2026-02-30'},
    {'item_id': 0}, {'item_id': -1},
])
def test_creation_reservation_invalide(client_bob, changes):
    response = client_bob.post('/reservations', json={**PAYLOAD, **changes})
    assert response.status_code == 422
    assert response.json()['detail']
    assert client_bob.get('/reservations').json() == []


@pytest.mark.parametrize('field', ['item_id', 'date_debut', 'date_fin'])
def test_champ_reservation_obligatoire(client_bob, field):
    payload = {key: value for key, value in PAYLOAD.items() if key != field}
    response = client_bob.post('/reservations', json=payload)
    assert response.status_code == 422
    assert field in [error['loc'][-1] for error in response.json()['detail']]


def test_annuler_reservation_persiste_statut(client_bob, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    response = client_bob.post(f'{path}/annuler')
    assert response.status_code == 200
    assert response.json() == {**reservation_active, 'statut': 'annulee'}
    assert client_bob.get(path).json() == response.json()
    assert client_bob.get('/reservations').json() == [{**response.json(), "has_review": False}]


def test_annuler_deux_fois_renvoie_409(client_bob, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    assert client_bob.post(f'{path}/annuler').status_code == 200
    assert client_bob.post(f'{path}/annuler').status_code == 409
    assert client_bob.get(path).json() == {**reservation_active, 'statut': 'annulee'}


@pytest.mark.parametrize(('method', 'suffix'), [('get', ''), ('post', '/annuler')])
def test_reservation_absente_renvoie_404(client_bob, method, suffix):
    assert client_bob.request(method, f'/reservations/999{suffix}').status_code == 404


@pytest.mark.parametrize(('method', 'suffix'), [('get', ''), ('post', '/annuler')])
@pytest.mark.parametrize('reservation_id', ['abc', '0', '-1'])
def test_identifiant_reservation_invalide(client_bob, method, suffix, reservation_id):
    assert client_bob.request(method, f'/reservations/{reservation_id}{suffix}').status_code == 422


@pytest.mark.parametrize('params', [{'limit': 0}, {'limit': 101}, {'item_id': 0}])
def test_parametres_liste_reservations_invalides(client_bob, params):
    assert client_bob.get('/reservations', params=params).status_code == 422


def test_filtrer_reservations_avant_limite(client_bob, db):
    from app.models import Item, Reservation
    for i in (1, 2):
        db.add(Item(id=i, owner_id=1, titre=f'Objet {i}', tarif_jour=5, disponible=True))
    db.flush()
    for i in range(1, 26):
        db.add(Reservation(**{
            'id': i, 'borrower_id': 2, **PAYLOAD, 'item_id': 1 if i % 2 else 2, 'statut': 'annulee',
        }))
    db.flush()
    for params, expected in [
        ({}, list(range(1, 21))),
        ({'limit': 100}, list(range(1, 26))),
        ({'item_id': 2, 'limit': 2}, [2, 4]),
        ({'item_id': 999}, []),
    ]:
        response = client_bob.get('/reservations', params=params)
        assert response.status_code == 200
        assert [r['id'] for r in response.json()] == expected


@pytest.mark.parametrize(('start', 'end', 'status'), [
    ('2026-08-01', '2026-08-10', 201),
    ('2026-09-06', '2026-09-10', 201),
    ('2026-08-30', '2026-09-02', 409),
    ('2026-09-04', '2026-09-07', 409),
    ('2026-08-30', '2026-09-07', 409),
    ('2026-09-05', '2026-09-07', 201),
    ('2026-08-30', '2026-09-01', 201),
    ('2026-09-02', '2026-09-04', 409),
    ('2026-09-01', '2026-09-05', 409),
])
def test_chevauchement(client_bob, reservation_active, start, end, status):
    response = client_bob.post('/reservations', json={
        **PAYLOAD, 'item_id': reservation_active['item_id'], 'date_debut': start, 'date_fin': end,
    })
    assert response.status_code == status, response.text


def test_item_indisponible(client_bob, client_alice, item_velo):
    client_alice.patch(f"/items/{item_velo['id']}", json={'disponible': False})
    assert client_bob.post('/reservations', json={**PAYLOAD, 'item_id': item_velo['id']}).status_code == 409


def test_patch_annulation_et_reutilisation_creneau(client_bob, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    assert client_bob.patch(path, json={'statut': 'terminee'}).status_code == 422
    assert client_bob.patch(path, json={'statut': 'annulee'}).status_code == 200
    assert client_bob.patch(path, json={'statut': 'annulee'}).status_code == 409
    assert client_bob.post('/reservations', json={**PAYLOAD, 'item_id': reservation_active['item_id']}).status_code == 201


def test_ac_01_1_owner_completes_active_loan(client_alice, client_bob, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    response = client_alice.post(f"{path}/complete")
    assert response.status_code == 200
    assert response.json() == {**reservation_active, "statut": "terminee"}
    assert client_bob.patch(path, json={"statut": "annulee"}).status_code == 409
    assert client_bob.get(path).json() == response.json()


def test_ac_01_2_anonymous_completion_401(client, client_alice, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    assert client.post(f"{path}/complete").status_code == 401
    assert client_alice.get(path).json() == reservation_active


def test_ac_01_3_non_owner_completion_403(client_bob, client_charlie, reservation_active):
    path = f"/reservations/{reservation_active['id']}"
    for actor in (client_bob, client_charlie):
        assert actor.post(f"{path}/complete", json={"owner_id": 1}).status_code == 403
        assert client_bob.get(path).json() == reservation_active


@pytest.mark.parametrize("action", ["annuler", "complete"])
def test_ac_01_4_inactive_completion_409(client_alice, reservation_active, action):
    path = f"/reservations/{reservation_active['id']}"
    first = client_alice.post(f"{path}/{action}")
    assert first.status_code == 200
    assert client_alice.post(f"{path}/complete").status_code == 409
    assert client_alice.get(path).json() == first.json()


def test_ac_01_5_missing_reservation_404(client_alice):
    assert client_alice.post("/reservations/999/complete").status_code == 404

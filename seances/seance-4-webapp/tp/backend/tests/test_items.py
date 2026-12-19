import pytest
from fastapi.testclient import TestClient


def test_creer_item_et_le_relire(client_alice: TestClient):
    payload = {'titre': 'Vélo de ville', 'tarif_jour': 8.5}
    response = client_alice.post('/items', json=payload)
    assert response.status_code == 201
    item = response.json()
    assert item == {'id': 1, 'owner_id': 1, **payload, 'description': None, 'disponible': True, 'owner': {'id': 1, 'display_name': 'Alice'}}
    lecture = client_alice.get(f"/items/{item['id']}")
    assert lecture.status_code == 200
    assert lecture.json() == {**item, "rating_average": None, "review_count": 0}
    second = client_alice.post('/items', json=payload)
    assert second.status_code == 201
    assert second.json()['id'] != item['id']


def test_liste_initialement_vide(client_alice):
    response = client_alice.get('/items')
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(('changement', 'champ'), [
    ({'titre': 'ab'}, 'titre'), ({'titre': 'x' * 121}, 'titre'),
    ({'description': 'x' * 1001}, 'description'),
    ({'tarif_jour': 0}, 'tarif_jour'), ({'tarif_jour': -3}, 'tarif_jour'),
    ({'couleur': 'rouge'}, 'couleur'),
])
def test_creation_invalide_renvoie_422(client_alice, changement, champ):
    payload = {'titre': 'Vélo de ville', 'tarif_jour': 8.5, **changement}
    response = client_alice.post('/items', json=payload)
    assert response.status_code == 422
    assert champ in [error['loc'][-1] for error in response.json()['detail']]
    assert client_alice.get('/items').json() == []


@pytest.mark.parametrize('payload', [{}, {'titre': 'Vélo'}, {'tarif_jour': 8.5}])
def test_creation_champ_obligatoire_manquant(client_alice, payload):
    assert client_alice.post('/items', json=payload).status_code == 422


@pytest.mark.parametrize('longueur', [3, 120])
def test_creation_bornes_valides(client_alice, longueur):
    response = client_alice.post('/items', json={
        'titre': 'x' * longueur, 'description': 'x' * 1000, 'tarif_jour': 0.01,
    })
    assert response.status_code == 201
    assert response.json()['titre'] == 'x' * longueur


def test_put_remplace_et_reinitialise_les_champs_optionnels(client_alice, item_velo):
    path = f"/items/{item_velo['id']}"
    assert client_alice.patch(path, json={'disponible': False}).status_code == 200
    response = client_alice.put(path, json={'titre': 'Tente', 'tarif_jour': 12})
    assert response.status_code == 200
    assert response.json() == {
        'id': item_velo['id'], 'owner_id': 1, 'owner': {'id': 1, 'display_name': 'Alice'}, 'titre': 'Tente', 'tarif_jour': 12,
        'description': None, 'disponible': True,
    }
    assert client_alice.get(path).json() == {**response.json(), "rating_average": None, "review_count": 0}


@pytest.mark.parametrize('changes', [
    {'titre': 'Vélo pliant'}, {'tarif_jour': 10}, {'disponible': False},
    {'description': None}, {},
])
def test_patch_preserve_les_champs_non_fournis(client_alice, item_velo, changes):
    path = f"/items/{item_velo['id']}"
    response = client_alice.patch(path, json=changes)
    assert response.status_code == 200
    assert response.json() == {**item_velo, **changes}
    assert client_alice.get(path).json() == {**response.json(), "rating_average": None, "review_count": 0}


@pytest.mark.parametrize(('method', 'payload'), [
    ('put', {'titre': 'Tente'}), ('put', {'titre': 'Tente', 'tarif_jour': 0}),
    ('patch', {'titre': 'ab'}), ('patch', {'tarif_jour': -1}),
    ('patch', {'couleur': 'rouge'}),
])
def test_modification_invalide_ne_change_pas_item(client_alice, item_velo, method, payload):
    path = f"/items/{item_velo['id']}"
    assert client_alice.request(method, path, json=payload).status_code == 422
    assert client_alice.get(path).json() == {**item_velo, "rating_average": None, "review_count": 0}


def test_supprimer_item_et_verifier_absence(client_alice, item_velo):
    path = f"/items/{item_velo['id']}"
    response = client_alice.delete(path)
    assert response.status_code == 204
    assert response.content == b''
    assert client_alice.get(path).status_code == 404
    assert client_alice.delete(path).status_code == 404
    assert client_alice.get('/items').json() == []


@pytest.mark.parametrize('method', ['get', 'put', 'patch', 'delete'])
def test_item_absent_renvoie_404(client_alice, method):
    kwargs = {'json': { 'titre': 'Tente', 'tarif_jour': 5}} if method in ('put', 'patch') else {}
    assert client_alice.request(method, '/items/999', **kwargs).status_code == 404


@pytest.mark.parametrize('method', ['get', 'put', 'patch', 'delete'])
@pytest.mark.parametrize('item_id', ['abc', '0', '-1'])
def test_identifiant_item_invalide(client_alice, method, item_id):
    kwargs = {'json': { 'titre': 'Tente', 'tarif_jour': 5}} if method in ('put', 'patch') else {}
    assert client_alice.request(method, f'/items/{item_id}', **kwargs).status_code == 422


@pytest.mark.parametrize('params', [
    {'skip': -1}, {'limit': 0}, {'limit': 101}, {'disponible': 'peut-etre'},
])
def test_parametres_liste_invalides(client_alice, params):
    assert client_alice.get('/items', params=params).status_code == 422


def test_filtres_et_pagination_appliques_dans_le_bon_ordre(client_alice, db):
    from app.models import Item
    for i in range(1, 51):
        db.add(Item(**{
            'id': i, 'owner_id': 1, 'titre': f'Vélo {i}' if i % 2 else f'Tente {i}',
            'description': None, 'tarif_jour': 5, 'disponible': i % 3 == 0,
        }))
    db.flush()
    cases = [
        ({}, list(range(1, 21))),
        ({'skip': 40, 'limit': 20}, list(range(41, 51))),
        ({'skip': 50}, []), ({'limit': 100}, list(range(1, 51))),
        ({'q': 'VÉLO', 'skip': 1, 'limit': 2}, [3, 5]),
        ({'disponible': 'true', 'limit': 2}, [3, 6]),
        ({'disponible': 'false', 'limit': 2}, [1, 2]),
        ({'q': 'vélo', 'disponible': 'true', 'skip': 1, 'limit': 2}, [9, 15]),
        ({'q': 'introuvable'}, []),
    ]
    for params, expected in cases:
        response = client_alice.get('/items', params=params)
        assert response.status_code == 200
        assert [item['id'] for item in response.json()] == expected


@pytest.mark.parametrize('price', [True, False, 0.001, 1000000, 'NaN', 'Infinity'])
def test_tarif_compatible_numeric_8_2(client_alice, price):
    response = client_alice.post('/items', json={'titre': 'Objet', 'tarif_jour': price})
    assert response.status_code == 422
    assert client_alice.get('/items').json() == []


def test_owner_vient_du_jeton_et_reste_prive(client_alice, bob):
    assert client_alice.post('/items', json={'owner_id': bob.id, 'titre': 'Objet', 'tarif_jour': 5}).status_code == 422
    item = client_alice.post('/items', json={'titre': 'Objet', 'tarif_jour': 5}).json()
    assert item['owner'] == {'id': 1, 'display_name': 'Alice'}
    assert item['owner_id'] != bob.id
    assert 'email' not in item['owner'] and 'password_hash' not in item['owner']


def publish_item(lender, title):
    response = lender.post("/items", json={"titre": title, "tarif_jour": 10})
    assert response.status_code == 201
    return response.json()["id"]


def review_item(lender, borrower, item_id, note):
    response = borrower.post("/reservations", json={
        "item_id": item_id, "date_debut": "2026-12-01", "date_fin": "2026-12-03",
    })
    assert response.status_code == 201
    path = f"/reservations/{response.json()['id']}"
    assert lender.post(f"{path}/complete").status_code == 200
    review = borrower.post(f"{path}/avis", json={"note": note, "commentaire": "Private text"})
    assert review.status_code == 201


def test_ac_03_1_public_lender_rating(client, client_alice, client_bob, client_charlie):
    camera = publish_item(client_alice, "Camera")
    tent = publish_item(client_alice, "Tent")
    other = publish_item(client_charlie, "Tripod")
    review_item(client_alice, client_bob, camera, 4)
    review_item(client_alice, client_charlie, camera, 5)
    review_item(client_charlie, client_bob, other, 1)
    response = client.get(f"/items/{tent}")
    assert response.status_code == 200
    assert response.json()["rating_average"] == 4.5
    assert response.json()["review_count"] == 2
    assert "Private text" not in response.text


def test_ac_03_2_lender_without_reviews(client, client_alice, client_bob):
    camera = publish_item(client_alice, "Camera")
    tent = publish_item(client_bob, "Tent")
    review_item(client_alice, client_bob, camera, 5)
    detail = client.get(f"/items/{tent}").json()
    assert detail["rating_average"] is None
    assert detail["review_count"] == 0


def test_ac_03_3_new_review_refreshes_rating(client, client_alice, client_bob):
    camera = publish_item(client_alice, "Camera")
    tent = publish_item(client_alice, "Tent")
    review_item(client_alice, client_bob, camera, 4)
    review_item(client_alice, client_bob, camera, 5)
    path = f"/items/{camera}"
    before = client.get(path).json()
    assert (before["rating_average"], before["review_count"]) == (4.5, 2)
    review_item(client_alice, client_bob, tent, 3)
    after = client.get(path).json()
    assert (after["rating_average"], after["review_count"]) == (4.0, 3)

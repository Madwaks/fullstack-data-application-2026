# Plan d'implementation — code PIN de passation

> Ce plan decrit uniquement le MVP valide. Chaque etape laisse l'application exploitable.

**Fiche** : [fiche.md](fiche.md)
**Statut** : validé

## 1. Rappel du perimetre

- User stories couvertes : US-01, US-02 et US-03.
- Fonctionnalites livrees : nouvelle table 1-1 `passations_pin`, consultation masquee du code selon le role, validation du retrait par le proprietaire, validation de la restitution par l'emprunteur, verrouillage apres 3 echecs et integration Jinja2 dans la fiche objet.
- Hors plan : envoi SMS/e-mail, regeneration administrateur, historique IP, expiration automatique des codes et deblocage/regeneration des codes (V2).

## 2. Decisions retenues

- **Alembic** : la revision courante est `b54fd39e12ab` (`Revises: a7ac1defe9b2`). La nouvelle migration aura donc `down_revision = "b54fd39e12ab"`. Les migrations appliquees ne seront pas modifiees.
- **Statut `confirmee` vs `active`** : aucun statut `confirmee` n'existe dans les migrations, les modeles ou les schemas actuels. Le MVP ne l'ajoute pas. Les nouvelles reservations restent creees avec `statut = "active"` ; le retrait est represente par `retrait_valide_at`, sans changer le statut. Une restitution validee change le statut en `"terminee"`.
- **Generation des codes** : deux entiers de 6 chiffres sont generes avec `secrets.randbelow(1_000_000)` et formatés sur exactement 6 caracteres avec `f"{code:06d}"`. La generation est repetee jusqu'a obtenir deux valeurs distinctes. Un seul code est cree a la creation d'une reservation ; les reservations existantes sans ligne `passations_pin` reçoivent leur ligne de facon paresseuse lors du premier acces ou de la premiere validation.
- **Comparaison des codes** : les tentatives utilisees pour la validation sont comparees avec `secrets.compare_digest(code_saisi, code_attendu)`. Les deux textes sont normalises en chaines de 6 caracteres avant comparaison.
- **Verrouillage transactionnel** : chaque validation ou incrémentation execute une lecture SQLAlchemy avec verrouillage `FOR UPDATE` sur la ligne `passations_pin`, dans la transaction DB ouverte par `DbSession`.
- **Bornes des tentatives** : les compteurs sont bornes SQL a `0..3`. Au 3e echec, le compteur vaut 3 et la passation est verrouillee meme si le bon code est ensuite soumis.
- **Codes HTTP** : code incorrect -> `400 Bad Request` ou `422 Unprocessable Entity` ; verrouille -> `423 Locked` ; conflit d'etat/role -> `409 Conflict` ; tiers/reservation absente -> `403`/`404`.
- **Masquage strict** : `PassationRead` est construit selon le role. La reponse emprunteur ne contient que `code_retrait` et la reponse proprietaire ne contient que `code_restitution`. Les champs adverses sont absents grâce à `response_model_exclude_none=True`, jamais valant ni renvoyes comme code.
- **Stockage** : les codes restent en clair dans `passations_pin`, afin d'etre retrouvables jusqu'au rendez-vous ; aucun `password_hash` ni autre secret utilisateur n'est expose.
- **Legacite `/terminer`** : pour empecher une clôture unilatérale, la route actuelle `POST /reservations/{id}/terminer` ne reste pas une voie de cloture PIN. Elle est remplacee par le flux restitution et peut etre conservee temporairement comme alias rejetant l'action avec `409` tant que la migration est en cours.

## 3. Etapes

### Etape 1 — DB/migration

- **Objectif** : creer la structure persistante reversible de PIN et conserver explicitement toutes les reservations existantes.
- **Fichiers touches** :
  - `backend/alembic/versions/<nouvelle_revision>_create_passations_pin.py`
- **Changements** :
  - Ajouter la table `passations_pin` avec `id`, `reservation_id` unique, `code_retrait` 6 caracteres, `code_restitution` 6 caracteres, `tentatives_retrait` entier, `tentatives_restitution` entier, `retrait_valide_at`, `restitution_valide_at`.
  - Ajouter la FK `reservation_id -> reservations.id ON DELETE CASCADE`, les PK/unique/checks attendus et les noms de contraintes explicites.
  - Ajouter les checks `code_retrait <> code_restitution`, format 6 chiffres, tentatives `0..3`.
  - Ne pas modifier la table `reservations` ni ajouter le statut `confirmee`, afin de respecter le schema actuel.
  - Ne pas backfiller aleatoirement les lignes existantes : laisser la couche service les creer a la demande avec les memes regles cryptographiques.
- **Tests a ecrire** :
  - `test_migration_passations_pin_upgrade_downgrade`: verifie les colonnes, la contrainte de distinction, les bornes et le downgrade sans casser les tables existantes.
- **Criteres d'acceptation couverts** : AC-01.1, AC-02.1, AC-03.1 (prerequis DB).
- **Verification** :

  ```bash
  docker compose run --rm backend alembic upgrade head
  docker compose run --rm backend alembic downgrade b54fd39e12ab
  docker compose run --rm backend alembic upgrade head
  docker compose run --rm backend pytest -k "migration_passations_pin"
  ```

### Etape 2 — modele et depot

- **Objectif** : representer les passations et encapsuler l'accès transactionnel avec verrouillage.
- **Fichiers touches** :
  - `backend/app/models/passation.py` (nouveau)
  - `backend/app/models/reservation.py`
  - `backend/app/models/__init__.py`
  - `backend/app/repositories/passation.py` (nouveau)
  - `backend/app/repositories/reservation.py`
- **Changements** :
  - Ajouter le modele SQLAlchemy `PassationPin` et la relation 1-1 optionnelle sur `Reservation`.
  - Exporter `PassationPin` dans `app.models` afin que `Base.metadata.create_all` le charge pour les tests.
  - Ajouter les getters avec `reservation_id`, une creation atomique et une methode retournant la ligne avec `with_for_update()`.
  - Incrementer chaque compteur, poser les timestamps uniquement apres comparaison reussie et changer le statut dans le service/repository transactionnel.
  - Ajouter une generation centralisee sans stocker de jeton en attribut d'instance.
- **Tests a ecrire** :
  - `test_ac_mvp_passations_generation_codes_distincts`: patcher `secrets.randbelow` si necessaire et verifier deux codes 6 chiffres distincts.
  - `test_ac_mvp_passations_transaction_for_update`: verifier que les deux validations utilisent bien le verrouillage sur la ligne.
  - `test_ac_mvp_reservation_existante_creation_paresseuse_passation`: verifier qu'une reservation active legacy obtient une ligne sans erreur.
- **Criteres d'acceptation couverts** : AC-01.1, AC-01.2, AC-02.1, AC-03.1.
- **Verification** :

  ```bash
  docker compose run --rm backend pytest -k "passations or migration_passations_pin"
  ```

### Etape 3 — schemas et service

- **Objectif** : centraliser l'autorisation, le masquage, la comparaison constante et les transitions d'etat.
- **Fichiers touches** :
  - `backend/app/schemas/passation.py` (nouveau)
  - `backend/app/schemas/reservation.py`
  - `backend/app/services/passation.py` (nouveau)
  - `backend/app/services/reservation.py`
  - `backend/app/core/exceptions.py`
  - `backend/app/main.py`
- **Changements** :
  - Ajouter `PassationCodePayload` avec `code` Pydantic limite à exactement 6 chiffres.
  - Ajouter `PassationRead` avec `code_retrait: str | None = None` et `code_restitution: str | None = None`; exposer le champ autorise seulement et mettre l'autre champ à `None`.
  - Construire une reponse emprunteur contenant uniquement le retrait, une reponse proprietaire contenant uniquement la restitution; aucune lecture d'identite adverse dans le JSON de requete.
  - Implémenter `get_passation(reservation_id, current_user)` avec 404 reservation, 403 tiers, puis role emprunteur/proprietaire.
  - Implementer validation retrait proprietaire seule, `retrait_valide_at`, passage/conservation `active`.
  - Implementer validation restitution emprunteur seul, reservation active obligatoire, `restitution_valide_at`, statut `terminee`.
  - Sur code incorrect, incrementer le compteur concerne puis retourner 400/422; sur compteur 3 ou ligne deja verrouillée, retourner 423.
  - Ajouter une exception domaine `LockedError` pour 423 et une exception domaine pour code invalide mappee en 400.
  - Mettre l'ancienne route `/terminer` dans le conflit 409 si elle reste présente afin d'interdire la clôture unilatérale hors PIN.
- **Tests à écrire** :
  - `test_ac_01_1_consulter_passation_emprunteur_sans_restitution`
  - `test_ac_01_2_consulter_passation_proprietaire_sans_retrait`
  - `test_ac_01_3_consulter_passation_anonyme_tiers_inexistante`
  - `test_ac_02_1_valider_retrait_exact_passe_active`
  - `test_ac_02_2_valider_retrait_interdit_non_proprietaire`
  - `test_ac_02_3_valider_retrait_code_errone_incremente_1_ou_2`
  - `test_ac_02_4_verrouiller_retrait_apres_troisieme_echec`
  - `test_ac_03_1_valider_restitution_exacte_terminee`
  - `test_ac_03_2_valider_restitution_interdit_non_emprunteur`
  - `test_ac_03_3_refuser_restitution_hors_statut_active`
  - `test_ac_03_4_verrouiller_restitution_apres_troisieme_echec`
- **Criteres d'acceptation couverts** : AC-01.1 à AC-03.4.
- **Verification** :

  ```bash
  docker compose run --rm backend pytest -k "ac_01_1 or ac_01_2 or ac_01_3 or ac_02 or ac_03"
  docker compose run --rm backend pytest -v
  ```

### Etape 4 — API REST

- **Objectif** : exposer les trois contrats REST avec authentification obligatoire et masquage HTTP.
- **Fichiers touches** :
  - `backend/app/routers/reservations.py`
  - eventuellement `backend/app/main.py`
- **Changements** :
  - Ajouter `GET /reservations/{reservation_id}/passation`, response `PassationRead`, `response_model_exclude_none=True`.
  - Ajouter `POST /reservations/{reservation_id}/passation/retrait` avec payload `PassationCodePayload`.
  - Ajouter `POST /reservations/{reservation_id}/passation/restitution` avec payload `PassationCodePayload`.
  - Utiliser `CurrentUser` sur les trois routes; ne jamais lire `owner_id` ou `borrower_id` dans le JSON.
  - Conserver les erreurs HTTP 401, 403, 404, 400/422, 409 et 423 exactes; verifier que `LockedError` est mappee dans `app.main`.
  - Retirer ou neutraliser `POST /reservations/{id}/terminer` afin qu'il ne contourne pas la restitution PIN.
- **Tests à écrire** :
  - Les tests AC nommés dans l'etape 3 seront principalement des tests HTTP via `TestClient`; ajouter un test que les champs adverses sont absents des JSON emprunteur/proprietaire.
  - Ajouter les cas 401 sur chaque endpoint.
- **Criteres d'acceptation couverts** : AC-01.1 à AC-03.4.
- **Verification** :

  ```bash
  docker compose run --rm backend pytest -v backend/tests/test_reservations.py
  curl -i http://localhost:8000/reservations/999999/passation
  ```

### Etape 5 — frontend Jinja2 et tests UI

- **Objectif** : integrer le flux de passation dans la page objet sans divulguer le code adverse.
- **Fichiers touches** :
  - `frontend/app/api_client.py`
  - `frontend/app/routers/items.py`
  - `frontend/app/routers/reservations.py`
  - `frontend/app/templates/items/detail.html`
  - `frontend/requirements.txt`
  - `frontend/tests/test_passation_ui.py` (nouveau)
- **Changements** :
  - Ajouter dans `ApiClient` les appels GET passation, POST retrait et POST restitution avec le token Bearer passe en paramètre.
  - Charger la passation sur la page detail uniquement pour une reservation impliquee et joindre ses champs masques au contexte Jinja2.
  - Afficher le code_retrait uniquement à l'emprunteur et le code_restitution uniquement au proprietaire.
  - Afficher au proprietaire un formulaire de saisie du code_retrait tant que le retrait n'est pas valide et non verrouille.
  - Afficher a l'emprunteur un formulaire de saisie du code_restitution uniquement lorsque le statut est `active` apres retrait.
  - Masquer les boutons de clôture unilaterale `/terminer`, afficher les compteurs restants ou le verrouillage et gerer les reponses 400/422/423/409.
  - Ajouter des tests UI avec `TestClient` frontend et un `ApiClient` mocke; ajouter pytest a `frontend/requirements.txt` pour rendre ce test executable dans le service.
- **Tests à écrire** :
  - `test_ac_ui_emprunteur_ne_voit_que_code_retrait`
  - `test_ac_ui_proprietaire_ne_voit_que_code_restitution`
  - `test_ac_ui_tiers_ne_voit_aucun_code`
  - `test_ac_ui_proprietaire_soumet_retrait_et_affiche_erreur_verrouille`
  - `test_ac_ui_emprunteur_soumet_restitution_hors_active_affiche_conflit`
- **Criteres d'acceptation couverts** : US-01 à US-03 dans les parcours UI; test direct sur AC-01.1, AC-01.2, AC-02.1, AC-02.4, AC-03.1, AC-03.3, AC-03.4.
- **Verification** :

  ```bash
  docker compose run --rm frontend pytest -q
  docker compose up -d
  ```

## 4. Tracabilite criteres -> tests

| Critère | Test | Etape |
|---|---|---|
| AC-01.1 | `test_ac_01_1_consulter_passation_emprunteur_sans_restitution` | 3 |
| AC-01.2 | `test_ac_01_2_consulter_passation_proprietaire_sans_retrait` | 3 |
| AC-01.3 | `test_ac_01_3_consulter_passation_anonyme_tiers_inexistante` | 3 |
| AC-02.1 | `test_ac_02_1_valider_retrait_exact_passe_active` | 3 |
| AC-02.2 | `test_ac_02_2_valider_retrait_interdit_non_proprietaire` | 3 |
| AC-02.3 | `test_ac_02_3_valider_retrait_code_errone_incremente_1_ou_2` | 3 |
| AC-02.4 | `test_ac_02_4_verrouiller_retrait_apres_troisieme_echec` | 3 |
| AC-03.1 | `test_ac_03_1_valider_restitution_exacte_terminee` | 3 |
| AC-03.2 | `test_ac_03_2_valider_restitution_interdit_non_emprunteur` | 3 |
| AC-03.3 | `test_ac_03_3_refuser_restitution_hors_statut_active` | 3 |
| AC-03.4 | `test_ac_03_4_verrouiller_restitution_apres_troisieme_echec` | 3 |

## 5. Migration et retour arriere

- **Upgrade** : appliquer `docker compose run --rm backend alembic upgrade head`. Aucune donnée reservation existante n'est modifiée.
- **Donnees existantes** : les reservations deja presentes n'ont pas de ligne au moment de l'upgrade. Le service cree la ligne au premier GET passation ou lors de la premiere validation. Cette creation paresseuse évite un backfill de secrets sans contexte cryptographique.
- **Downgrade** : `docker compose run --rm backend alembic downgrade b54fd39e12ab` supprime uniquement `passations_pin` avec ses contraintes et timestamps. Le downgrade ne restaure aucune clôture ou statut modifie par le MVP.
- **Retour arrière apres livraison** : d'abord appliquer le downgrade pour retirer la table, puis retirer les routes/schemas/services/frontend PIN. Les reservations restant `terminee` ne sont pas rétablies a `active`; toute annulation de feature exige donc une décision métier manuelle pour ces données.
- **Compatibilité** : tant que la migration n'est pas appliquée, aucun modèle ou repository `PassationPin` ne doit être importe pour eviter une requête vers une table inexistante.

## 6. Recette manuelle

1. Demarrer la stack avec `docker compose up -d` et appliquer `alembic upgrade head`.
2. Se connecter comme emprunteur Bob, creer une reservation sur un objet appartenant a Alice et ouvrir sa fiche.
3. Verifier que Bob voit son code_retrait à 6 chiffres mais aucun code_restitution.
4. Se connecter comme Alice, ouvrir la meme fiche et verifier qu'elle voit le code_restitution uniquement.
5. Faire trois saisies erronées du code_retrait en tant qu'Alice : verifier les echecs, le compteur restant puis le `423` et le verrouillage final.
6. Avec Alice sur une passation non verrouillée, saisir le bon code_retrait donne par Bob : verifier `200`, `retrait_valide_at` renseigne et reservation toujours active.
7. Se connecter comme Bob et saisir une restitution active avec un code erroné : verifier le compteur d'echecs.
8. Faire trois echecs sur le code_restitution et verifier que tout essai ultérieur reste verrouillé.
9. Avec Bob, saisir le bon code_restitution donne par Alice : verifier `200`, `restitution_valide_at` renseigne et statut `terminee`.
10. Tenter les endpoints avec Alice comme emprunteur, Bob comme proprietaire en inversant les roles, puis avec un tiers et sans jeton : verifier respectivement 403/401.
11. Verifier qu'aucun code adverse n'apparait dans la page HTML, dans le JSON ou dans les captures réseau.

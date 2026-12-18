# Plan d’implémentation — État des lieux contradictoire

**Fiche** : [fiche.md](fiche.md)  
**Statut** : validé

## 1. Rappel du périmètre

- **User stories couvertes** : US-01, US-02, US-03 et US-04.
- **Hors plan** : photos ou pièces jointes, arbitrage administratif, résolution financière, messagerie multi-tours, signature électronique et résolution amiable des litiges.

## 2. Décisions retenues

- Créer une table `etats_des_lieux` avec `depart` et `retour` comme valeurs de `type_etape`.
- Utiliser une colonne `accessoires` de type JSON pour représenter la liste d'accessoires sans imposer de formulaire fixe.
- Utiliser `conforme = true` pour le retour conforme et `conforme = false` accompagné d'un motif pour ouvrir un litige.
- Conserver `POST /reservations/{reservation_id}/terminer` pour la rétrocompatibilité.
- Étendre `ReservationRead` avec le statut `litige`.
- Ajouter les routes :
  - `GET /reservations/{reservation_id}/etats-des-lieux`
  - `POST /reservations/{reservation_id}/etats-des-lieux/depart`
  - `POST /reservations/{reservation_id}/etats-des-lieux/retour`
  - `POST /reservations/{reservation_id}/litige/reponse`
- Centraliser les vérifications d'autorisation et de machine à états dans `EtatDesLieuxService`.
- Aucun avis ne peut être créé lorsqu'une réservation est au statut `litige`.

## 3. Étapes

### Étape 1 — Migration de persistance et contrainte de statut

- **Objectif** : ajouter la persistance des états des lieux et autoriser le statut `litige`.
- **Fichiers touchés** :
  - `backend/alembic/versions/<revision>_create_etats_des_lieux.py`
- **Changements** :
  - Ajouter une nouvelle révision Alembic sans modifier une migration appliquée.
  - Créer `etats_des_lieux` avec les colonnes `id`, `reservation_id`, `type_etape`, `etat_general`, `accessoires`, `observations`, `conforme`, `motif_litige`, `reponse_emprunteur` et date de création.
  - Ajouter une clé étrangère vers `reservations.id` avec suppression en cascade.
  - Ajouter `UNIQUE (reservation_id, type_etape)`.
  - Ajouter les contraintes `CHECK` sur `type_etape`, `etat_general` et les longueurs ou valeurs autorisées.
  - Remplacer la contrainte `statut_valide` existante afin d'ajouter `litige`.
  - Garantir que les réservations existantes ne sont pas modifiées.
- **Tests à écrire** :
  - `test_etats_des_lieux_migration_cree_table_et_contraintes`
- **Critères d'acceptation couverts** : fondations des AC-01.1, AC-01.5, AC-02.1, AC-03.1 et AC-04.4.
- **Vérification** :
  ```bash
  docker compose run --rm backend alembic upgrade head
  docker compose run --rm backend pytest tests/test_etats_des_lieux.py -k migration
  ```

### Étape 2 — Modèle ORM et relation avec les réservations

- **Objectif** : représenter les constats et les rendre accessibles depuis le modèle métier.
- **Fichiers touchés** :
  - `backend/app/models/etat_des_lieux.py`
  - `backend/app/models/reservation.py`
  - `backend/app/models/__init__.py`
  - `backend/tests/test_etats_des_lieux.py`
- **Changements** :
  - Ajouter le modèle ORM `EtatDesLieux`.
  - Ajouter les contraintes SQLAlchemy correspondant à la migration.
  - Ajouter la relation entre `Reservation` et `EtatDesLieux`.
  - Configurer la suppression en cascade.
  - Étendre le type SQLAlchemy ou Pydantic de `statut` avec `litige`.
- **Tests à écrire** :
  - `test_etat_des_lieux_model_relie_reservation_en_cascade`
  - `test_reservation_model_accepte_statut_litige`
- **Critères d'acceptation couverts** : AC-01.1, AC-02.1, AC-03.1 et AC-04.1.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_etats_des_lieux.py -k 'model or cascade'
  ```

### Étape 3 — Repository dédié

- **Objectif** : isoler les opérations SQL liées aux états des lieux.
- **Fichiers touchés** :
  - `backend/app/repositories/etat_des_lieux.py`
  - `backend/tests/test_etats_des_lieux.py`
- **Changements** :
  - Ajouter `get_by_reservation_and_type`.
  - Ajouter `get_by_reservation` pour charger les deux constats.
  - Ajouter les opérations de création du départ, du retour et de la réponse au litige.
  - Charger les données nécessaires en une requête ou avec des relations préchargées afin d'éviter les requêtes N+1.
  - Ajouter une création atomique du retour et une mise à jour atomique du statut de réservation.
- **Tests à écrire** :
  - `test_etat_des_lieux_repository_get_depart_retour_et_reponse`
  - `test_etat_des_lieux_repository_refuse_second_depart`
  - `test_etat_des_lieux_repository_refuse_second_retour`
  - `test_etat_des_lieux_repository_refuse_second_reponse`
  - `test_etat_des_lieux_repository_suppression_cascade_avec_reservation`
- **Critères d'acceptation couverts** : AC-01.5, AC-02.3, AC-04.2 et AC-04.4.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_etats_des_lieux.py -k repository
  ```

### Étape 4 — Schémas Pydantic

- **Objectif** : définir les contrats de saisie et de sortie avec une validation stricte.
- **Fichiers touchés** :
  - `backend/app/schemas/etat_des_lieux.py`
  - `backend/app/schemas/reservation.py`
- **Changements** :
  - Ajouter `EtatDesLieuxDepartCreate` avec `etat_general`, `accessoires` et `observations` optionnelles.
  - Restriction de `etat_general` aux valeurs `neuf`, `bon`, `usure_normale` et `endommage`.
  - Limiter `observations`, `motif_litige` et `reponse_emprunteur` à 500 caractères.
  - Ajouter `EtatDesLieuxRetourCreate` avec `conforme` et `motif_litige` optionnel.
  - Ajouter `LitigeReponseCreate` avec une réponse textuelle non vide.
  - Ajouter les schémas de lecture sans exposer d'identité interne inutile.
  - Étendre `ReservationRead.statut` avec `litige`.
- **Tests à écrire** :
  - `test_schema_depart_accepte_etat_general_valide`
  - `test_schema_depart_rejette_etat_general_invalide`
  - `test_schema_depart_rejette_observation_trop_longue`
  - `test_schema_retour_non_conforme_rejette_motif_vide`
  - `test_schema_reponse_litige_rejette_reponse_vide`
  - `test_schema_reponse_litige_rejette_reponse_trop_longue`
- **Critères d'acceptation couverts** : AC-01.1, AC-01.6, AC-02.1, AC-03.2 et AC-04.2.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_etats_des_lieux.py -k schema
  ```

### Étape 5 — Services métier de la machine à états

- **Objectif** : appliquer les autorisations, transitions et règles d'unicité.
- **Fichiers touchés** :
  - `backend/app/services/etat_des_lieux.py`
  - `backend/app/services/reservation.py`
  - `backend/app/services/avis.py`
  - `backend/tests/test_etats_des_lieux.py`
  - `backend/tests/test_avis.py`
- **Changements** :
  - Vérifier que la réservation existe avant toute opération.
  - Vérifier que le propriétaire de l'annonce effectue les constats de départ et de retour.
  - Refuser le départ hors statut `active`.
  - Refuser un second départ.
  - Exiger un départ existant avant un retour.
  - Refuser un second retour.
  - Faire passer une réservation de `active` à `terminee` pour un retour conforme.
  - Faire passer une réservation de `active` à `litige` pour un retour non conforme.
  - Autoriser uniquement l'emprunteur à déposer la réponse au litige.
  - Refuser toute réponse hors statut `litige`.
  - Refuser une seconde réponse contradictoire.
  - Permettre au prêteur ou à l'emprunteur de consulter le détail, mais jamais à un tiers.
  - Empêcher tout dépôt d'avis si la réservation est au statut `litige`.
- **Tests à écrire** :
  - `test_ac_01_1_depart_valide_reservation_active`
  - `test_ac_01_2_depart_reservation_inexistante`
  - `test_ac_01_3_depart_refuse_autre_utilisateur`
  - `test_ac_01_4_depart_refuse_reservation_inactive`
  - `test_ac_01_5_depart_refuse_en_double`
  - `test_ac_01_6_depart_refuse_sans_authentification_ou_donnees_invalides`
  - `test_ac_02_1_retour_conforme_termine_reservation`
  - `test_ac_02_2_retour_refuse_sans_depart`
  - `test_ac_02_3_retour_refuse_en_double_ou_non_proprietaire`
  - `test_ac_03_1_retour_non_conforme_ouvre_litige`
  - `test_ac_03_2_retour_non_conforme_refuse_sans_motif`
  - `test_ac_04_1_consulter_constats_utilisateur_implique`
  - `test_ac_04_2_reponse_litige_valide_emprunteur`
  - `test_ac_04_3_reponse_refusee_mauvais_statut_ou_utilisateur`
  - `test_ac_04_4_reponse_litige_refusee_en_double`
  - `test_ac_03_1_aucun_avis_tant_que_litige_ouvert`
- **Critères d'acceptation couverts** : AC-01.1 à AC-04.4.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_etats_des_lieux.py -k 'ac_' tests/test_avis.py -k litige
  ```

### Étape 6 — Routes API

- **Objectif** : exposer les opérations avec les statuts HTTP et l'authentification attendus.
- **Fichiers touchés** :
  - `backend/app/routers/etats_des_lieux.py`
  - `backend/app/routers/reservations.py`
  - `backend/app/main.py`
  - `backend/tests/test_etats_des_lieux.py`
- **Changements** :
  - Ajouter `POST /reservations/{reservation_id}/etats-des-lieux/depart` avec réponse `201`.
  - Ajouter `POST /reservations/{reservation_id}/etats-des-lieux/retour` avec réponse `201`.
  - Ajouter `POST /reservations/{reservation_id}/litige/reponse` avec réponse `201`.
  - Ajouter `GET /reservations/{reservation_id}/etats-des-lieux` avec réponse `200`.
  - Protéger toutes les routes par `CurrentUser`.
  - Vérifier les statuts 404, 403, 409, 401 et 422.
  - Enregistrer le routeur dans `app.main`.
  - Convertir les exceptions métier existantes dans les handlers globaux.
- **Tests à écrire** :
  - Tests d'intégration reprenant les noms AC-01.1 à AC-04.4.
  - `test_ac_04_1_consulter_constats_tiers_refuse`
  - `test_ac_04_1_consulter_constats_anonyme_refuse`
- **Critères d'acceptation couverts** : AC-01.1 à AC-04.4.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_etats_des_lieux.py -k ac_
  ```

### Étape 7 — Parcours frontend

- **Objectif** : permettre la saisie et la consultation des états des lieux depuis la fiche annonce.
- **Fichiers touchés** :
  - `frontend/app/api_client.py`
  - `frontend/app/routers/items.py`
  - `frontend/app/routers/reservations.py`
  - `frontend/app/templates/items/detail.html`
- **Changements** :
  - Ajouter les appels API pour les quatre nouvelles opérations.
  - Ajouter un bloc « État des lieux & suivi du prêt » à la fiche annonce.
  - Afficher le formulaire de départ uniquement au propriétaire lorsque la réservation est active et sans départ existant.
  - Afficher le formulaire de retour uniquement au propriétaire lorsque la réservation est active et possède un départ.
  - Afficher une case « Conforme » et rendre le motif obligatoire uniquement lorsque la case est décochée.
  - Afficher le détail privé uniquement au propriétaire ou à l'emprunteur.
  - Afficher une réponse unique au litige à l'emprunteur lorsque le statut est `litige`.
  - Conserver les redirections `303` après chaque POST.
  - Afficher les erreurs API sans présenter un succès en cas de refus.
  - Ne jamais transmettre ni lire un identifiant de propriétaire ou d'emprunteur depuis le formulaire.
- **Tests à écrire** :
  - Recette Playwright ou HTTP du formulaire de départ.
  - Recette du retour conforme et du passage à `terminee`.
  - Recette du retour non conforme et du passage à `litige`.
  - Recette de la réponse contradictoire unique.
  - Recette des accès visiteurs et tiers.
- **Critères d'acceptation couverts** : AC-01.1 à AC-04.4 côté interface.
- **Vérification** :
  ```bash
  docker compose run --rm frontend python -m compileall -q app
  docker compose run --rm backend pytest
  ```

### Étape 8 — Vérification de non-régression

- **Objectif** : garantir la compatibilité avec les réservations, avis et anciennes clôtures.
- **Fichiers touchés** :
  - `backend/tests/test_reservations.py`
  - `backend/tests/test_avis.py`
  - `backend/tests/test_etats_des_lieux.py`
- **Changements** :
  - Vérifier que la clôture simple existante reste disponible.
  - Vérifier que les réservations actives sans départ restent compatibles.
  - Vérifier qu'une réservation litige ne peut pas recevoir d'avis.
  - Vérifier qu'une réservation terminée via le parcours historique reste éligible aux avis.
  - Vérifier l'absence de régression sur les 66 tests existants de la feature avis.
- **Critères d'acceptation couverts** : toutes les AC, avec priorité sur AC-02.3, AC-03.1 et la rétrocompatibilité.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest -v
  docker compose run --rm backend alembic upgrade head
  ```

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_depart_valide_reservation_active`; `test_schema_depart_accepte_etat_general_valide` | 4, 5, 6 |
| AC-01.2 | `test_ac_01_2_depart_reservation_inexistante` | 5, 6 |
| AC-01.3 | `test_ac_01_3_depart_refuse_autre_utilisateur` | 5, 6 |
| AC-01.4 | `test_ac_01_4_depart_refuse_reservation_inactive` | 5, 6 |
| AC-01.5 | `test_ac_01_5_depart_refuse_en_double`; `test_etat_des_lieux_repository_refuse_second_depart` | 3, 5, 6 |
| AC-01.6 | `test_ac_01_6_depart_refuse_sans_authentification_ou_donnees_invalides`; `test_schema_depart_rejette_etat_general_invalide`; `test_schema_depart_rejette_observation_trop_longue` | 4, 5, 6 |
| AC-02.1 | `test_ac_02_1_retour_conforme_termine_reservation` | 1, 5, 6 |
| AC-02.2 | `test_ac_02_2_retour_refuse_sans_depart` | 5, 6 |
| AC-02.3 | `test_ac_02_3_retour_refuse_en_double_ou_non_proprietaire`; `test_etat_des_lieux_repository_refuse_second_retour` | 3, 5, 6 |
| AC-03.1 | `test_ac_03_1_retour_non_conforme_ouvre_litige`; `test_ac_03_1_aucun_avis_tant_que_litige_ouvert` | 5, 6, 8 |
| AC-03.2 | `test_ac_03_2_retour_non_conforme_refuse_sans_motif`; `test_schema_retour_non_conforme_rejette_motif_vide` | 4, 5, 6 |
| AC-04.1 | `test_ac_04_1_consulter_constats_utilisateur_implique`; `test_ac_04_1_consulter_constats_tiers_refuse`; `test_ac_04_1_consulter_constats_anonyme_refuse` | 5, 6 |
| AC-04.2 | `test_ac_04_2_reponse_litige_valide_emprunteur`; `test_schema_reponse_litige_rejette_reponse_vide` | 4, 5, 6 |
| AC-04.3 | `test_ac_04_3_reponse_refusee_mauvais_statut_ou_utilisateur` | 5, 6 |
| AC-04.4 | `test_ac_04_4_reponse_litige_refusee_en_double`; `test_etat_des_lieux_repository_refuse_second_reponse` | 3, 5, 6 |

## 5. Migration et retour arrière

- La nouvelle migration est réversible dans un environnement de test : le `downgrade` supprime `etats_des_lieux` et rétablit la contrainte `statut_valide` limitée aux statuts historiques.
- Avant un `downgrade` contenant des réservations en litige, archiver ou supprimer explicitement leurs données ; la contrainte historique doit sinon être incompatible avec le statut `litige`.
- Ne jamais modifier une migration déjà appliquée.
- En cas de retour arrière applicatif sans suppression de données, désactiver les nouvelles routes et écrans tout en conservant la table et les données.
- Un nouveau `upgrade` doit rester capable de retrouver les données existantes sans les modifier.

## 6. Recette manuelle

1. Connecter un compte propriétaire à une réservation active et enregistrer un départ valide avec état général, accessoires et observations.
2. Vérifier qu'un second départ est refusé et que le premier constat reste inchangé.
3. Vérifier qu'un emprunteur ou un tiers ne peut pas enregistrer le départ.
4. En tant que propriétaire, enregistrer un retour conforme et vérifier le passage au statut `terminee`.
5. Avec une seconde réservation active possédant un départ, enregistrer un retour non conforme avec motif et vérifier le passage au statut `litige`.
6. Vérifier qu'un motif vide ou absent est refusé.
7. Vérifier qu'un avis ne peut pas être créé pendant le litige.
8. Connecter l'emprunteur concerné, consulter les départ et retour, puis déposer une réponse contradictoire unique.
9. Vérifier qu'une seconde réponse est refusée et que la première reste affichée.
10. Vérifier qu'un prêteur, son emprunteur et aucun autre utilisateur ne peuvent accéder aux détails privés.
11. Tester l'interface avec un visiteur anonyme et vérifier qu'elle ne révèle aucune donnée privée.
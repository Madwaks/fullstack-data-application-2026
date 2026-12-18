# Plan d'implémentation — Recherche urgente

> Le plan part de la fiche validée et couvre uniquement le MVP. Chaque étape doit pouvoir être
> implémentée, testée et relue sans laisser l'application dans un état incohérent.

**Fiche** : [fiche.md](fiche.md)  
**Statut** : livré

## 1. Rappel du périmètre

- **User stories couvertes par ce plan :** US-01 (publier, consulter et annuler une demande),
  US-02 (proposer un objet disponible) et US-03 (accepter une proposition et créer une réservation
  atomiquement).
- **Hors plan (renvoyé à une itération suivante) :** notifications push/e-mail, messagerie
  instantanée (seul le champ `message` optionnel d'une proposition est prévu), publication d'un
  objet depuis le formulaire de proposition, filtres/tri avancés et refus individuel d'une
  proposition. L'expiration automatique des demandes reste au backlog.
- La proposition d'un objet au-dessus du budget est autorisée : le prix de l'objet est affiché et
  le demandeur décide s'il accepte. Aucun filtre de budget n'est ajouté au MVP.

## 2. Décisions retenues

- Reprendre la section 7 de la fiche : créer la réservation à l'acceptation en réutilisant la
  logique existante, imposer l'unicité `(demande_id, item_id)` en base et permettre une proposition
  au-dessus du budget en affichant clairement le tarif journalier.
- La fiche autorise `date_debut = date_fin`, mais le schéma `ReservationCreate` et la contrainte
  de `Reservation` imposent `date_fin > date_debut`. Suivant l'arbitrage retenu, appliquer cette
  règle stricte aux demandes urgentes également. AC-01.1 a été corrigé pour dire
  `date_debut < date_fin`.
- Les fichiers de routes backend sont sous `backend/app/routers/` (et non `api/routes/`). Le client
  HTTP frontend est `frontend/app/api_client.py` (et non `frontend/app/services/api_client.py`).
  Les nouveaux modules suivent ces emplacements existants.
- Créer les tables `demandes_urgentes` et `propositions_pret`, avec des colonnes non nulles,
  clés étrangères nommées vers `users`, `items` et `demandes_urgentes`, et des contraintes
  nommées : titre non vide, budget positif, dates cohérentes, statuts autorisés et unicité
  `(demande_id, item_id)`. Les propositions sont supprimées en cascade avec leur demande.
- Générer une nouvelle révision Alembic après la tête actuelle `8cdccf97b8ed` ; ne modifier aucune
  migration existante. Utiliser une migration réversible et des index sur les statuts/dates utiles
  aux listes ouvertes et à la consultation des propositions.
- Les règles métier et autorisations appartiennent à `DemandeUrgenteService`. Les routes utilisent
  `CurrentUser` et `DbSession`, et transmettent l'identifiant authentifié ; aucun identifiant de
  demandeur ou de prêteur n'est accepté depuis le corps JSON. Les services lèvent les exceptions
  métier existantes (`NotFoundError`, `ForbiddenError`, `ConflictError`, `InvalidInputError`) ;
  les gestionnaires de `app.main` les traduisent en statuts HTTP.
- Pour créer une réservation lors de l'acceptation, construire un `ReservationCreate` depuis l'objet
  proposé et les dates de la demande, puis appeler
  `ReservationService(db).create_reservation(..., borrower_id=demandeur_id)`. Cette méthode
  appelle `ItemRepository.get_for_update`, contrôle la disponibilité et
  `ReservationRepository.has_overlap`, puis `ReservationRepository.add`. Ce dernier appelle
  `PassationRepository.create_for_reservation`, qui produit les codes PIN. Ne pas dupliquer ces
  contrôles, cette insertion, ni la génération de PIN dans le nouveau service.
- L'acceptation verrouille la demande avant de vérifier son état et verrouille l'objet par
  l'intermédiaire de `ReservationService.create_reservation`. Les changements de statut de la
  proposition choisie, des autres propositions et de la demande restent dans la même transaction
  que la réservation et ses PIN. `get_db` commit après une réponse réussie et rollback sur
  exception : ne pas appeler `commit()` dans les services.
- Pour rester cohérent avec la création de réservation existante, la vérification d'occupation
  réutilise `ReservationRepository.has_overlap` (toute réservation autre qu'`annulee`, sur les
  périodes `[date_debut, date_fin)`). Cette méthode est plus large que le terme « réservation
  active » de la fiche, mais garantit qu'une proposition ne passe pas un contrôle que la création
  finale refuserait.
- Le détail d'une demande renvoie ses propositions avec les données utiles de l'objet (dont
  `tarif_jour`) ; le tarif reste celui actuellement porté par `Item`, car `Reservation` ne conserve
  pas de snapshot de prix. Ajouter un filtre `owner_id` facultatif à la liste existante `GET /items`
  pour permettre au formulaire frontend de proposer parmi les objets du prêteur sans charger une
  liste publique paginée puis la filtrer côté navigateur.
- La demande liste et le détail sont réservés aux utilisateurs authentifiés conformément à la
  fiche. L'annulation est réservée au demandeur ; la proposition est réservée au propriétaire de
  l'objet, différent du demandeur ; l'acceptation est réservée au demandeur.
- L'interface est rendue avec FastAPI/Jinja2 et suit les routers, templates, cookie
  `access_token`, transmission explicite du jeton à `ApiClient` et redirections `303` existants.
  Ajouter le lien « Recherche urgente » dans la navigation de `base.html`.

## 3. Étapes

### Étape 1 — Créer les tables et contraintes Alembic

- **Objectif** : Ajouter les structures persistantes des demandes et propositions sans toucher aux
  tables existantes.
- **Fichiers touchés** :
  - `backend/alembic/versions/511b940c79e6_create_demandes_urgentes.py` (créé avec Alembic ;
    `down_revision = "8cdccf97b8ed"`).
- **Changements** :
  - Créer `demandes_urgentes` avec demandeur, titre, description, dates, budget, statut et
    horodatages nécessaires ; nommer explicitement chaque FK et contrainte `CHECK`.
  - Créer `propositions_pret` avec demande, objet, prêteur, message optionnel, statut et
    horodatages ; imposer `uq_propositions_pret_demande_item` sur
    `(demande_id, item_id)`.
  - Définir les statuts initiaux `ouverte` et `en_attente`, ainsi que les statuts documentés par le
    workflow (`satisfaite`, `annulee`, `acceptee`, `declinee`).
  - Créer les index utiles aux demandes ouvertes ordonnées par date de création/début et aux
    propositions ordonnées par demande/date de création.
  - Implémenter `downgrade()` en supprimant d'abord les index puis les tables dépendantes dans
    l'ordre `propositions_pret`, `demandes_urgentes`.
- **Tests à écrire** :
  - Vérification d'intégration de l'upgrade et du downgrade sur une base PostgreSQL de test
    isolée ; vérifier les deux tables, les FK, les contraintes nommées et l'index unique.
- **Critères d'acceptation couverts** : aucun directement — prérequis de persistance.
- **Vérification** : sur base PostgreSQL de test, `docker compose run --rm backend alembic upgrade
  head`, puis vérifier la tête avec `docker compose run --rm backend alembic current`. Tester le
  downgrade uniquement sur une base jetable.

### Étape 2 — Ajouter modèles et repositories

- **Objectif** : Représenter les demandes/propositions et fournir au service les lectures, écritures
  et verrous nécessaires.
- **Fichiers touchés** :
  - `backend/app/models/demande_urgente.py` (créé).
  - `backend/app/models/proposition_pret.py` (créé).
  - `backend/app/models/__init__.py` (modifié).
  - `backend/app/repositories/demande_urgente.py` (créé).
  - `backend/app/repositories/proposition_pret.py` (créé).
  - `backend/app/repositories/item.py` (modifié pour le filtre `owner_id`).
  - `backend/app/repositories/reservation.py` (lecture du chevauchement existante réutilisée ;
    modification uniquement si une méthode ciblée est nécessaire).
  - `backend/tests/test_demandes_urgentes.py` (créé).
  - `backend/tests/test_items.py` (ajout d'un test du filtre propriétaire).
- **Changements** :
  - Définir les modèles SQLAlchemy avec relations typées entre demande, demandeur, proposition,
    prêteur et item ; importer les nouveaux modèles dans `app.models` afin que
    `Base.metadata.create_all` et Alembic les voient.
  - Dans `DemandeUrgenteRepository`, fournir `get`, `get_for_update`, liste ouverte, insertion et
    mise à jour des statuts.
  - Dans `PropositionPretRepository`, fournir `get`, lecture verrouillée, insertion et liste
    ordonnée pour une demande.
  - Ajouter `owner_id` comme filtre optionnel à `ItemRepository.list` ; ne pas changer les
    paramètres ni le comportement par défaut existants.
  - Réutiliser `ItemRepository.get_for_update` et
    `ReservationRepository.has_overlap(item_id, date_debut, date_fin)` tels quels si possible.
- **Tests à écrire** :
  - `test_demandes_urgentes_contraintes_dates_budget_titre_et_statuts` : PostgreSQL refuse les
    valeurs hors contraintes.
  - `test_propositions_pret_unicite_demande_item` : une deuxième proposition du même objet pour la
    même demande viole l'index/contrainte nommée.
  - `test_demandes_urgentes_repositories_liste_et_verrouillage` : les listes sont ordonnées et la
    méthode verrouillée émet une lecture `FOR UPDATE`.
  - `test_list_items_filtre_par_owner_id` : le filtre ne retourne que les objets du propriétaire
    demandé, sans modifier la liste non filtrée.
- **Critères d'acceptation couverts** : aucun directement — prérequis de persistance et de sélection
  d'objet.
- **Vérification** :
  `docker compose run --rm backend pytest -q tests/test_demandes_urgentes.py tests/test_items.py`.

### Étape 3 — Ajouter schémas Pydantic et service métier

- **Objectif** : Valider les payloads et implémenter les règles d'accès, disponibilité et transition
  des demandes/propositions.
- **Fichiers touchés** :
  - `backend/app/schemas/demande_urgente.py` (créé).
  - `backend/app/schemas/proposition_pret.py` (créé).
  - `backend/app/services/demande_urgente.py` (créé).
  - `backend/app/services/item.py` (ajout du filtre `owner_id` à `list_items`).
  - `backend/tests/test_demandes_urgentes.py` (complété).
- **Changements** :
  - Définir `DemandeUrgenteCreate`, `DemandeUrgenteRead`,
    `PropositionPretCreate` et `PropositionPretRead` avec les DTOs adaptés à
    `from_attributes=True`. Valider titre non vide, budget strictement positif, et
    `date_fin > date_debut`. La proposition contient `item_id` et un `message` optionnel ; ni
    `demandeur_id` ni `preteur_id` ne viennent du client.
  - Implémenter `DemandeUrgenteService` pour créer/lister/lire/annuler les demandes, créer une
    proposition et accepter une proposition.
  - À la création d'une proposition, verrouiller la demande puis l'objet ; vérifier demande ouverte,
    absence d'auto-proposition, propriété de l'objet, disponibilité et absence de chevauchement.
    Laisser la contrainte unique arbitrer le doublon en conflit métier `409`.
  - À l'acceptation, verrouiller la demande et recharger proposition/statuts, confirmer que
    l'utilisateur est le demandeur et que la demande est ouverte, puis appeler le
    `ReservationService` existant avec `ReservationCreate(item_id, date_debut, date_fin)`. Après
    cette création réussie, marquer la proposition choisie `acceptee`, les autres
    `declinee`, la demande `satisfaite`, dans la transaction commune. Toute exception doit laisser
    le rollback de `get_db` annuler la transaction entière.
  - Traduire les impossibilités d'état en `ConflictError`, les identifiants absents en
    `NotFoundError` et les violations de propriété en `ForbiddenError`. Ne pas lever
    `HTTPException` depuis le service.
  - Ajouter `owner_id` facultatif à `ItemService.list_items`, en maintenant pagination, recherche et
    filtre de disponibilité existants.
- **Tests à écrire** :
  - Tests de service des règles de dates/titre/budget, droits, état ouvert et disponibilité.
  - `test_service_acceptation_appelle_reservation_service_et_reutilise_creation_pin` : espionner
    l'appel à `ReservationService.create_reservation` et vérifier qu'une réservation créée reçoit
    sa passation via `ReservationRepository.add`/`PassationRepository.create_for_reservation`.
  - `test_service_acceptation_verrouille_demande_et_objet_avant_transition` : vérifier le protocole
    de verrouillage et la relecture des données.
- **Critères d'acceptation couverts** : aucun directement — règles métier validées ensuite par
  l'API.
- **Vérification** :
  `docker compose run --rm backend pytest -q tests/test_demandes_urgentes.py tests/test_items.py
  tests/test_reservations.py`.

### Étape 4 — Exposer l'API et tester les critères d'acceptation

- **Objectif** : Ajouter les routes REST protégées et couvrir explicitement les codes HTTP,
  transitions, permissions et rollback.
- **Fichiers touchés** :
  - `backend/app/routers/demandes_urgentes.py` (créé).
  - `backend/app/routers/items.py` (ajout du paramètre facultatif `owner_id`).
  - `backend/app/main.py` (enregistrer le nouveau router).
  - `backend/tests/test_demandes_urgentes.py` (tests API pour tous les AC).
  - `backend/tests/test_items.py` (test API du filtre propriétaire si non couvert à l'étape 2).
- **Changements** :
  - Exposer `GET /demandes` (liste ouverte), `POST /demandes` (`201`), `GET /demandes/{id}`,
    `POST /demandes/{id}/annuler`, `POST /demandes/{id}/propositions` (`201`) et
    `POST /propositions/{id}/accepter`.
  - Répondre par `200` pour les lectures/actions de statut et utiliser `CurrentUser` sur toutes les
    routes du workflow, notamment lecture, annulation, proposition et acceptation.
  - Inclure dans le détail les propositions avec leurs items et `tarif_jour`, y compris un tarif
    supérieur au budget ; ne pas introduire de route de refus individuel hors MVP.
  - Ajouter le filtre `owner_id` aux paramètres de `GET /items`, puis transmettre ce paramètre
    jusqu'au repository. La route reste compatible avec les appels existants sans filtre.
- **Tests à écrire** :
  - `test_ac_01_1_publier_demande_ouverte_et_lister_200` : création avec dates strictement
    croissantes, statut `ouverte`, `201`, demande présente dans la liste ouverte.
  - `test_ac_01_2_routes_ecriture_refusent_anonyme` : tentative anonyme de publier, proposer et
    accepter, chacune répond `401`.
  - `test_ac_01_3_schema_refuse_dates_budget_et_titre_invalides` : date de fin égale/antérieure,
    budget nul/négatif et titre vide donnent `422`.
  - `test_ac_01_4_annuler_demande_propre_et_refuser_tiers` : Bob obtient `200` et `annulee` ;
    Alice obtient `403`.
  - `test_ac_02_1_proposer_item_disponible_cree_en_attente` : proposition admissible créée `201`
    avec statut `en_attente`.
  - `test_ac_02_2_refuser_proposition_item_autre_proprietaire_403` : un prêteur ne peut pas
    proposer l'objet d'un tiers.
  - `test_ac_02_3_refuser_auto_proposition` : le demandeur ne peut pas proposer son propre objet
    (`403`).
  - `test_ac_02_4_refuser_item_indisponible_ou_reserve_409` : item indisponible et réservation
    chevauchante partiellement donnent chacun `409`.
  - `test_ac_02_5_refuser_proposition_demande_non_ouverte_ou_absente` : demande satisfaite/annulée
    en `409`, demande inconnue en `404`.
  - `test_ac_02_6_refuser_doublon_demande_item_409` : deuxième proposition du même item et de la
    même demande en `409`.
  - `test_ac_03_1_accepter_proposition_cree_reservation_pin_et_decline_autres` : dans la réponse
    et la base, P1 est `acceptee`, P2 `declinee`, la demande `satisfaite`, la réservation `active`
    et les deux PIN de passation existent.
  - `test_ac_03_2_refuser_acceptation_par_non_demandeur_403` : un prêteur ne peut pas accepter
    l'offre.
  - `test_ac_03_3_conflit_acceptation_rollbacke_demande_et_propositions` : créer un chevauchement
    après la proposition ; vérifier `409` et que la demande reste `ouverte` et que P1/P2 restent
    `en_attente`.
  - `test_ac_03_4_refuser_acceptation_demande_non_ouverte_ou_proposition_absente` : états fermé
    `409`, identifiant de proposition absent `404`.
- **Critères d'acceptation couverts** : AC-01.1 à AC-01.4, AC-02.1 à AC-02.6 et AC-03.1 à
  AC-03.4.
- **Vérification** :
  `docker compose run --rm backend pytest -q tests/test_demandes_urgentes.py tests/test_items.py
  tests/test_reservations.py`.

### Étape 5 — Ajouter les pages frontend et la navigation

- **Objectif** : Permettre au demandeur de publier/suivre une demande et au prêteur d'y proposer un
  de ses objets, sans déplacer de logique métier dans les routes Jinja2.
- **Fichiers touchés** :
  - `frontend/app/api_client.py` (ajout des appels API sans état et transmission explicite du jeton).
  - `frontend/app/routers/demandes.py` (créé).
  - `frontend/app/main.py` (enregistrer le router frontend).
  - `frontend/app/templates/base.html` (lien de navigation).
  - `frontend/app/static/style.css` (style d'avertissement de dépassement du budget).
  - `frontend/app/templates/demandes/list.html` (créé).
  - `frontend/app/templates/demandes/detail.html` (créé).
  - `frontend/tests/test_demandes_ui.py` (créé).
- **Changements** :
  - Ajouter à `ApiClient` les méthodes pour lister/créer/lire/annuler les demandes et créer/accepter
    une proposition ; transmettre `token` par appel, sans le conserver en attribut.
  - Créer les pages `GET /demandes` et `GET /demandes/{id}` ; créer les actions POST pour
    publication, annulation, proposition et acceptation. Les actions exigent le cookie via
    `TokenDep`, redirigent en `303` après succès et affichent les erreurs API `403/404/409/422`
    dans la page concernée.
  - Dans le formulaire de proposition, charger `GET /items?owner_id=<utilisateur courant>` et ne
    présenter que les objets disponibles ; afficher leur tarif, avec un avertissement visuel si
    celui-ci dépasse le budget. La règle demeure appliquée dans le backend.
  - Afficher les actions selon le rôle et l'état : annulation au demandeur tant que la demande est
    ouverte, proposition à un prêteur qui possède un objet éligible, acceptation au demandeur pour
    une proposition en attente. Afficher l'historique des propositions au détail.
  - Ajouter « Recherche urgente » dans `base.html` et suivre la navigation et les formulaires
    Jinja2 existants.
- **Tests à écrire** :
  - `test_api_client_demandes_transmet_les_jetons_par_appel` : méthodes et URLs API exactes, aucun
    état de jeton sur `ApiClient`.
  - `test_ui_demandes_liste_et_formulaire_publication_authentifie` : lien de navigation, formulaire
    authentifié et redirection après succès.
  - `test_ui_demande_detail_actions_visibles_selon_role_et_statut` : demandeur, prêteur,
    utilisateur tiers et demande non ouverte.
  - `test_ui_proposition_limitee_aux_objets_du_preteur_et_affiche_budget` : les objets propres
    disponibles sont sélectionnables et le tarif au-dessus du budget est signalé, sans bloquer.
  - `test_ui_actions_demandes_affichent_erreurs_api_et_redirigent_303` : erreurs de conflit et
    validation affichées ; actions réussies redirigées.
- **Critères d'acceptation couverts** : parcours navigateur complémentaire à AC-01.1, AC-01.4,
  AC-02.1 et AC-03.1 ; les codes HTTP et toutes les règles d'acceptation sont vérifiés par les tests
  API de l'étape 4.
- **Vérification** :
  `docker compose run --rm frontend python -m unittest discover -s tests -p
  "test_demandes_ui.py"` puis `docker compose run --rm backend pytest -q`.

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_publier_demande_ouverte_et_lister_200` | 4 |
| AC-01.2 | `test_ac_01_2_routes_ecriture_refusent_anonyme` | 4 |
| AC-01.3 | `test_ac_01_3_schema_refuse_dates_budget_et_titre_invalides` | 4 |
| AC-01.4 | `test_ac_01_4_annuler_demande_propre_et_refuser_tiers` | 4 |
| AC-02.1 | `test_ac_02_1_proposer_item_disponible_cree_en_attente` | 4 |
| AC-02.2 | `test_ac_02_2_refuser_proposition_item_autre_proprietaire_403` | 4 |
| AC-02.3 | `test_ac_02_3_refuser_auto_proposition` | 4 |
| AC-02.4 | `test_ac_02_4_refuser_item_indisponible_ou_reserve_409` | 4 |
| AC-02.5 | `test_ac_02_5_refuser_proposition_demande_non_ouverte_ou_absente` | 4 |
| AC-02.6 | `test_ac_02_6_refuser_doublon_demande_item_409` | 4 |
| AC-03.1 | `test_ac_03_1_accepter_proposition_cree_reservation_pin_et_decline_autres` | 4 |
| AC-03.2 | `test_ac_03_2_refuser_acceptation_par_non_demandeur_403` | 4 |
| AC-03.3 | `test_ac_03_3_conflit_acceptation_rollbacke_demande_et_propositions` | 4 |
| AC-03.4 | `test_ac_03_4_refuser_acceptation_demande_non_ouverte_ou_proposition_absente` | 4 |

## 5. Migration et retour arrière

- **Upgrade** : appliquer la nouvelle révision après `8cdccf97b8ed`. Elle ajoute uniquement
  `demandes_urgentes` et `propositions_pret`, leurs contraintes et leurs index ; aucune donnée
  existante de `users`, `items` ou `reservations` n'est modifiée.
- **Downgrade** : supprimer les index, puis `propositions_pret`, puis `demandes_urgentes`. Sur une
  base contenant la feature, cette opération supprime l'historique des demandes et propositions.
  Elle ne supprime pas les réservations déjà créées depuis ces propositions.
- **Annulation après livraison** : désactiver d'abord le lien et les formulaires frontend, puis les
  routes API ; exporter si nécessaire les demandes/propositions avant downgrade. Les réservations
  résultantes restent des réservations GearShare normales avec leurs PIN et ne doivent pas être
  annulées automatiquement. N'exécuter le downgrade qu'après sauvegarde et validation métier.

## 6. Recette manuelle

1. Démarrer la stack et créer deux comptes, Alice (prêteuse) et Bob (demandeur). Depuis la
   navigation, vérifier que chacun peut ouvrir « Recherche urgente ».
2. En session Bob, publier une demande avec un titre non vide, une période où `date_fin` est
   strictement postérieure à `date_debut` et un budget positif. Vérifier la redirection, le statut
   `ouverte` et sa présence dans la liste.
3. En session Alice, créer un objet disponible et consulter la demande de Bob. Proposer cet objet
   ; vérifier le statut `en_attente`, le message éventuel et le tarif journalier affiché.
4. Répéter avec un objet au-dessus du budget. Vérifier qu'il reste proposable et que son tarif est
   signalé sans blocage. Vérifier qu'un objet indisponible, réservé sur une partie du créneau,
   appartenant à un tiers ou déjà proposé ne peut pas être soumis.
5. En session Bob, consulter les propositions et accepter l'offre d'Alice. Vérifier que la demande
   devient `satisfaite`, l'offre choisie `acceptee`, les autres `declinee` et qu'une réservation
   `active` apparaît. Vérifier sur la réservation que les codes PIN sont ceux générés par le
   parcours normal de passation.
6. Refaire le parcours avec une proposition, puis faire réserver le même objet sur le créneau avant
   l'acceptation. Tenter d'accepter : vérifier le conflit affiché et que la demande et toutes ses
   propositions gardent leur statut antérieur.
7. Créer une autre demande et l'annuler comme Bob ; vérifier `annulee` et l'impossibilité de la
   proposer ensuite. Depuis Alice, tenter l'annulation ; vérifier le refus.
8. Refaire les actions de publication, proposition et acceptation en visiteur : vérifier la
   redirection vers la connexion. Tester les mêmes actions avec un compte non autorisé : vérifier
   l'absence des contrôles dans l'interface et le refus de l'API.
9. Soumettre une date égale ou antérieure à la date de début, un budget nul/négatif et un titre
   vide ; vérifier les erreurs de validation sans création partielle.

## Décisions validées et prérequis

- AC-01.1 a été aligné sur le contrat de réservation existant : `date_debut < date_fin`.
- L'ajout du filtre facultatif `owner_id` à `GET /items` est autorisé et reste prévu à l'étape 2.
- Aucun snapshot de prix n'est requis pour cette feature : l'offre et l'écran présenteront le
  `tarif_jour` courant de `Item`.
- Les étapes 1 à 5 sont implémentées et les validations prescrites sont réussies : tests UI frontend
  ciblés et suite complète de tests backend.

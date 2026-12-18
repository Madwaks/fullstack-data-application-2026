# Plan d'implémentation — Prolongation de prêt négociée

**Fiche :** `fiche.md`  
**Statut :** validé

## 1. Rappel du périmètre
- **User stories couvertes par ce plan :** US-01, US-02, US-03
- **Hors plan (renvoyé à une itération suivante) :** contre-proposition de date par le prêteur, raccourcissement d’une réservation, notifications par e-mail ou temps réel et paiement en ligne / encaissement automatique.

## 2. Décisions retenues
- Reprendre les décisions de la section 7 de la fiche : refuser dès la demande un créneau déjà pris, revérifier sa disponibilité à l’acceptation, n’autoriser qu’une demande `en_attente` par réservation et conserver `ancienne_date_fin` et `nouvelle_date_fin` dans chaque demande.
- Créer une nouvelle migration, sans modifier les migrations existantes. L’identifiant Alembic actuel est `b54fd39e12ab` ; la nouvelle révision aura `down_revision = "b54fd39e12ab"`.
- Ajouter `prolongations_pret` avec une FK `reservation_id` vers `reservations.id` en `ON DELETE CASCADE`, les dates, le motif, le statut, `created_at` et `traitee_at`. Ajouter des contraintes `CHECK` sur l’ordre des dates, les statuts autorisés et le motif non vide, ainsi qu’un index unique partiel PostgreSQL sur `reservation_id` où `statut = 'en_attente'`. Ajouter aussi un index de lecture sur `(reservation_id, created_at)`.
- Respecter la convention de disponibilité déjà employée par les réservations : les périodes sont traitées comme `[date_debut, date_fin)`. Pour une demande, rechercher un chevauchement avec `autre.date_debut < nouvelle_date_fin` et `autre.date_fin > ancienne_date_fin`, sur une autre réservation `active` du même objet.
- Sérialiser les vérifications de chevauchement en verrouillant la ligne `Item` (`SELECT ... FOR UPDATE`) avant la vérification et l’écriture. Utiliser le même verrou dans la création de réservation existante et dans la demande/l’acceptation de prolongation ; à défaut, une réservation créée concurremment ne respecterait pas le même protocole. Après acquisition du verrou, relire et revalider la réservation et son statut. L’index unique partiel reste la protection finale contre deux demandes en attente.
- Exposer exactement ces routes :
  - `POST /reservations/{reservation_id}/prolongations` — `201 Created`.
  - `GET /reservations/{reservation_id}/prolongations` — `200 OK`, ordre croissant de `created_at`.
  - `POST /prolongations/{prolongation_id}/accepter` — `200 OK`.
  - `POST /prolongations/{prolongation_id}/refuser` — `200 OK`.
- Protéger la création pour l’emprunteur, l’arbitrage pour le propriétaire et l’historique pour l’emprunteur ou le propriétaire. Toutes les routes exigent `CurrentUser`. Conserver les codes attendus : `401`, `403`, `404`, `409` et `422`.
- Le schéma de réponse `ProlongationRead` exposera `total_avant` et `total_propose`, calculés en `Decimal` à partir de `(date_fin - date_debut).days * tarif_jour`. Pour l’historique, ces valeurs décrivent les dates de la demande concernée, même si celle-ci a été refusée. Le choix règle la question ouverte de la fiche en suivant sa recommandation.
- La règle métier reste dans `ProlongationService`. Comme la comparaison de `nouvelle_date_fin` avec la date de fin actuelle ne peut pas être validée par le schéma seul, ajouter une exception métier de validation mappée en `422`, sans lever d’`HTTPException` depuis le service.
- Intégrer le parcours dans `items/detail.html` via les routers Jinja2 existants. L’API client reste sans état : le jeton est transmis explicitement à chaque appel.

## 3. Étapes

### Étape 1 — Créer la table des demandes de prolongation
- **Objectif :** Ajouter la structure PostgreSQL et ses contraintes sans modifier ni migrer les réservations existantes.
- **Fichiers touchés :**
  - `backend/alembic/versions/c8d3f0a2b761_create_prolongations_pret.py` (créé ; révision `c8d3f0a2b761`, `down_revision = "b54fd39e12ab"`).
- **Changements :** Créer `prolongations_pret`, ses colonnes non nulles, les valeurs par défaut et la FK cascade ; définir les `CHECK` et l’index unique partiel sur les demandes en attente, ainsi que l’index `(reservation_id, created_at)`. Le `downgrade()` supprime d’abord les index puis la table.
- **Tests à écrire :**
  - N/A — prérequis technique ; vérifier l’application de la migration et l’existence des contraintes et index dans PostgreSQL.
- **Critères d’acceptation couverts :** N/A — prérequis technique.
- **Vérification :** `docker compose run --rm backend alembic upgrade head` — commit : `feat(db): add prolongation requests table`.

### Étape 2 — Ajouter le modèle et les repositories
- **Objectif :** Représenter les demandes en base et fournir les lectures, écritures et verrous nécessaires au service.
- **Fichiers touchés :**
  - `backend/app/models/prolongation_pret.py` (créé).
  - `backend/app/models/__init__.py` (modifié).
  - `backend/app/repositories/prolongation_pret.py` (créé).
  - `backend/app/repositories/reservation.py` (modifié).
  - `backend/app/repositories/item.py` (modifié).
  - `backend/tests/test_prolongations.py` (créé).
- **Changements :** Définir `ProlongationPret` avec types, contraintes et relation vers `Reservation`. Enregistrer le modèle au chargement du paquet. Ajouter au repository de prolongation les méthodes de lecture, lecture verrouillée, ajout et liste triée ; ajouter au repository Item une lecture `FOR UPDATE` ; ajouter au repository Reservation la requête de chevauchement des réservations actives en excluant l’identifiant fourni.
- **Tests à écrire :**
  - `test_prolongation_model_check_dates_et_motif` : la base refuse les dates incohérentes et un motif vide.
  - `test_prolongation_index_unique_partiel_en_attente` : une deuxième demande en attente sur une réservation est refusée par PostgreSQL ; une demande déjà traitée n’empêche pas une nouvelle demande.
  - `test_prolongation_repository_liste_par_date_creation_croissante` : le repository restitue l’historique dans l’ordre demandé.
  - `test_repository_item_for_update_verrouille_la_ligne` : le chemin de lecture verrouillée émet une requête avec `FOR UPDATE`.
- **Critères d’acceptation couverts :** N/A — prérequis technique.
- **Vérification :** `docker compose run --rm backend pytest -q tests/test_prolongations.py -k "model or index or repository"` — commit : `feat(db): add prolongation model and repositories`.

### Étape 3 — Implémenter les schémas et règles métier
- **Objectif :** Valider les demandes et appliquer les transitions de prolongation de manière atomique et autorisée.
- **Fichiers touchés :**
  - `backend/app/schemas/prolongation_pret.py` (créé).
  - `backend/app/services/prolongation_pret.py` (créé).
  - `backend/app/services/reservation.py` (modifié).
  - `backend/app/core/exceptions.py` (modifié).
  - `backend/app/main.py` (modifié pour le gestionnaire de validation `422`).
  - `backend/tests/test_prolongations.py` (modifié).
  - `backend/tests/test_reservations.py` (modifié).
- **Changements :** Définir le schéma d’entrée (`nouvelle_date_fin`, motif nettoyé, non vide et limité à 500 caractères) et le schéma de sortie avec `total_avant` et `total_propose`. Implémenter `request_extension(reservation_id, payload, user_id)`, `accept(prolongation_id, user_id)`, `refuse(prolongation_id, user_id)` et `list_for_reservation(reservation_id, user_id)`. Dans chaque opération d’écriture, verrouiller l’objet avant le contrôle de chevauchement ; à l’acceptation, revalider sous verrou l’état de la réservation et de la demande, puis mettre à jour `date_fin`, le statut et `traitee_at` dans la même transaction. En cas de refus, ne pas modifier `date_fin`. Adapter `ReservationService.create_reservation` pour prendre le même verrou avant son contrôle de chevauchement. Lever les exceptions métier pour les refus d’accès, les états invalides, les conflits et les dates invalides.
- **Tests à écrire :**
  - `test_service_prolongation_verrouille_objet_et_revalide_apres_verrou` : la demande et l’acceptation contrôlent les données après acquisition du verrou.
  - `test_service_prolongation_conflit_sur_chevauchement_actif` : une réservation active chevauchante empêche la demande.
  - `test_service_prolongation_acceptation_reverifie_chevauchement_sans_modifier_etat` : un conflit apparu après la demande laisse la demande et la réservation inchangées.
  - `test_service_prolongation_totaux_tarifaires_utilisent_duree_en_jours` : les totaux suivent la durée date à date et le tarif journalier.
  - `test_create_reservation_verrouille_item_avant_controle_chevauchement` : la création de réservation utilise le verrou partagé.
- **Critères d’acceptation couverts :** N/A — prérequis métier aux tests API de l’étape 4.
- **Vérification :** `docker compose run --rm backend pytest -q tests/test_prolongations.py tests/test_reservations.py` — commit : `feat(prolongation): implement atomic business rules`.

### Étape 4 — Exposer l’API REST et vérifier les critères
- **Objectif :** Publier les quatre routes et vérifier leurs statuts, autorisations, transitions et réponses.
- **Fichiers touchés :**
  - `backend/app/routers/prolongations.py` (créé).
  - `backend/app/main.py` (modifié pour inclure le router).
  - `backend/tests/test_prolongations.py` (modifié).
- **Changements :** Déclarer les quatre routes exactes de la section 2 avec `CurrentUser`, `DbSession`, les schémas de réponse et les statuts HTTP prescrits. Les routes de création et de consultation retrouvent d’abord la réservation ; l’arbitrage retrouve la demande. Les services appliquent les permissions, tandis que le gestionnaire d’erreurs traduit les exceptions métier. Retourner les champs de calcul tarifaire dans les réponses et ne jamais exposer d’identité depuis le corps JSON.
- **Tests à écrire :**
  - `test_ac_01_1_creer_demande_active_retourne_201_et_totaux` : création `201`, dates et statut `en_attente`, totaux attendus.
  - `test_ac_01_2_creation_prolongation_reservation_inexistante_retourne_404` : réservation absente.
  - `test_ac_01_3_creation_prolongation_exige_emprunteur_authentifie` : anonyme `401`, propriétaire ou tiers `403`.
  - `test_ac_01_4_creation_prolongation_reservation_inactive_retourne_409` : aucun enregistrement créé pour une réservation inactive.
  - `test_ac_01_5_creation_prolongation_valide_date_et_motif` : date non postérieure, motif vide, espaces ou dépassant 500 caractères donnent `422`.
  - `test_ac_01_6_creation_prolongation_demande_deja_en_attente_retourne_409` : une seule demande en attente.
  - `test_ac_01_7_creation_prolongation_chevauchement_actif_retourne_409` : chevauchement avec une réservation active du même objet.
  - `test_ac_02_1_accepter_prolongation_met_a_jour_reservation_et_totaux` : `200`, statut `acceptee`, `traitee_at` renseigné, date et total mis à jour.
  - `test_ac_02_2_refuser_prolongation_conserve_date_fin` : `200`, statut `refusee`, `traitee_at` renseigné et date de fin inchangée.
  - `test_ac_02_3_arbitrer_prolongation_inexistante_retourne_404` : accepter et refuser une demande absente.
  - `test_ac_02_4_arbitrage_prolongation_exige_proprietaire_authentifie` : anonyme `401`, emprunteur ou tiers `403`.
  - `test_ac_02_5_arbitrer_demande_traitee_ou_reservation_inactive_retourne_409` : état inchangé après conflit.
  - `test_ac_02_6_accepter_prolongation_conflit_apparu_ne_modifie_aucune_donnee` : conflit ajouté après la demande ; `409` et aucune modification.
  - `test_ac_03_1_historique_prolongations_autorise_et_trie` : emprunteur et propriétaire reçoivent `200` et l’ordre croissant.
  - `test_ac_03_2_historique_prolongations_refuse_aux_non_parties` : anonyme `401`, tiers `403`, réservation inconnue `404`.
  - `test_prolongation_et_creation_reservation_concurrentes_sont_serialisees` : deux transactions PostgreSQL utilisant le même objet ne peuvent pas valider un chevauchement concurrent.
- **Critères d’acceptation couverts :** AC-01.1, AC-01.2, AC-01.3, AC-01.4, AC-01.5, AC-01.6, AC-01.7, AC-02.1, AC-02.2, AC-02.3, AC-02.4, AC-02.5, AC-02.6, AC-03.1, AC-03.2.
- **Vérification :** `docker compose run --rm backend pytest -q tests/test_prolongations.py` — commit : `feat(api): expose negotiated loan extensions`.

### Étape 5 — Intégrer l’interface Jinja2 et ses tests
- **Objectif :** Permettre aux deux parties d’effectuer et de suivre les prolongations depuis la fiche de l’objet.
- **Fichiers touchés :**
  - `frontend/app/api_client.py` (modifié).
  - `frontend/app/routers/reservations.py` (modifié).
  - `frontend/app/routers/items.py` (modifié).
  - `frontend/app/templates/items/detail.html` (modifié).
  - `frontend/tests/test_prolongation_ui.py` (créé).
- **Changements :** Ajouter à l’API client des méthodes sans état pour créer, lister, accepter et refuser, en passant le jeton explicitement. Dans les routes frontend, fournir l’historique uniquement pour l’emprunteur concerné ou le propriétaire ; traiter les formulaires en `POST`, rediriger en `303` après succès et réafficher erreurs de validation ou conflits selon les conventions existantes. Dans le template, afficher le formulaire seulement pour l’emprunteur d’une réservation active sans demande en attente, les actions d’arbitrage seulement au prêteur, l’historique seulement aux parties et les totaux avant/proposés.
- **Tests à écrire :**
  - `test_ui_prolongation_formulaire_visible_uniquement_emprunteur_eligible` : formulaire absent pour visiteur, tiers et réservation non active.
  - `test_ui_prolongation_actions_visibles_uniquement_proprietaire` : boutons accepter/refuser réservés au prêteur pour une demande en attente.
  - `test_ui_prolongation_historique_visible_uniquement_aux_parties` : historique absent pour visiteur et tiers.
  - `test_ui_prolongation_affiche_totaux_et_erreurs_de_conflit` : totaux et retour d’erreur visibles dans la page.
- **Critères d’acceptation couverts :** AC-01.1, AC-01.3, AC-02.1, AC-02.2, AC-02.4, AC-02.6, AC-03.1, AC-03.2 — parcours UI complémentaires ; les statuts et règles API restent couverts par l’étape 4.
- **Vérification :** `docker compose run --rm backend pytest -q` puis `docker compose run --rm frontend python -m unittest discover -s tests -p "test_prolongation_ui.py"` — commit : `feat(frontend): add negotiated extension workflow`.

## 4. Traçabilité critères → tests
| Critère | Test | Étape |
|---|---|---|
| AC-01.1 | `test_ac_01_1_creer_demande_active_retourne_201_et_totaux` | 4 |
| AC-01.2 | `test_ac_01_2_creation_prolongation_reservation_inexistante_retourne_404` | 4 |
| AC-01.3 | `test_ac_01_3_creation_prolongation_exige_emprunteur_authentifie` | 4 |
| AC-01.4 | `test_ac_01_4_creation_prolongation_reservation_inactive_retourne_409` | 4 |
| AC-01.5 | `test_ac_01_5_creation_prolongation_valide_date_et_motif` | 4 |
| AC-01.6 | `test_ac_01_6_creation_prolongation_demande_deja_en_attente_retourne_409` | 4 |
| AC-01.7 | `test_ac_01_7_creation_prolongation_chevauchement_actif_retourne_409` | 4 |
| AC-02.1 | `test_ac_02_1_accepter_prolongation_met_a_jour_reservation_et_totaux` | 4 |
| AC-02.2 | `test_ac_02_2_refuser_prolongation_conserve_date_fin` | 4 |
| AC-02.3 | `test_ac_02_3_arbitrer_prolongation_inexistante_retourne_404` | 4 |
| AC-02.4 | `test_ac_02_4_arbitrage_prolongation_exige_proprietaire_authentifie` | 4 |
| AC-02.5 | `test_ac_02_5_arbitrer_demande_traitee_ou_reservation_inactive_retourne_409` | 4 |
| AC-02.6 | `test_ac_02_6_accepter_prolongation_conflit_apparu_ne_modifie_aucune_donnee` | 4 |
| AC-03.1 | `test_ac_03_1_historique_prolongations_autorise_et_trie` | 4 |
| AC-03.2 | `test_ac_03_2_historique_prolongations_refuse_aux_non_parties` | 4 |

## 5. Migration et retour arrière
- **Upgrade :** créer la nouvelle table, ses contraintes et ses index ; aucune ligne ni colonne de `reservations` n’est modifiée. Les réservations existantes restent utilisables.
- **Downgrade :** supprimer les index puis `prolongations_pret`. Cette opération supprime l’historique des demandes ; elle ne restaure pas automatiquement `reservations.date_fin` modifiée par une prolongation acceptée.
- **Annulation après livraison :** désactiver d’abord les formulaires et les routes de prolongation, puis exporter les demandes avant downgrade. Si le retour fonctionnel doit aussi annuler les extensions acceptées, réconcilier les `date_fin` à partir des chaînes `ancienne_date_fin` / `nouvelle_date_fin` avant de supprimer la table ; ne pas écraser automatiquement une date qui a été modifiée depuis ou qui est liée à une réservation ultérieure. Après sauvegarde et réconciliation, exécuter le downgrade correspondant.

## 6. Recette manuelle
1. Créer un objet appartenant à Alice, puis une réservation active empruntée par Bob, avec une date de fin future et un tarif journalier connu.
2. En session Bob, ouvrir la fiche de l’objet. Vérifier que le formulaire de prolongation est visible ; soumettre une date ultérieure et un motif valide.
3. Vérifier que la demande apparaît en attente, que l’historique donne l’ancienne et la nouvelle date et que les totaux avant/proposés correspondent au tarif et au nombre de jours.
4. En session Alice, ouvrir la même fiche et vérifier que l’historique et les boutons accepter/refuser sont visibles. Accepter une demande : vérifier le statut traité, la date de fin mise à jour et le nouveau total.
5. Avec une autre réservation active, soumettre une demande puis la refuser en session Alice. Vérifier que le statut devient refusé, que la date de fin initiale demeure inchangée et que l’historique reste consultable par les deux parties.
6. Refaire une demande, puis créer une réservation active concurrente sur les jours proposés avant l’arbitrage. Tenter l’acceptation : vérifier le conflit affiché et l’absence de changement à la demande comme à la réservation.
7. Réessayer une date de fin égale ou antérieure à la date actuelle, un motif vide, composé d’espaces ou dépassant 500 caractères, ainsi qu’une demande en attente supplémentaire. Vérifier les réponses de validation ou de conflit attendues.
8. En visiteur déconnecté, vérifier que les demandes et actions ne sont pas visibles et que toute tentative de soumission mène à l’authentification. En session d’un tiers non impliqué, vérifier l’absence d’historique et l’interdiction d’accepter ou refuser.
9. Vérifier enfin qu’une réservation annulée ou terminée ne permet ni demande ni arbitrage de prolongation.
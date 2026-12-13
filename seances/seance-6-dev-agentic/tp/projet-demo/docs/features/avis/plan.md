# Plan d’implémentation — Avis et réputation

**Fiche** : [fiche.md](fiche.md)  
**Statut** : validé

## 1. Rappel du périmètre

- **User stories couvertes par ce plan** : US-01 — clôturer une réservation active ; US-02 — déposer un avis vérifié unique ; US-03 — consulter publiquement les avis et la note moyenne d’une annonce.
- **Hors plan** : réputation agrégée par prêteur, modification ou suppression d’un avis, modération et signalement, réponse du prêteur, avis sur l’emprunteur, photos ou pièces jointes.

## 2. Décisions retenues

- Le statut `active` désigne une réservation acceptée/en cours et peut être clôturé par le propriétaire de l’annonce. Le statut `terminee` existant reste éligible à un avis, y compris pour les réservations déjà terminées.
- La clôture est le **prérequis fonctionnel livré en premier**. La base autorise déjà `terminee` ; cette étape ne nécessite donc pas de migration. Les étapes suivantes suivent l’ordre technique demandé pour les avis : base/migration, modèles et repositories, services et schémas, routes API, puis frontend.
- Ajouter `POST /reservations/{reservation_id}/terminer` pour la clôture, `POST /reservations/{reservation_id}/avis` pour déposer un avis et `GET /items/{item_id}/avis` pour consulter les avis et leur agrégat.
- L’avis référence uniquement la réservation. Son auteur est l’emprunteur de cette réservation ; l’identité publique affichée est son `display_name`. Aucun identifiant d’auteur ou de propriétaire n’est accepté depuis le corps de la requête.
- Un avis par réservation, note entière de 1 à 5 et commentaire facultatif limité à 500 caractères. L’avis est supprimé en cascade avec sa réservation ; une suppression d’annonce supprime ses réservations et donc leurs avis.
- La moyenne est calculée depuis les avis publiés et affichée avec une décimale. Une annonce sans avis renvoie une moyenne nulle, un compteur à zéro et une liste vide — jamais une note fictive.
- Les erreurs métier suivent les conventions existantes : 404 ressource inexistante, 403 action interdite, 409 conflit d’état ou avis déjà déposé, 422 données invalides, 401 utilisateur non authentifié.

## 3. Étapes

### Étape 1 — Prérequis : clôturer une réservation active

- **Objectif** : permettre au propriétaire de l’annonce de confirmer la restitution et de faire passer une réservation `active` à `terminee`.
- **Fichiers touchés** :
  - `backend/app/services/reservation.py`
  - `backend/app/schemas/reservation.py`
  - `backend/app/routers/reservations.py`
  - `backend/tests/test_reservations.py`
  - `frontend/app/api_client.py`
  - `frontend/app/routers/reservations.py`
  - `frontend/app/routers/items.py`
  - `frontend/app/templates/items/detail.html`
- **Changements** :
  - Ajouter une opération métier de clôture : réservation absente → 404 ; utilisateur autre que le propriétaire de l’annonce → 403 ; état différent de `active` → 409 ; réservation active du propriétaire → état `terminee`.
  - Exposer `terminee` dans `ReservationRead` sans rendre possible une clôture par simple modification générique de statut. Conserver l’annulation existante.
  - Ajouter l’action API et le bouton de clôture sur la fiche de l’annonce, visible uniquement au propriétaire.
  - Rafraîchir l’affichage après clôture ; l’authentification continue de passer par le cookie et le jeton explicite du client API.
- **Tests à écrire** :
  - `test_ac_01_1_cloturer_reservation_active_par_proprietaire`
  - `test_ac_01_2_cloturer_reservation_inexistante`
  - `test_ac_01_3_cloturer_reservation_interdite_autre_proprietaire`
  - `test_ac_01_4_cloturer_reservation_sans_authentification`
  - `test_ac_01_5_refuser_cloture_reservation_annulee_ou_terminee`
- **Critères d’acceptation couverts** : AC-01.1 à AC-01.5.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_reservations.py -k ac_01
  ```
  Recette navigateur : clôturer une réservation active comme propriétaire, puis vérifier que le statut affiché est `terminee` ; répéter avec un autre compte et vérifier le refus.

### Étape 2 — Base et migration de la table des avis

- **Objectif** : créer la persistance des avis avec les contraintes nécessaires à leur intégrité.
- **Fichiers touchés** :
  - `backend/alembic/versions/<revision>_create_avis.py`
- **Changements** :
  - Créer une nouvelle révision Alembic sans modifier la migration initiale.
  - Créer la table `avis` avec un identifiant, `reservation_id`, `note`, `commentaire` facultatif et date de création.
  - Ajouter une clé étrangère vers `reservations` avec suppression en cascade, une contrainte d’unicité sur `reservation_id` et une contrainte bornant la note entre 1 et 5.
  - Ne pas migrer les anciennes réservations `terminee` : elles sont déjà éligibles et ne nécessitent pas de clôture rétroactive.
- **Tests à écrire** :
  - `test_avis_migration_cree_table_et_contraintes` : vérifier que la révision s’applique et que les contraintes attendues sont présentes.
- **Critères d’acceptation couverts** : AC-02.1, AC-02.5 et AC-02.6, soutenus par les contraintes de persistance.
- **Vérification** :
  ```bash
  docker compose run --rm backend alembic upgrade head
  ```

### Étape 3 — Modèle et repository des avis

- **Objectif** : représenter les avis et encapsuler leur accès en base sans introduire de logique métier dans les routers.
- **Fichiers touchés** :
  - `backend/app/models/avis.py`
  - `backend/app/models/reservation.py`
  - `backend/app/models/__init__.py`
  - `backend/app/repositories/avis.py`
  - `backend/tests/test_avis.py`
- **Changements** :
  - Ajouter le modèle ORM `Avis` et sa relation avec `Reservation`; enregistrer le modèle dans `models/__init__.py` pour les métadonnées et les tests.
  - Ajouter les opérations repository nécessaires : rechercher l’avis d’une réservation, créer et lister les avis d’une annonce, calculer son compteur et sa moyenne.
  - Faire les recherches et agrégations en base, avec un nombre borné de requêtes et sans chargement N+1 pour l’auteur.
- **Tests à écrire** :
  - `test_avis_repository_une_seule_ligne_par_reservation`
  - `test_avis_repository_liste_et_agrege_les_avis_par_annonce`
  - `test_avis_repository_suppression_cascade_avec_reservation`
- **Critères d’acceptation couverts** : AC-02.1, AC-02.5, AC-03.1 et AC-03.2, au niveau persistance.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_avis.py -k repository
  ```

### Étape 4 — Services métier et schémas

- **Objectif** : appliquer les règles d’éligibilité et définir les contrats typés des avis.
- **Fichiers touchés** :
  - `backend/app/services/avis.py`
  - `backend/app/schemas/avis.py`
  - `backend/app/schemas/reservation.py`
  - `backend/tests/test_avis.py`
- **Changements** :
  - Ajouter `AvisCreate`, `AvisRead` et le schéma de consultation comprenant moyenne, nombre et liste d’avis. Ne pas exposer de données privées de l’auteur.
  - Valider strictement une note entière de 1 à 5 — notamment rejeter booléens et valeurs décimales — et limiter le commentaire à 500 caractères.
  - Ajouter le service de dépôt : réservation inexistante → 404 ; utilisateur autre que l’emprunteur, y compris le propriétaire → 403 ; réservation non terminée ou avis déjà présent → 409 ; dépôt par l’emprunteur d’une réservation terminée → avis associé à cette réservation.
  - Ajouter le service de consultation : vérifier que l’annonce existe, agréger les avis de cette annonce et fournir le nom affiché de l’emprunteur.
  - Calculer la moyenne avec une décimale et représenter explicitement l’absence d’avis (`null`, `0`, liste vide).
- **Tests à écrire** :
  - `test_ac_02_1_deposer_avis_valide_avec_ou_sans_commentaire`
  - `test_ac_02_2_deposer_avis_reservation_inexistante`
  - `test_ac_02_3_deposer_avis_refuse_non_emprunteur_y_compris_proprietaire`
  - `test_ac_02_4_deposer_avis_reservation_non_terminee`
  - `test_ac_02_5_refuser_second_avis_sans_modifier_le_premier`
  - `test_ac_02_6_refuser_utilisateur_non_authentifie_ou_note_invalide`
- **Critères d’acceptation couverts** : AC-02.1 à AC-02.6, au niveau service et validation.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_avis.py -k 'service or schema or ac_02'
  ```

### Étape 5 — Routes API de dépôt et de consultation

- **Objectif** : exposer les opérations métier avec les statuts HTTP et les règles d’authentification attendus.
- **Fichiers touchés** :
  - `backend/app/routers/avis.py`
  - `backend/app/routers/reservations.py`
  - `backend/app/main.py`
  - `backend/tests/test_avis.py`
  - `backend/tests/test_reservations.py`
- **Changements** :
  - Ajouter `POST /reservations/{reservation_id}/avis`, protégé par `CurrentUser`, avec réponse 201.
  - Ajouter `GET /items/{item_id}/avis`, public, avec réponse 200 ; une annonce inexistante reste un 404.
  - Enregistrer les routes dans l’application et convertir les exceptions métier suivant les handlers existants.
  - Vérifier en intégration qu’une clôture autorisée rend la réservation éligible au dépôt d’avis.
- **Tests à écrire** :
  - Tests d’API pour chaque critère AC-02 et AC-03, avec assertions sur les statuts, le contenu de réponse et l’absence de modification en cas de refus.
  - `test_ac_01_1_cloture_permet_deposer_avis` : clôturer puis déposer un avis en tant qu’emprunteur.
  - `test_ac_03_1_consulter_avis_avec_agregat_et_auteur`
  - `test_ac_03_2_consulter_annonce_sans_avis_sans_note_fictive`
  - `test_ac_03_3_consulter_avis_annonce_inexistante`
- **Critères d’acceptation couverts** : AC-01.1, AC-02.1 à AC-02.6 et AC-03.1 à AC-03.3.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_avis.py tests/test_reservations.py -k ac_
  ```

### Étape 6 — Parcours frontend des avis

- **Objectif** : permettre la clôture et le dépôt depuis l’interface et afficher publiquement les avis sur la fiche d’annonce.
- **Fichiers touchés** :
  - `frontend/app/api_client.py`
  - `frontend/app/routers/items.py`
  - `frontend/app/routers/reservations.py`
  - `frontend/app/templates/items/detail.html`
- **Changements** :
  - Ajouter au client API les appels de consultation publique, de dépôt d’avis et de clôture ; transmettre le jeton en paramètre, sans le stocker sur l’instance.
  - Charger les avis dans la route de détail même pour les visiteurs non connectés. L’erreur 404 d’annonce ne doit pas produire une page présentée comme disponible.
  - Afficher la moyenne sur 5 avec une décimale, le nombre d’avis et chaque note, commentaire éventuel et `display_name`. Afficher un état explicite quand il n’y a aucun avis.
  - Pour les utilisateurs connectés, afficher le formulaire de note/commentaire à l’emprunteur d’une réservation terminée sans avis, et l’action de clôture au propriétaire pour une réservation active.
  - Respecter la redirection 303 après POST et présenter les erreurs métier sans afficher un succès en cas de refus.
- **Tests à écrire** :
  - Recette navigateur du dépôt d’avis, des erreurs de validation et de l’affichage public avec/sans avis ; les contrats API correspondants sont couverts à l’étape 5.
- **Critères d’acceptation couverts** : AC-01.1, AC-02.1, AC-03.1 à AC-03.3.
- **Vérification** :
  ```bash
  docker compose run --rm frontend python -m compileall -q app
  ```
  Puis jouer la recette manuelle de la section 6.

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_cloturer_reservation_active_par_proprietaire`; `test_ac_01_1_cloture_permet_deposer_avis` | 1, 5 |
| AC-01.2 | `test_ac_01_2_cloturer_reservation_inexistante` | 1 |
| AC-01.3 | `test_ac_01_3_cloturer_reservation_interdite_autre_proprietaire` | 1 |
| AC-01.4 | `test_ac_01_4_cloturer_reservation_sans_authentification` | 1 |
| AC-01.5 | `test_ac_01_5_refuser_cloture_reservation_annulee_ou_terminee` | 1 |
| AC-02.1 | `test_ac_02_1_deposer_avis_valide_avec_ou_sans_commentaire` | 4, 5 |
| AC-02.2 | `test_ac_02_2_deposer_avis_reservation_inexistante` | 4, 5 |
| AC-02.3 | `test_ac_02_3_deposer_avis_refuse_non_emprunteur_y_compris_proprietaire` | 4, 5 |
| AC-02.4 | `test_ac_02_4_deposer_avis_reservation_non_terminee` | 4, 5 |
| AC-02.5 | `test_ac_02_5_refuser_second_avis_sans_modifier_le_premier` | 2, 3, 4, 5 |
| AC-02.6 | `test_ac_02_6_refuser_utilisateur_non_authentifie_ou_note_invalide` | 2, 4, 5 |
| AC-03.1 | `test_ac_03_1_consulter_avis_avec_agregat_et_auteur` | 3, 5, 6 |
| AC-03.2 | `test_ac_03_2_consulter_annonce_sans_avis_sans_note_fictive` | 3, 5, 6 |
| AC-03.3 | `test_ac_03_3_consulter_avis_annonce_inexistante` | 5, 6 |

## 5. Migration et retour arrière

- La nouvelle migration est réversible : son `downgrade` supprime la table `avis` et ses contraintes. Cette opération détruit les avis existants ; ne pas l’utiliser en production après publication sans sauvegarde et décision explicite sur leur conservation.
- Ne pas modifier la migration initiale. En cas de retour arrière applicatif après livraison, retirer ou désactiver les routes et écrans en conservant la table et les données ; réserver le downgrade aux bases jetables ou à une restauration planifiée.
- La suppression d’une réservation supprime son avis via la clé étrangère en cascade. Les anciennes réservations `terminee` ne sont pas modifiées et restent éligibles à un avis.

## 6. Recette manuelle

1. Avec un compte propriétaire, afficher une annonce contenant une réservation `active` et la clôturer. Vérifier l’état `terminee`; vérifier qu’un autre utilisateur ne voit pas l’action ou ne peut pas la réaliser.
2. Avec le compte emprunteur, ouvrir la réservation terminée, déposer une note entière et un commentaire de moins de 500 caractères. Vérifier le succès, puis vérifier qu’un second dépôt est refusé et que le premier avis reste inchangé.
3. Ouvrir la fiche de l’annonce sans être connecté. Vérifier la moyenne avec une décimale, le nombre d’avis, chaque note, commentaire et nom affiché.
4. Ouvrir une annonce sans avis : vérifier le message d’absence et l’absence de note fictive.
5. Tester une note hors limites, décimale ou commentaire trop long ; vérifier le refus et l’absence de faux message de succès. Ouvrir une URL d’annonce inexistante et vérifier que la page n’est pas présentée comme disponible.
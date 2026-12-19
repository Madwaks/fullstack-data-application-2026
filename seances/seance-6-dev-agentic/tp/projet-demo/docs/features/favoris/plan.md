# Plan d’implémentation — Favoris et alertes de disponibilité

**Fiche** : `fiche.md`  
**Statut** : validé

## 1. Rappel du périmètre

- **User stories couvertes** : US-01 — gérer ses favoris ; US-02 — activer ou désactiver une alerte ; US-03 — recevoir et acquitter une alerte interne.
- **Hors plan** : notifications e-mail/SMS/push, préférences, alertes sur une période, dossiers, partage et recommandations.

## 2. Décisions retenues

- Une annulation ou une clôture **d’une réservation active** déclenche une alerte, même si l’objet reste marqué indisponible ou qu’une autre réservation existe. Le passage manuel de « indisponible » à « disponible » en déclenche également une.
- Une alerte active est consommée au premier événement : elle crée une alerte non lue puis se désactive. L’utilisateur peut la réactiver pour un événement ultérieur.
- Retirer un favori supprime son abonnement et toutes les alertes qui lui sont associées.
- Marquer une alerte déjà lue comme lue à nouveau est idempotent : l’état reste inchangé, sans erreur.
- Tout utilisateur authentifié n’accède qu’à ses propres données ; aucun droit transversal d’administrateur n’est ajouté.
- Choix technique : stocker `alerte_active` sur le favori et créer un enregistrement d’alerte par déclenchement. Les écritures et le déclenchement des alertes restent dans la même transaction métier.
- Routes API proposées : `GET /favoris`, `POST` et `DELETE /items/{item_id}/favoris`, `PUT /items/{item_id}/favoris/alerte`, `GET /alertes`, `PATCH /alertes/{alerte_id}/lue`.

## 3. Étapes

Une étape correspond à un commit cohérent. Les commandes sont à lancer depuis `seances/seance-6-dev-agentic/tp/projet-demo`.

### Étape 1 — Persistance et migration

- **Objectif** : stocker les favoris, l’état d’abonnement et les alertes, avec des contraintes assurant leur intégrité.
- **Fichiers touchés** :
  - `backend/alembic/versions/<revision>_create_favoris_alertes.py` (nouveau)
  - `backend/app/models/favori.py` et `backend/app/models/alerte_disponibilite.py` (nouveaux)
  - `item.py`, `user.py` et `init.py`
  - `backend/tests/test_favoris.py` (nouveau)
- **Changements** :
  - Créer `Favori` avec `user_id`, `item_id` et `alerte_active` ; imposer l’unicité utilisateur/objet avec une contrainte nommée.
  - Créer `AlerteDisponibilite` avec `favori_id`, date de création et état `lue`. La suppression d’un favori supprime ses alertes ; la suppression d’un objet ou utilisateur supprime ses favoris.
  - Nommer explicitement les clés étrangères, contraintes et index. Enregistrer les modèles dans les métadonnées Alembic et ajouter les relations ORM nécessaires.
  - Créer la migration à partir de la tête actuelle `8cdccf97b8ed`, sans modifier les migrations existantes.
- **Tests à écrire** :
  - `test_favori_contrainte_unique_utilisateur_objet` : une paire utilisateur/objet ne peut apparaître qu’une fois.
  - `test_alerte_supprimee_en_cascade_avec_favori` : supprimer le favori supprime ses alertes.
- **Critères d’acceptation couverts** : aucune story complète à cette étape ; elle établit les invariants de persistance utilisés par les étapes suivantes.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_favoris.py -k 'contrainte or cascade'
  docker compose run --rm backend alembic upgrade head
  ```
  Vérifier aussi `downgrade` puis `upgrade head` sur une base jetable, jamais sur une base contenant des données à conserver.

### Étape 2 — Repositories et règles métier

- **Objectif** : implémenter les opérations de favoris et d’alertes dans les repositories et services, en isolant systématiquement les données par utilisateur.
- **Fichiers touchés** :
  - `backend/app/repositories/favori.py`, `backend/app/repositories/alerte_disponibilite.py` (nouveaux)
  - `backend/app/services/favori.py`, `backend/app/services/alerte.py` (nouveaux)
  - `backend/tests/test_favoris.py`
- **Changements** :
  - Le repository des favoris recherche un favori par utilisateur et objet, liste les favoris d’un utilisateur et permet leur création et suppression.
  - Le repository des alertes liste les alertes accessibles via les favoris de l’utilisateur et permet leur acquittement.
  - `FavoriService` refuse un objet inexistant ou appartenant à l’utilisateur, un doublon et la gestion d’un favori absent. Le propriétaire du favori est toujours l’utilisateur reçu depuis l’identité authentifiée.
  - L’activation d’une alerte exige un favori existant ; l’activation ou désactivation modifie uniquement ce favori.
  - `AlerteService` borne toutes les lectures et modifications aux favoris du demandeur. Une alerte déjà lue reste lue sans erreur.
  - Prévoir le traitement explicite des doublons en concurrence : la contrainte d’unicité reste la garantie finale en base, avec conversion ciblée de cette violation en conflit métier.
- **Tests à écrire** :
  - `test_favori_service_refuse_auto_favori_et_doublon`
  - `test_alerte_service_refuse_activation_sans_favori`
  - `test_alerte_service_isole_lecture_et_acquittement_par_utilisateur`
  - `test_alerte_service_acquittement_idempotent`
- **Critères d’acceptation couverts** : règles métier préparatoires pour AC-01.1 à AC-01.5, AC-02.1 à AC-02.4 et AC-03.3 à AC-03.4 ; les contrats observables seront prouvés par les tests API de l’étape 3.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_favoris.py -k 'service or repository'
  ```

### Étape 3 — API des favoris et alertes

- **Objectif** : exposer les parcours de gestion et de consultation, protégés par l’utilisateur courant.
- **Fichiers touchés** :
  - `backend/app/schemas/favori.py`, `backend/app/schemas/alerte.py` (nouveaux)
  - `backend/app/routers/favoris.py`, `backend/app/routers/alertes.py` (nouveaux)
  - `main.py`
  - `backend/tests/test_favoris.py`
- **Changements** :
  - Définir des schémas de lecture pour les favoris (objet résumé, `alerte_active`) et les alertes (objet résumé, date, `lue`). Le schéma d’activation accepte un booléen strict.
  - Ajouter les routes décidées en section 2. Toutes les écritures utilisent `CurrentUser`; aucun identifiant de propriétaire n’est accepté du client.
  - La liste des favoris et celle des alertes ne renvoient que les données du compte courant. Une tentative sur le favori ou l’alerte d’un autre utilisateur ne modifie rien et ne révèle pas ses données.
  - Conserver les erreurs métier explicites : ressource absente, accès interdit, doublon ou état incompatible.
- **Tests à écrire** :
  - `test_ac_01_1_ajouter_favori_objet_autrui`
  - `test_ac_01_2_retirer_favori`
  - `test_ac_01_3_refuser_favoris_anonyme`
  - `test_ac_01_4_refuser_objet_absent_propre_ou_doublon`
  - `test_ac_01_5_isoler_favoris_et_refuser_suppression_autrui`
  - `test_ac_02_1_activer_alerte_sur_favori`
  - `test_ac_02_3_refuser_alerte_sans_favori_objet_absent_ou_propre`
  - `test_ac_02_4_refuser_gestion_alerte_anonyme_ou_autrui`
  - `test_ac_03_3_marquer_alerte_lue_idempotent`
  - `test_ac_03_4_refuser_acces_alerte_anonyme_autrui_ou_absente`
- **Critères d’acceptation couverts** : AC-01.1 à AC-01.5, AC-02.1, AC-02.3 à AC-02.4, AC-03.3 à AC-03.4.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_favoris.py -k 'ac_01 or ac_02 or ac_03_3 or ac_03_4'
  ```

### Étape 4 — Déclenchement à chaque transition retenue

- **Objectif** : générer les alertes dans la transaction des changements métier, une seule fois par activation.
- **Fichiers touchés** :
  - `item.py`
  - `reservation.py` et `passation.py`
  - `item.py`
  - `backend/app/services/alerte.py`
  - `backend/tests/test_favoris.py`
- **Changements** :
  - Ajouter dans `AlerteService` une opération qui sélectionne et verrouille les favoris abonnés d’un objet, crée une alerte non lue et désactive chaque abonnement. L’opération est atomique avec la transition source ; un échec annule les deux.
  - Dans `ReservationService.cancel_reservation`, émettre après une transition réelle `active` → `annulee`. Ne pas émettre si l’état précédent n’était pas `active`, même si le comportement existant permet une autre annulation.
  - Dans `PassationService.validate_restitution`, émettre après la validation correcte du code et la transition `active` → `terminee`. C’est le parcours actuel qui termine effectivement un prêt ; ne pas s’appuyer sur `complete_reservation`, qui exige déjà la validation PIN.
  - Dans `ItemService.update_item`, émettre uniquement lors du passage `disponible=False` à `disponible=True`, après vérification de propriété.
  - Sérialiser les transitions concurrentes sur l’objet et les abonnements concernés afin qu’un même abonnement ne produise pas plusieurs alertes. Respecter l’arbitrage retenu : annulation/clôture d’une réservation active déclenche l’alerte sans recalculer la disponibilité globale.
- **Tests à écrire** :
  - `test_ac_02_2_desactiver_alerte_empeche_notification`
  - `test_ac_03_1_alerter_apres_annulation_reservation_active`
  - `test_ac_03_1_alerter_apres_restitution_validee`
  - `test_ac_03_1_alerter_apres_retour_disponibilite_proprietaire`
  - `test_ac_03_2_une_alerte_par_activation_puis_reactivation`
  - Vérifier aussi qu’une notification déjà créée n’est pas dupliquée lors d’un nouvel appel sans réactivation.
- **Critères d’acceptation couverts** : AC-02.2, AC-03.1 et AC-03.2.
- **Vérification** :
  ```bash
  docker compose run --rm backend pytest tests/test_favoris.py tests/test_reservations.py tests/test_passations.py tests/test_items.py -k 'ac_02_2 or ac_03_1 or ac_03_2'
  ```

### Étape 5 — Parcours frontend

- **Objectif** : permettre de gérer les favoris et alertes dans l’application et de consulter les retours en disponibilité.
- **Fichiers touchés** :
  - `api_client.py`
  - `items.py`, `main.py` et `base.html`
  - `frontend/app/routers/favoris.py`, `frontend/app/routers/alertes.py` (nouveaux)
  - `detail.html`
  - `frontend/app/templates/favoris/list.html`, `frontend/app/templates/alertes/list.html` (nouveaux)
  - `frontend/tests/test_favoris_ui.py` (nouveau)
- **Changements** :
  - Ajouter les appels API typés au client existant, en passant le jeton explicitement.
  - Sur la fiche d’objet, permettre d’ajouter/retirer un favori et afficher le formulaire seulement au compte connecté ; le visiteur est redirigé vers la connexion.
  - Créer « Mes favoris » avec l’état et le contrôle de l’alerte, et « Mes alertes » avec l’indicateur non lu et l’action « marquer comme lue ». Ajouter les liens de navigation pour les comptes connectés.
  - Permettre au propriétaire de remettre un objet indisponible en disponibilité depuis sa fiche. Le formulaire appelle la mise à jour existante ; seul le propriétaire voit cette action.
  - Respecter les redirections après action et afficher les erreurs métier dans les templates sans message de succès en cas de refus.
- **Tests à écrire** :
  - `test_ac_01_1_afficher_ajout_retrait_favori_sur_fiche`
  - `test_ac_01_2_favori_retire_absent_de_la_liste`
  - `test_ac_01_3_visiteur_redirige_vers_connexion`
  - `test_ac_01_5_ne_pas_exposer_favoris_autrui`
  - `test_ac_02_1_afficher_et_modifier_alerte_dans_favoris`
  - `test_ac_02_4_visiteur_redirige_vers_connexion_alerte`
  - `test_ac_03_1_afficher_alerte_non_lue_dans_mes_alertes`
  - `test_ac_03_3_rafraichir_etat_lu_apres_acquittement`
  - `test_ac_03_4_ne_pas_exposer_alerte_autrui`
- **Critères d’acceptation couverts** : AC-01.1 à AC-01.3, AC-01.5, AC-02.1, AC-02.4, AC-03.1, AC-03.3 et AC-03.4.
- **Vérification** :
  ```bash
  docker compose run --rm frontend pytest tests/test_favoris_ui.py
  ```

## 4. Traçabilité critères → tests

| Critère | Test | Étape |
|---|---|---:|
| AC-01.1 | `test_ac_01_1_ajouter_favori_objet_autrui`; `test_ac_01_1_afficher_ajout_retrait_favori_sur_fiche` | 3, 5 |
| AC-01.2 | `test_ac_01_2_retirer_favori`; `test_ac_01_2_favori_retire_absent_de_la_liste` | 3, 5 |
| AC-01.3 | `test_ac_01_3_refuser_favoris_anonyme`; `test_ac_01_3_visiteur_redirige_vers_connexion` | 3, 5 |
| AC-01.4 | `test_ac_01_4_refuser_objet_absent_propre_ou_doublon` | 3 |
| AC-01.5 | `test_ac_01_5_isoler_favoris_et_refuser_suppression_autrui`; `test_ac_01_5_ne_pas_exposer_favoris_autrui` | 3, 5 |
| AC-02.1 | `test_ac_02_1_activer_alerte_sur_favori`; `test_ac_02_1_afficher_et_modifier_alerte_dans_favoris` | 3, 5 |
| AC-02.2 | `test_ac_02_2_desactiver_alerte_empeche_notification` | 4 |
| AC-02.3 | `test_ac_02_3_refuser_alerte_sans_favori_objet_absent_ou_propre` | 3 |
| AC-02.4 | `test_ac_02_4_refuser_gestion_alerte_anonyme_ou_autrui`; `test_ac_02_4_visiteur_redirige_vers_connexion_alerte` | 3, 5 |
| AC-03.1 | `test_ac_03_1_alerter_apres_annulation_reservation_active`; `test_ac_03_1_alerter_apres_restitution_validee`; `test_ac_03_1_alerter_apres_retour_disponibilite_proprietaire`; `test_ac_03_1_afficher_alerte_non_lue_dans_mes_alertes` | 4, 5 |
| AC-03.2 | `test_ac_03_2_une_alerte_par_activation_puis_reactivation` | 4 |
| AC-03.3 | `test_ac_03_3_marquer_alerte_lue_idempotent`; `test_ac_03_3_rafraichir_etat_lu_apres_acquittement` | 3, 5 |
| AC-03.4 | `test_ac_03_4_refuser_acces_alerte_anonyme_autrui_ou_absente`; `test_ac_03_4_ne_pas_exposer_alerte_autrui` | 3, 5 |

## 5. Migration et retour arrière

- La migration est réversible : son `downgrade` supprime les tables des favoris et alertes et leurs contraintes. Aucune donnée existante n’est convertie.
- Après livraison, ces tables contiendront des données utilisateur : ne pas lancer le downgrade en production sans décision explicite et sauvegarde. Un retour arrière applicatif peut retirer les routes et écrans tout en conservant les données.
- Tester `upgrade` et `downgrade` sur une base jetable isolée ; la base de tests actuelle est construite avec `Base.metadata.create_all` et ne suffit pas à vérifier seule les migrations.

## 6. Recette manuelle

1. Connecté comme Bob, ouvrir l’objet d’Alice, l’ajouter aux favoris, puis vérifier sa présence dans « Mes favoris ». Le retirer et vérifier qu’il disparaît.
2. Remettre le favori, activer l’alerte, la désactiver puis déclencher un retour en disponibilité : aucune alerte ne doit apparaître.
3. Réactiver l’alerte. Annuler une réservation active de l’objet et vérifier qu’une alerte non lue apparaît dans « Mes alertes », même si l’objet reste marqué indisponible.
4. Marquer l’alerte comme lue, répéter l’action et vérifier qu’elle reste lue. Réactiver l’alerte, puis valider la restitution d’une autre réservation active : une nouvelle alerte apparaît.
5. Avec le propriétaire, créer ou choisir un objet indisponible et le repasser en disponibilité ; vérifier qu’un abonné actif reçoit une alerte.
6. Avec un visiteur, tenter d’ouvrir les pages favoris/alertes et d’utiliser les actions : il est invité à se connecter. Avec un autre utilisateur connecté, vérifier qu’il ne voit ni ne modifie les favoris et alertes de Bob.

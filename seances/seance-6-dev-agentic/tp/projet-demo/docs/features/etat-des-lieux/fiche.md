# Fiche feature — État des lieux contradictoire et gestion des litiges

**Statut :** Validée  
**Auteurs :** Achveiya  
**Date :** 2026-16-12

## 1. Le problème

Lors d'un prêt de matériel entre étudiants sur GearShare, aucun constat formel de l'état de l'objet n'est enregistré au moment de la remise ni lors de la restitution.

En cas de casse, de rayure ou d'accessoire manquant au retour, le prêteur et l'emprunteur n'ont aucune trace écrite de l'état initial ni de cadre clair pour signaler un problème : soit le prêteur clôture le prêt à contrecœur comme « terminée », soit le conflit reste bloqué hors plateforme.

Ce manque de garde-fou freine la mise en ligne d'objets coûteux ou fragiles (appareils photo, vidéoprojecteurs, outillage, instruments) et expose les emprunteurs à être tenus responsables d'une usure préexistante.

## 2. L'hypothèse et la métrique

Si le prêteur et l'emprunteur disposent d'un état des lieux structuré au départ et au retour d'un prêt, avec la possibilité d'ouvrir un litige documenté en cas de non-conformité, alors les prêteurs auront davantage confiance pour prêter du matériel de valeur et les litiges au retour seront tracés de manière équitable.

**Métriques :**
- Part des réservations actives qui donnent lieu à un état des lieux de départ.
- Part des retours déclarés conformes (menant à `terminee`) vs non conformes (menant à `litige`).
- Taux de réponse de l'emprunteur lorsqu'un litige est ouvert.

## 3. Les utilisateurs concernés

- **Prêteur / propriétaire du matériel :** enregistre l'état des lieux de départ lors de la remise de l'objet, puis l'état des lieux de retour lors de la restitution (en déclarant l'objet conforme ou en ouvrant un litige motivé).
- **Emprunteur :** consulte l'état des lieux de départ enregistré pour son emprunt, et peut déposer une réponse contradictoire unique si le prêteur ouvre un litige au retour.
- **Visiteur / tiers non impliqué :** n'a accès ni aux états des lieux détaillés ni aux échanges de litige d'une réservation privée.

## 4. User stories et critères d'acceptation

### US-01 — Enregistrer l'état des lieux de départ (Check-in)

En tant que prêteur, je veux enregistrer l'état général, les accessoires inclus et mes observations au début d'une réservation active afin de fixer une base de référence avant le prêt.

**AC-01.1 :** Given une réservation au statut active et son propriétaire authentifié, When il soumet un état des lieux de départ avec un état général valide (`neuf`, `bon`, `usure_normale` ou `endommage`), des accessoires inclus et une observation optionnelle, Then l'état des lieux de départ est enregistré et associé à la réservation (HTTP 201).

**AC-01.2 :** Given une réservation inexistante, When un utilisateur tente d'enregistrer un état des lieux de départ, Then la demande est refusée (HTTP 404).

**AC-01.3 :** Given une réservation appartenant à un autre prêteur (y compris l'emprunteur), When l'utilisateur connecté tente d'enregistrer l'état des lieux de départ, Then la demande est refusée (HTTP 403).

**AC-01.4 :** Given une réservation qui n'est pas au statut active (`annulee`, `terminee` ou `litige`), When le prêteur tente d'enregistrer un état des lieux de départ, Then la demande est refusée (HTTP 409).

**AC-01.5 :** Given une réservation ayant déjà un état des lieux de départ, When le prêteur tente d'en enregistrer un second, Then la demande est refusée (HTTP 409) et l'état initial reste inchangé.

**AC-01.6 :** Given un utilisateur non authentifié ou des données invalides (état général hors liste autorisée, observation > 500 caractères), When un état des lieux de départ est soumis, Then la demande est refusée (HTTP 401 ou 422).

### US-02 — Enregistrer l'état des lieux de retour conforme (Check-out)

En tant que prêteur, je veux enregistrer l'état des lieux de retour et confirmer que l'objet est conforme afin de clôturer automatiquement le prêt comme terminé.

**AC-02.1 :** Given une réservation active possédant déjà un état des lieux de départ, When le propriétaire soumet un état des lieux de retour avec `conforme = true`, Then l'état des lieux de retour est enregistré (HTTP 201) et la réservation passe au statut `terminee`.

**AC-02.2 :** Given une réservation active sans état des lieux de départ préalable, When le propriétaire tente de soumettre un état des lieux de retour, Then la demande est refusée (HTTP 409) et la réservation reste active.

**AC-02.3 :** Given une réservation ayant déjà un état des lieux de retour ou un utilisateur non propriétaire / non authentifié, When il tente de soumettre un état des lieux de retour, Then la demande est refusée (HTTP 409, 403 ou 401 selon le cas).

### US-03 — Signaler une non-conformité et ouvrir un litige

En tant que prêteur, je veux signaler une dégradation ou un accessoire manquant lors de l'état des lieux de retour afin de placer la réservation en litige au lieu de la clôturer comme terminée.

**AC-03.1 :** Given une réservation active avec un état des lieux de départ, When le propriétaire soumet un état des lieux de retour avec `conforme = false` et un motif non vide (≤ 500 caractères), Then l'état des lieux de retour est enregistré (HTTP 201), la réservation passe au statut `litige` et aucun avis ne peut être déposé tant que le litige est ouvert.

**AC-03.2 :** Given une soumission d'état des lieux de retour avec `conforme = false` sans motif (vide ou absent), When le propriétaire valide le formulaire, Then la demande est refusée (HTTP 422) et la réservation reste active.

### US-04 — Consulter les états des lieux et répondre à un litige

En tant qu'emprunteur d'une réservation en litige, je veux consulter les états des lieux de départ et de retour et enregistrer une réponse contradictoire unique afin de faire valoir mon point de vue.

**AC-04.1 :** Given une réservation impliquant l'utilisateur connecté (prêteur ou emprunteur), When il consulte le détail des états des lieux de cette réservation, Then il obtient les états de départ et de retour existants ainsi que l'éventuelle réponse au litige (HTTP 200) ; un tiers ou visiteur anonyme reçoit 403 ou 401.

**AC-04.2 :** Given une réservation au statut `litige` et son emprunteur authentifié, When il soumet une réponse au litige (texte non vide ≤ 500 caractères), Then sa réponse est enregistrée (HTTP 201) et associée au constat de retour.

**AC-04.3 :** Given une réservation qui n'est pas au statut `litige` ou un utilisateur autre que l'emprunteur (y compris le prêteur), When il tente de déposer une réponse au litige, Then la demande est refusée (HTTP 409 ou 403).

**AC-04.4 :** Given un litige ayant déjà reçu une réponse de l'emprunteur, When l'emprunteur tente d'en déposer une seconde, Then la demande est refusée (HTTP 409) et la première réponse reste inchangée.

## 5. Hors périmètre

- Téléversement de photos ou pièces jointes sur les états des lieux.
- Arbitrage administratif ou résolution financière automatique des litiges (caution, remboursement).
- Messagerie instantanée multi-tours autour du litige (une seule réponse contradictoire de l'emprunteur dans le MVP).
- Signature électronique par code OTP ou QR code entre les deux téléphones.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| **Base de données (tables, contraintes, migration)** | Créer une table `etats_des_lieux` liée à `reservations` (`ON DELETE CASCADE`) avec contrainte `UNIQUE (reservation_id, type_etape)` (`depart` / `retour`), contrainte `CHECK` sur `etat_general`, colonnes `accessoires`, `observations`, `conforme`, `motif_litige`, `reponse_emprunteur`. Mettre à jour la contrainte `CHECK` de `reservations.statut` pour autoriser `'litige'`. |
| **Modèle métier (règles, où elles sont vérifiées)** | Nouveau modèle `EtatDesLieux`, repository dédié et service `etat_des_lieux.py` gérant la machine à états (`active → depart → retour → terminee` ou `litige`) et l'unicité de la réponse emprunteur. |
| **API (routes, codes de statut)** | Nouvelles routes `GET /reservations/{id}/etats-des-lieux`, `POST /reservations/{id}/etats-des-lieux/depart`, `POST /reservations/{id}/etats-des-lieux/retour` et `POST /reservations/{id}/litige/reponse`. Mise à jour de `ReservationRead` pour exposer le statut `litige`. |
| **Autorisation (qui a le droit de quoi)** | `depart` et `retour` : propriétaire de l'annonce uniquement ; `litige/reponse` : emprunteur de la réservation uniquement ; `GET` : prêteur ou emprunteur uniquement. |
| **Frontend (écrans, formulaires)** | Afficher le bloc « État des lieux & suivi du prêt » sur `items/detail.html` avec les formulaires contextuels selon le rôle et le statut (`depart`, `retour` avec case « Conforme » + motif conditionnel, et formulaire de réponse emprunteur en cas de litige). |
| **Prérequis absents de l'existant** | La contrainte `CHECK` SQL actuelle sur `reservations.statut` n'accepte que `('active', 'annulee', 'terminee')` et doit être étendue à `'litige'`. |

### 6.2. Risques

- **Sécurité :** fuite d'informations privées de réservation si le GET n'est pas strictement restreint au prêteur et à l'emprunteur ; usurpation de rôle si le backend ne vérifie pas `item.owner_id` vs `reservation.borrower_id`.
- **Données existantes :** les réservations déjà `active` sans état des lieux de départ ne doivent pas casser l'application ; la clôture simple existante (`POST /reservations/{id}/terminer`) est conservée pour rétrocompatibilité des tests existants.
- **Performance :** chargement groupé des états des lieux d'une réservation en une seule requête (`selectinload` ou requête filtrée par `reservation_id`), sans requêtes N+1.

### 6.3. Taille estimée

**M** — ajout d'une table et modification d'une contrainte existante sur `reservations`, machine à états à 4 transitions, 4 endpoints REST et formulaires conditionnels côté frontend.

## 7. Options et compromis

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| **Coexistence avec la clôture simple existante (`POST /reservations/{id}/terminer`)** | Conserver la route existante et faire du check-out conforme une voie alternative vers `terminee`. | Remplacer complètement la clôture simple par le check-out obligatoire. | **Option A :** conserve la rétrocompatibilité avec les 66 tests existants de la feature avis. |
| **Qui remplit l'état des lieux de départ ?** | Le propriétaire de l'objet uniquement (comme pour le retour). | L'emprunteur uniquement. | **Option A :** cohérence des responsabilités entre remise et restitution. |
| **Visibilité des états des lieux** | Privée (uniquement prêteur et emprunteur concernés). | Publique sur la fiche annonce. | **Option A :** protège les observations privées et les motifs de litige. |

## 8. MVP et itérations suivantes

- **MVP :**
  - US-01 : état des lieux de départ par le prêteur.
  - US-02 : état des lieux de retour conforme → `terminee`.
  - US-03 : retour non conforme → `litige` avec motif.
  - US-04 : consultation privée et réponse contradictoire unique de l'emprunteur.

- **V2 :** résolution/clôture amiable d'un litige par accord des deux parties (`litige → terminee`), ajout de photos.

- **Plus tard / backlog :** médiation administrateur, calcul d'un score de fiabilité du matériel.

## 9. Questions ouvertes

1. **Conserve-t-on la route existante `POST /reservations/{id}/terminer` en parallèle du check-out conforme ?**  
   Oui (Option A).

2. **Confirme-t-on que seul le propriétaire enregistre les états des lieux de départ et de retour, tandis que seul l'emprunteur peut déposer une réponse en cas de litige ?**  
   Oui (Option A).

3. **Confirme-t-on que la consultation des états des lieux reste strictement privée entre le prêteur et l'emprunteur de la réservation ?**  
   Oui (Option A).
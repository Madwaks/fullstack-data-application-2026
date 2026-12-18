# Fiche feature — Tableau d'entraide « Recherche urgente »

**Statut :** validé
**Auteurs :** Achveiya Appudurai
**Date :** 2026-12-18

## 1. Le problème
- Sur GearShare, lorsqu'un étudiant a un besoin ponctuel et urgent (ex. « perceuse pour demain »), il doit parcourir tout le catalogue en espérant trouver un objet disponible à la bonne date. Si l'objet existe mais n'est pas encore publié par un camarade, ou si aucun titre ne correspond exactement à sa recherche, il ne trouve rien et abandonne la plateforme.
- Signal : les échanges informels entre étudiants se font sur des groupes (WhatsApp/Discord) où quelqu'un demande un outil et attend qu'un propriétaire se manifeste.

## 2. L'hypothèse et la métrique
Si nous ajoutons un tableau d'entraide permettant de publier un besoin ponctuel et de recevoir des propositions de prêt, alors les étudiants ayant un besoin urgent obtiendront plus rapidement une réservation confirmée que via la recherche catalogue seule.
- **Métrique :** taux de demandes urgentes passant au statut `satisfaite` (avec création d'une réservation) sous 24 heures, et nombre moyen de propositions reçues par demande.

## 3. Les utilisateurs concernés
- **Demandeur (futur emprunteur) :** cherche à exprimer un besoin ponctuel (dates, budget max/jour) sans connaître l'offre exacte, puis à comparer les propositions reçues pour en accepter une.
- **Prêteur (propriétaire d'objet) :** consulte les besoins urgents ouverts et propose un de ses objets disponibles et libre sur le créneau demandé.

## 4. User stories et critères d'acceptation

### US-01 — Publier, consulter et annuler une demande urgente
En tant que **demandeur**, je veux publier un besoin ponctuel avec un créneau et un budget max/jour, et pouvoir l'annuler tant qu'il n'est pas satisfait, afin de solliciter rapidement les prêteurs du campus.

- **AC-01.1**
  - Given un utilisateur connecté (Bob)
  - When il publie une demande urgente avec un titre, une description, `date_debut < date_fin` et `budget_max_jour > 0`
  - Then la demande est créée avec le statut `ouverte` (`201 Created`) et apparaît dans la liste des demandes ouvertes.
- **AC-01.2**
  - Given un utilisateur non connecté
  - When il tente de publier, proposer ou accepter sur les routes protégées
  - Then l'API refuse avec `401 Unauthorized`.
- **AC-01.3**
  - Given un utilisateur connecté
  - When il soumet une demande avec `date_fin < date_debut` ou `budget_max_jour <= 0` ou un titre vide
  - Then l'API refuse avec `422 Unprocessable Entity`.
- **AC-01.4**
  - Given une demande urgente `ouverte` créée par Bob
  - When Bob l'annule (`POST /demandes/{id}/annuler`)
  - Then son statut passe à `annulee` (`200 OK`). Si Alice tente de l'annuler, l'API refuse avec `403 Forbidden`.

### US-02 — Proposer un de ses objets disponibles sur une demande urgente
En tant que **prêteur**, je veux proposer un de mes objets disponibles et libre sur le créneau demandé afin d'aider le demandeur.

- **AC-02.1**
  - Given une demande `ouverte` de Bob et un objet d'Alice `disponible=True` sans réservation active chevauchant le créneau
  - When Alice soumet une proposition avec cet objet
  - Then la proposition est créée au statut `en_attente` (`201 Created`).
- **AC-02.2**
  - Given une demande `ouverte` de Bob
  - When Alice tente de proposer un objet appartenant à Bob (ou un tiers)
  - Then l'API refuse avec `403 Forbidden`.
- **AC-02.3**
  - Given une demande `ouverte` de Bob
  - When Bob tente de proposer son propre objet sur sa propre demande
  - Then l'API refuse avec `400 Bad Request` ou `403 Forbidden` (auto-proposition interdite).
- **AC-02.4**
  - Given un objet marqué `disponible=False` ou déjà réservé sur tout ou partie du créneau de la demande
  - When Alice tente de le proposer
  - Then l'API refuse avec `409 Conflict`.
- **AC-02.5**
  - Given une demande déjà `satisfaite` ou `annulee`, ou une demande inexistante
  - When Alice tente de proposer un objet
  - Then l'API refuse avec `409 Conflict` (demande non ouverte) ou `404 Not Found`.
- **AC-02.6**
  - Given une proposition déjà créée par Alice pour l'objet X sur la demande D
  - When Alice tente de proposer à nouveau le même objet X sur la demande D
  - Then l'API refuse avec `409 Conflict` (doublon).

### US-03 — Accepter une proposition avec conversion atomique en réservation
En tant que **demandeur**, je veux accepter une proposition reçue afin qu'une réservation soit créée automatiquement et que les autres offres soient déclinées en une seule opération.

- **AC-03.1**
  - Given une demande `ouverte` de Bob avec deux propositions `en_attente` (P1 d'Alice, P2 d'un autre prêteur)
  - When Bob accepte P1 (`POST /propositions/{id}/accepter`)
  - Then, dans la même transaction : P1 passe à `acceptee`, P2 passe à `declinee`, la demande passe à `satisfaite`, et une `Reservation` `active` est créée (avec génération des codes PIN de passation comme pour une réservation classique).
- **AC-03.2**
  - Given une demande `ouverte` de Bob avec une proposition P1
  - When Alice (qui n'est pas la demandeuse) tente d'accepter P1
  - Then l'API refuse avec `403 Forbidden`.
- **AC-03.3**
  - Given une proposition P1 dont l'objet a été réservé entre-temps sur le même créneau
  - When Bob tente d'accepter P1
  - Then l'API refuse avec `409 Conflict` et aucune donnée n'est modifiée (rollback complet : la demande reste `ouverte`, P1 et P2 restent `en_attente`).
- **AC-03.4**
  - Given une demande déjà `satisfaite` ou `annulee`, ou une proposition inexistante
  - When Bob tente d'accepter une proposition
  - Then l'API refuse avec `409 Conflict` ou `404 Not Found`.

## 5. Hors périmètre
- Notifications push/email en temps réel lorsqu'une proposition arrive.
- Messagerie instantanée entre demandeur et prêteur (un seul champ `message` optionnel à la création de l'offre).
- Publication d'un objet à la volée depuis le formulaire de proposition (le prêteur choisit parmi ses objets déjà existants).
- Tarification dégressive ou négociation du prix (la réservation créée utilise le tarif journalier de l'objet proposé).

## 6. Évaluation technique

### 6.1. Impacts par couche
| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Nouvelles tables `demandes_urgentes` et `propositions_pret` (FK vers `users` et `items`, contrainte unique `(demande_id, item_id)`). Nouvelle migration Alembic réversible. |
| Modèle métier (règles, où elles sont vérifiées) | Nouveau service `DemandeUrgenteService` qui vérifie les droits, les conflits de dates et orchestre la transaction atomique (verrouillage `SELECT ... FOR UPDATE` sur l'item, mise à jour des statuts, création de la réservation via la logique existante). |
| API (routes, codes de statut) | `GET/POST /demandes`, `GET /demandes/{id}`, `POST /demandes/{id}/annuler`, `POST /demandes/{id}/propositions`, `POST /propositions/{id}/accepter`. Codes `200/201/400/401/403/404/409/422`. |
| Autorisation (qui a le droit de quoi) | Création/lecture authentifiées ; annulation et acceptation réservées à `demandeur_id` ; proposition réservée à `item.owner_id != demandeur_id`. |
| Frontend (écrans, formulaires) | Nouvelle page `/demandes` (liste + formulaire de publication), nouvelle page `/demandes/{id}` (détail + formulaire de proposition + bouton Accepter pour le demandeur), lien dans la barre de navigation `base.html`. |
| Prérequis absents de l'existant | Aucun prérequis bloquant : `ReservationService` et les codes PIN de passation existent déjà et seront réutilisés. |

### 6.2. Risques
- **Sécurité :** un prêteur pourrait tenter de proposer l'objet d'un autre ou le demandeur d'accepter une offre qui ne lui appartient pas → vérification stricte des `user_id` côté service.
- **Données existantes :** aucun impact sur les tables existantes (`users`, `items`, `reservations`), uniquement des ajouts.
- **Performance :** risque de course (race condition) si l'objet est réservé en parallèle de l'acceptation d'une proposition → verrouillage pessimiste `get_for_update` sur la ligne `items`.

### 6.3. Taille estimée
**M** — 2 nouvelles tables, un workflow multi-acteurs avec transaction atomique et 2 nouveaux écrans frontend, sans refonte de l'existant.

## 7. Options et compromis
| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Création de la réservation à l'acceptation | Dupliquer la logique d'insertion dans `DemandeUrgenteService` | Réutiliser la création de réservation existante (incluant la génération des codes PIN) | **Option B** — garantit que les réservations issues d'une demande urgente suivent exactement les mêmes règles métier (passation PIN, conflits de dates). |
| Unicité des propositions | Autoriser plusieurs offres d'un même prêteur pour le même objet | Contrainte unique `(demande_id, item_id)` en base | **Option B** — évite le spam et simplifie la lecture côté demandeur. |
| Filtrage par budget | Bloquer strictement un objet dont `prix_jour > budget_max_jour` | Autoriser la proposition et afficher le prix pour laisser le demandeur arbitrer | **Option B (à confirmer par vous)** — plus souple si un prêteur propose un meilleur matériel juste au-dessus du budget. |

## 8. MVP et itérations suivantes
- **MVP :** US-01, US-02, US-03 (cycle complet demande → offres → acceptation atomique en réservation).
- **V2 :** filtres de recherche / tri par date et budget sur `/demandes`, refus unitaire d'une proposition par le demandeur.
- **Plus tard / backlog :** notifications, expiration automatique des demandes dont `date_debut` est dépassée.

## 9. Questions ouvertes
- Souhaite-t-on bloquer un objet dont le prix/jour dépasse `budget_max_jour` ou simplement afficher un avertissement ?
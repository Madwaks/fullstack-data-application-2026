# Fiche feature — Prolongation de prêt négociée

**Statut :** Validée  
**Auteurs :** Achveiya Appudurai
**Date :** 2026-12-16

---

## 1. Le problème

- **Problème rencontré :** Lorsqu'un emprunteur a une réservation en cours (`active`) et qu'un imprévu survient (projet académique qui prend du retard, événement prolongé), il n'a aucun moyen structuré de demander quelques jours supplémentaires sur le même prêt.

  Il est contraint soit de créer une seconde réservation séparée (au risque qu'un tiers réserve entre-temps ou que le prêteur ne comprenne pas qu'il s'agit d'une continuité), soit de conserver l'objet hors cadre sans accord tracé ni recalcul du tarif.

- **Signal observé :** Dans le modèle actuel de GearShare, une réservation possède des dates `date_debut` et `date_fin` figées dès sa création (`POST /reservations`), sans aucun mécanisme de modification négociée ni d'arbitrage de disponibilité sur les jours suivants.

## 2. L'hypothèse et la métrique

Si nous permettons à l'emprunteur d'une réservation active de soumettre une demande de prolongation soumise à vérification automatique de disponibilité et validation du prêteur, alors les emprunteurs formaliseront leurs extensions de prêt sur la plateforme sans générer de conflits de calendrier ni de litiges de retard.

- **Métrique :** Taux de demandes de prolongation traitées (`acceptee` ou `refusee`) sans chevauchement de réservation sur l'objet concerné, et part des prêts prolongés via ce flux plutôt que via une seconde réservation consécutive.

## 3. Les utilisateurs concernés

- **Emprunteur (`reservation.borrower_id`) :** Cherche à conserver un objet déjà en sa possession au-delà de la `date_fin` initiale en justifiant son besoin et en connaissant immédiatement si le créneau supplémentaire est libre.

- **Prêteur (`item.owner_id`) :** Cherche à garder le contrôle total sur la disponibilité de son matériel, à valider ou refuser l'extension en un clic, et à voir la date de fin ainsi que le coût du prêt mis à jour automatiquement en cas d'accord.

- **Visiteur anonyme ou utilisateur tiers :** Ne doit avoir ni accès aux demandes de prolongation d'autrui ni possibilité d'interagir avec le prêt.

## 4. User stories et critères d'acceptation

### US-01 — Demander une prolongation de prêt

En tant qu'emprunteur d'une réservation active, je veux proposer une nouvelle date de fin postérieure à la date de fin actuelle accompagnée d'un motif afin de prolonger mon prêt en cours.

#### Critères d'acceptation

**AC-01.1 — Création d'une demande**

```text
Given un utilisateur authentifié emprunteur d'une réservation au statut "active"
      dont la date_fin est D, et aucune autre réservation active ne chevauche ]D, D+2]

When  il envoie POST /reservations/{reservation_id}/prolongations
      avec {"nouvelle_date_fin": "D+2", "motif": "Soutenance décalée de deux jours"}

Then  la réponse est 201 Created avec une demande au statut "en_attente",
      ancienne_date_fin = D, nouvelle_date_fin = D+2
```

**AC-01.2 — Réservation inexistante**

```text
Given une réservation inexistante (id inconnu)

When  un utilisateur authentifié envoie POST /reservations/{reservation_id}/prolongations

Then  la réponse est 404 Not Found
```

**AC-01.3 — Autorisation de création**

```text
Given un visiteur non authentifié, OU un utilisateur authentifié qui n'est pas
      l'emprunteur de la réservation (y compris le propriétaire de l'objet)

When  il envoie POST /reservations/{reservation_id}/prolongations

Then  la réponse est 401 Unauthorized (anonyme)
      ou 403 Forbidden (non emprunteur)
```

**AC-01.4 — Réservation non active**

```text
Given une réservation dont le statut n'est pas "active"
      (ex. "annulee", "terminee", "litige")

When  l'emprunteur envoie POST /reservations/{reservation_id}/prolongations

Then  la réponse est 409 Conflict et aucune demande n'est créée
```

**AC-01.5 — Validation des données**

```text
Given une réservation active de date_fin D

When  l'emprunteur envoie POST /reservations/{reservation_id}/prolongations
      avec nouvelle_date_fin <= D, ou un motif vide / espaces / > 500 caractères

Then  la réponse est 422 Unprocessable Entity
```

**AC-01.6 — Demande déjà en attente**

```text
Given une réservation active possédant déjà une demande de prolongation
      au statut "en_attente"

When  l'emprunteur envoie une nouvelle requête POST
      /reservations/{reservation_id}/prolongations

Then  la réponse est 409 Conflict
      (une seule demande en attente autorisée par réservation)
```

**AC-01.7 — Chevauchement de dates**

```text
Given une réservation active R1 de date_fin D,
      et une autre réservation active R2 sur le même objet débutant à D+1

When  l'emprunteur de R1 envoie POST /reservations/{reservation_id}/prolongations
      avec nouvelle_date_fin = D+3

Then  la réponse est 409 Conflict en raison du chevauchement de dates
```

### US-02 — Arbitrer une demande de prolongation (Accepter ou Refuser)

En tant que prêteur propriétaire de l'objet, je veux accepter ou refuser une demande de prolongation en attente afin de mettre à jour le calendrier et le tarif du prêt ou de maintenir la date de retour initiale.

#### Critères d'acceptation

**AC-02.1 — Acceptation d'une demande**

```text
Given le propriétaire de l'objet et une demande de prolongation au statut "en_attente"
      (nouvelle_date_fin = D+2) sur une réservation "active"
      sans conflit de dates sur ]D, D+2]

When  il envoie POST /prolongations/{prolongation_id}/accepter

Then  la réponse est 200 OK, la demande passe au statut "acceptee"
      avec traitee_at renseigné, et la réservation voit sa date_fin mise à jour
      à D+2 (avec recalcul de la durée et du coût total)
```

**AC-02.2 — Refus d'une demande**

```text
Given le propriétaire de l'objet et une demande de prolongation au statut
      "en_attente" sur une réservation "active"

When  il envoie POST /prolongations/{prolongation_id}/refuser

Then  la réponse est 200 OK, la demande passe au statut "refusee"
      avec traitee_at renseigné, et reservation.date_fin reste inchangée à D
```

**AC-02.3 — Demande inexistante**

```text
Given un identifiant prolongation_id inexistant

When  un utilisateur authentifié envoie POST
      /prolongations/{prolongation_id}/accepter ou /refuser

Then  la réponse est 404 Not Found
```

**AC-02.4 — Autorisation d'arbitrage**

```text
Given un visiteur anonyme ou un utilisateur authentifié
      qui n'est pas le propriétaire de l'objet (y compris l'emprunteur)

When  il envoie POST /prolongations/{prolongation_id}/accepter ou /refuser

Then  la réponse est 401 Unauthorized (anonyme)
      ou 403 Forbidden (non propriétaire)
```

**AC-02.5 — Demande déjà traitée ou réservation inactive**

```text
Given une demande de prolongation déjà traitée ("acceptee" ou "refusee"),
      OU une réservation qui n'est plus au statut "active"

When  le propriétaire envoie POST /prolongations/{prolongation_id}/accepter
      ou /refuser

Then  la réponse est 409 Conflict
```

**AC-02.6 — Conflit apparu après la demande**

```text
Given une demande "en_attente" jusqu'à D+2 alors qu'une autre réservation active
      a été créée entre-temps sur ]D, D+2]

When  le propriétaire envoie POST /prolongations/{prolongation_id}/accepter

Then  la réponse est 409 Conflict et ni la demande ni la réservation ne sont modifiées
```

### US-03 — Consulter l'historique des demandes de prolongation

En tant que prêteur ou emprunteur impliqué dans une réservation, je veux consulter les demandes de prolongation associées afin de suivre les extensions accordées ou refusées.

#### Critères d'acceptation

**AC-03.1 — Consultation autorisée**

```text
Given le propriétaire de l'objet ou l'emprunteur de la réservation

When  il envoie GET /reservations/{reservation_id}/prolongations

Then  la réponse est 200 OK avec la liste des demandes
      triées par date de création croissante
```

**AC-03.2 — Consultation non autorisée**

```text
Given un visiteur anonyme, un utilisateur tiers non impliqué,
      ou une réservation inexistante

When  il envoie GET /reservations/{reservation_id}/prolongations

Then  la réponse est 401 Unauthorized (anonyme),
      403 Forbidden (tiers) ou 404 Not Found (inexistante)
```

## 5. Hors périmètre

Ce que cette version ne fait pas, volontairement :

- **Contre-proposition de date par le prêteur :** Le prêteur accepte ou refuse la date proposée par l'emprunteur ; il ne propose pas une date intermédiaire dans cette V1.
- **Raccourcissement d'une réservation :** Seules les extensions (`nouvelle_date_fin > date_fin`) sont autorisées.
- **Notification par e-mail ou temps réel :** Le suivi se fait directement dans l'interface web sur la fiche de l'objet.
- **Paiement en ligne / encaissement automatique :** Le nouveau montant total est calculé et affiché, mais aucun flux bancaire n'est intégré.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| **Base de données (tables, contraintes, migration)** | Nouvelle table `prolongations_pret` (`id`, `reservation_id` FK ON DELETE CASCADE, `ancienne_date_fin`, `nouvelle_date_fin`, `motif`, `statut`, `created_at`, `traitee_at`), contraintes CHECK (`nouvelle_date_fin > ancienne_date_fin`, `statut IN ('en_attente', 'acceptee', 'refusee')`, motif non vide) et index unique partiel PostgreSQL sur `reservation_id` où `statut = 'en_attente'`. |
| **Modèle métier (règles, où elles sont vérifiées)** | Modèle ORM `ProlongationPret` + service métier `ProlongationService` vérifiant le statut `active`, les permissions, l'absence de demande concurrente en attente et l'absence de chevauchement de dates sur l'objet sous verrou transactionnel (`FOR UPDATE`). |
| **API (routes, codes de statut)** | Ajout de 4 routes REST : `POST /reservations/{reservation_id}/prolongations` (201), `GET /reservations/{reservation_id}/prolongations` (200), `POST /prolongations/{prolongation_id}/accepter` (200), `POST /prolongations/{prolongation_id}/refuser` (200), avec gestion standardisée des codes 401, 403, 404, 409, 422. |
| **Autorisation (qui a le droit de quoi)** | Authentification requise (`CurrentUser`) sur tous les endpoints. Création réservée à `reservation.borrower_id` ; arbitrage (accepter / refuser) réservé à `item.owner_id` ; consultation réservée aux deux parties. |
| **Frontend (écrans, formulaires)** | Ajout d'un bloc conditionnel « Prolongation de prêt » dans `items/detail.html` (formulaire de demande côté emprunteur si réservation active sans demande en attente ; boutons Accepter/Refuser côté prêteur ; historique des demandes visible uniquement des deux parties). |
| **Prérequis absents de l'existant** | Aucun prérequis bloquant : le modèle `Reservation` dispose déjà de `date_debut`, `date_fin`, `statut` et de la relation vers `Item` (`tarif_jour`, `owner_id`). |

### 6.2. Risques

- **Sécurité :** Usurpation d'identité lors de la demande (un tiers ou le prêteur demandant une prolongation à la place de l'emprunteur) ou lors de l'arbitrage (l'emprunteur acceptant sa propre demande). Mitigé par vérification stricte de `current_user.id` dans le service et tests API systématiques (AC-01.3, AC-02.4).

- **Données existantes :** Une acceptation de prolongation ne doit pas corrompre l'historique des dates ni permettre deux réservations actives qui se chevauchent. Mitigé par la conservation de `ancienne_date_fin` dans `prolongations_pret` et le verrouillage `FOR UPDATE` lors de l'acceptation.

- **Performance :** Requête de détection de chevauchement sur les réservations d'un même objet (`item_id`, `statut = 'active'`). Impact négligeable grâce à l'index sur `item_id` et la portée limitée aux réservations actives d'un seul objet.

### 6.3. Taille estimée

**M (Medium)** — Nécessite :

- Une nouvelle table avec migration Alembic et contrainte d'unicité partielle.
- Une machine à états à 3 statuts (`en_attente`, `acceptee`, `refusee`).
- Une vérification atomique de non-chevauchement de dates sous verrou `FOR UPDATE`.
- 4 endpoints REST.
- Une section UI conditionnelle dans `items/detail.html`.
- Une suite complète de tests unitaires et d'intégration.

## 7. Options et compromis

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| **Politique en cas de conflit de dates dès la demande** | Refuser immédiatement (`409 Conflict`) si une autre réservation active chevauche déjà `[date_fin, nouvelle_date_fin]`. | Autoriser la création de la demande en attente et ne bloquer qu'au moment de l'acceptation par le prêteur. | **Option A retenue** (complétée par une revérification au moment de l'acceptation) : évite de solliciter inutilement le prêteur pour un créneau déjà pris tout en protégeant contre une réservation concurrente survenue pendant l'attente. |
| **Nombre de demandes simultanées par réservation** | Autoriser plusieurs demandes `en_attente` en parallèle avec des dates différentes. | Limiter à une seule demande `en_attente` à la fois par réservation (tout en autorisant une nouvelle demande après refus ou acceptation). | **Option B retenue** : simplifie l'arbitrage pour le prêteur et évite toute ambiguïté sur la date cible, garanti au niveau PostgreSQL par un index unique partiel. |
| **Stockage de la date initiale avant extension** | Écraser simplement `reservation.date_fin` sans conserver l'historique. | Enregistrer `ancienne_date_fin` et `nouvelle_date_fin` dans chaque ligne de `prolongations_pret`. | **Option B retenue** : garantit une traçabilité complète des prolongations successives sans altérer le schéma de la table `reservations`. |

## 8. MVP et itérations suivantes

### MVP

- US-01 : Demande de prolongation par l'emprunteur avec contrôle de chevauchement.
- US-02 : Acceptation/refus atomique par le prêteur avec mise à jour de `date_fin` et du coût total.
- US-03 : Consultation de l'historique par les deux parties.
- Intégration frontend dans `items/detail.html`.

### V2

- Permettre au prêteur de proposer une date alternative (contre-proposition).
- Ajouter une limite maximale de jours de prolongation configurée par annonce.

### Plus tard / backlog

- Expiration automatique des demandes `en_attente` non traitées avant la `date_fin` initiale.
- Notifications par e-mail.

## 9. Questions ouvertes

Faut-il afficher le détail du calcul tarifaire avant/après prolongation (ancien_total → nouveau_total basé sur `(date_fin - date_debut).days * item.tarif_jour`) directement dans le schéma de réponse `ProlongationRead` pour faciliter l'affichage frontend ?

**Recommandation :** Oui, en propriété calculée dans le schéma de réponse afin d'éviter toute migration supplémentaire sur `reservations`.

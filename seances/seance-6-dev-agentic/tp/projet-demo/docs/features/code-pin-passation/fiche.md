# Fiche feature — Passation par code PIN éphémère

**Statut :** validée  
**Auteurs :** Achveiya Appudurai, Dina Hamadeh  
**Date :** 2026-12-17

---

## 1. Le problème

- **Problème rencontré :** Lors d'une remise en main propre ou d'une restitution, aucune preuve physique ne confirme que les deux parties étaient bien présentes. Un prêteur pourrait déclarer un objet restitué (ou non restitué) de façon unilatérale, et un emprunteur pourrait contester la date réelle de prise en charge.
- **Signal observé :** Dans le flux actuel de GearShare, la clôture d'une réservation (`complete_reservation`) repose sur un simple clic du prêteur, sans validation mutuelle ni secret partagé lors de la passation.

## 2. L'hypothèse et la métrique

Si nous imposons l'échange de deux codes PIN à 6 chiffres distincts (un code de retrait visible uniquement par l'emprunteur, un code de restitution visible uniquement par le prêteur) avec limitation à 3 tentatives, alors chaque passation physique sera mutuellement prouvée et les déclarations unilatérales seront éliminées.

- **Métrique :** Part des réservations démarrées (`active`) et clôturées (`terminee`) par validation de code PIN sans blocage ni contestation, et nombre de verrouillages anti-brute-force déclenchés.

## 3. Les utilisateurs concernés

- **Emprunteur (`reservation.borrower_id`) :** Consulte son code de **retrait** secret pour le communiquer au prêteur au départ, et saisit le code de **restitution** donné par le prêteur au retour.
- **Prêteur (`item.owner_id`) :** Saisit le code de **retrait** donné par l'emprunteur au départ pour démarrer le prêt, et consulte son code de **restitution** secret pour le communiquer à l'emprunteur au retour.
- **Visiteur anonyme ou utilisateur tiers :** Aucun accès aux codes ni aux endpoints de validation.

## 4. User stories et critères d'acceptation

### US-01 — Consulter son propre code PIN (Confidentialité stricte)

En tant qu'emprunteur ou prêteur d'une réservation, je veux consulter uniquement le code qui m'appartient afin de le communiquer en main propre à l'autre partie au moment du rendez-vous.

```text
AC-01.1  Given un emprunteur authentifié d'une réservation confirmée ou active
         When  il envoie GET /reservations/{reservation_id}/passation
         Then  la réponse est 200 OK avec son code_retrait (6 chiffres), mais code_restitution est strictement absent ou null

AC-01.2  Given un prêteur authentifié propriétaire de l'objet d'une réservation confirmée ou active
         When  il envoie GET /reservations/{reservation_id}/passation
         Then  la réponse est 200 OK avec son code_restitution (6 chiffres), mais code_retrait est strictement absent ou null

AC-01.3  Given un visiteur non authentifié, un tiers non impliqué, ou une réservation inexistante
         When  il envoie GET /reservations/{reservation_id}/passation
         Then  la réponse est 401 Unauthorized (anonyme), 403 Forbidden (tiers) ou 404 Not Found (inexistante)
```

### US-02 — Valider le retrait physique (Prêteur)

En tant que prêteur, je veux saisir le code de retrait fourni par l'emprunteur afin de prouver la remise de l'objet et passer la réservation au statut `active`.

```rust
AC-02.1  Given une réservation avec passation de retrait non verrouillée et non validée
         When  le prêteur envoie POST /reservations/{reservation_id}/passation/retrait avec le code_retrait exact
         Then  la réponse est 200 OK, retrait_valide_at est renseigné et la réservation passe au statut "active"

AC-02.2  Given un utilisateur non authentifié ou qui n'est pas le propriétaire de l'objet (y compris l'emprunteur)
         When  il envoie POST /reservations/{reservation_id}/passation/retrait
         Then  la réponse est 401 Unauthorized (anonyme) ou 403 Forbidden (non prêteur)

AC-02.3  Given un code de retrait erroné
         When  le prêteur envoie POST /reservations/{reservation_id}/passation/retrait
         Then  la réponse est 400 Bad Request ou 422 Unprocessable Entity, et le compteur d'échecs est incrémenté (1 ou 2)

AC-02.4  Given 3 tentatives erronées consécutives sur le code de retrait
         When  le prêteur soumet une 3e tentative erronée (ou une tentative ultérieure alors que le code est verrouillé)
         Then  la réponse est 423 Locked (ou 409 Conflict) et le retrait est verrouillé même si le bon code est ensuite soumis
```

### US-03 — Valider la restitution physique (Emprunteur)

En tant qu'emprunteur, je veux saisir le code de restitution fourni par le prêteur afin de prouver le retour de l'objet et clôturer la réservation (`terminee`).

```rust
AC-03.1  Given une réservation au statut "active" avec passation de restitution non verrouillée
         When  l'emprunteur envoie POST /reservations/{reservation_id}/passation/restitution avec le code_restitution exact
         Then  la réponse est 200 OK, restitution_valide_at est renseigné et la réservation passe au statut "terminee"

AC-03.2  Given un utilisateur non authentifié ou qui n'est pas l'emprunteur de la réservation (y compris le prêteur)
         When  il envoie POST /reservations/{reservation_id}/passation/restitution
         Then  la réponse est 401 Unauthorized (anonyme) ou 403 Forbidden (non emprunteur)

AC-03.3  Given une réservation qui n'est pas au statut "active"
         When  l'emprunteur envoie POST /reservations/{reservation_id}/passation/restitution
         Then  la réponse est 409 Conflict

AC-03.4  Given 3 tentatives erronées consécutives sur le code de restitution
         When  l'emprunteur soumet une nouvelle tentative
         Then  la réponse est 423 Locked (ou 409 Conflict) et la restitution reste verrouillée
```

## 5. Hors périmètre

- Envoi automatique des codes par SMS ou e-mail.
- Déblocage / régénération des codes verrouillés par un administrateur (V2).
- Historique des tentatives erronées avec adresse IP.

## 6. Évaluation technique

### 6.1. Impacts par couche

| **Couche** | **Impact** |
|---|---|
| **Base de données** | Nouvelle table `passations_pin` (1-1 avec `reservations`, FK unique `ON DELETE CASCADE`) contenant les deux codes distincts à 6 chiffres (`CHECK (code_retrait <> code_restitution)`), les compteurs d'échecs (`tentatives_retrait`, `tentatives_restitution` bornés à `0..3`), et les horodatages `retrait_valide_at` / `restitution_valide_at`. |
| **Modèle métier** | Génération cryptographiquement sûre (`secrets.randbelow`) de deux codes distincts à la création de la réservation. Comparaison en temps constant (`secrets.compare_digest`). Verrouillage transactionnel `FOR UPDATE` lors de la validation et de l'incrémentation du compteur. |
| **API** | 3 routes REST : `GET /reservations/{id}/passation`, `POST /reservations/{id}/passation/retrait`, `POST /reservations/{id}/passation/restitution`. Masquage strict dans les schémas Pydantic selon le rôle de l'appelant. |
| **Autorisation** | `CurrentUser` requis partout. `code_retrait` exposé uniquement à `borrower_id` ; `code_restitution` exposé uniquement à `owner_id`. Validation retrait réservée à `owner_id` ; validation restitution réservée à `borrower_id`. |
| **Frontend** | Section conditionnelle « Passation par code PIN » dans `items/detail.html` affichant à chacun **son** code et le formulaire de saisie du code de l'autre partie, avec indicateur des tentatives restantes / verrouillage. |
| **Prérequis absents** | Vérifier si le statut `confirmee` existe déjà sur `reservations` ou s'il faut l'ajouter au `CHECK` SQL existant (sinon conserver le modèle existant et déclencher la validation dès `active`). |

### 6.2. Risques

- **Sécurité :** Fuite du code adverse dans la réponse JSON ou dans le HTML Jinja2. Mitigé par des schémas Pydantic filtrés côté service et tests explicites d'absence du champ adverse. Force brute mitigée par verrouillage strict après 3 échecs (`secrets.compare_digest`).
- **Données existantes :** Les réservations créées avant la migration n'auront pas de ligne dans `passations_pin` ; gérer proprement leur affichage sans erreur `500`.
- **Performance :** Requête par clé étrangère unique `reservation_id` — coût négligeable.

### 6.3. Taille estimée

**M (Medium)** — Nouvelle table 1-1 avec contraintes, génération cryptographique, masquage Pydantic dépendant du rôle, 3 endpoints REST, section UI dédiée et suite de tests de sécurité et anti-brute-force.

## 7. Options et compromis

| **Question** | **Option A** | **Option B** | **Décision et raison** |
|---|---|---|---|
| **Stockage des codes PIN** | Stockage en clair chiffré / texte (nécessaire pour réafficher son code à l'utilisateur). | Stockage haché (impossible de réafficher le code après la création). | **Option A retenue** : l'utilisateur doit pouvoir retrouver son code sur la fiche de l'objet jusqu'au rendez-vous ; la confidentialité est garantie par l'API et le masquage par rôle. |
| **Statut de retour en cas de 3 échecs** | `423 Locked` dédié au verrouillage anti-brute-force. | `409 Conflict` générique. | **Option A retenue** : distingue clairement un verrouillage de sécurité d'un simple conflit d'état. |

## 8. MVP et itérations suivantes

- **MVP :** US-01 (consultation masquée), US-02 (retrait validé par prêteur), US-03 (restitution validée par emprunteur), protection anti-brute-force 3 tentatives, intégration `items/detail.html`.
- **V2 :** Régénération des codes en cas de verrouillage avec double confirmation des parties.
- **Plus tard / backlog :** Expiration automatique des codes passée la date de fin.

## 9. Questions ouvertes

- Souhaitez-vous que les nouvelles réservations démarrent au statut `confirmee` (avec passage à `active` via le code de retrait), ou garder la création directe en `active` ?


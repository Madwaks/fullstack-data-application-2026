# Plan de tests — Détection de chevauchement (`reservations`)

## Décision de conception : réservations jointives

Deux réservations **jointives** (l'une se termine le jour où l'autre commence, par exemple `[10/12 ; 15/12[` et `[15/12 ; 18/12[`) **ne sont pas en conflit** (`201 Created`).
En location de matériel à la journée, la restitution le matin/midi du jour `J` permet une nouvelle mise à disposition le jour `J`.

La condition SQL retenue dans `ReservationRepository.has_overlap` est donc l'intersection stricte de deux intervalles ouverts à droite :
`Reservation.date_debut < date_fin` **ET** `Reservation.date_fin > date_debut` (avec `Reservation.statut == "active"`).

---

## Cas de figure testés

Créneau existant de référence (statut `active`) : **du `2026-12-10` au `2026-12-15`**.

| # | Cas de figure | Créneau demandé | Code attendu | Résultat obtenu |
|---|---|---|---|---|
| 1 | **Avant** (aucun contact) | `2026-12-01` $\rightarrow$ `2026-12-05` | `201 Created` | `201 Created` (OK) |
| 2 | **Après** (aucun contact) | `2026-12-20` $\rightarrow$ `2026-12-25` | `201 Created` | `201 Created` (OK) |
| 3 | **Chevauchement partiel au début** | `2026-12-08` $\rightarrow$ `2026-12-12` | `409 Conflict` | `409 Conflict` (OK) |
| 4 | **Chevauchement partiel à la fin** | `2026-12-13` $\rightarrow$ `2026-12-18` | `409 Conflict` | `409 Conflict` (OK) |
| 5 | **Englobant** (couvre tout le créneau existant) | `2026-12-08` $\rightarrow$ `2026-12-18` | `409 Conflict` | `409 Conflict` (OK) |
| 6 | **Jointif** (début = fin de l'existant) | `2026-12-15` $\rightarrow$ `2026-12-18` | `201 Created` | `201 Created` (OK) |


# Relecture architecturale — Verticale `reservations` (Étape 7.4)

| Point de contrôle | OK / KO | Ce que j'ai corrigé |
|---|---|---|
| Aucun SQL ni requête SQLAlchemy dans le router | **OK** | Vérifié : `routers/reservations.py` ne contient aucun import SQLAlchemy (`select`, `Session`) et délègue uniquement à `ReservationService(db)`. |
| Aucune HTTPException dans le service (uniquement les exceptions métier) | **OK** | Vérifié : `services/reservation.py` lève uniquement `NotFoundError`, `ForbiddenError` et `ConflictError`, traduites en codes HTTP (`404`, `403`, `409`) dans `main.py`. |
| Aucun commit() dans le repository | **OK** | Vérifié : `repositories/reservation.py` utilise uniquement `db.add()` et `db.flush()` ; la transaction est validée une seule fois dans `get_db`. |
| response_model sur les 4 routes | **OK** | Ajouté et vérifié `response_model=ReservationRead` (et `list[ReservationRead]` sur `GET /reservations`) sur toutes les routes, y compris `PATCH /reservations/{id}`. |
| Schéma de lecture construit depuis l'objet SQLAlchemy, sans champ interne | **OK** | Retiré `created_at` (absent du modèle `Reservation`) de `ReservationRead` pour aligner strictement le schéma Pydantic (`from_attributes=True`) sur les colonnes exposées. |
| La requête de chevauchement couvre les cinq cas, y compris l'englobant | **OK** | Vérifié : condition `Reservation.date_debut < date_fin` et `Reservation.date_fin > date_debut` (statut `active`), validée sur les 5 cas + le cas jointif dans `docs/cas-tests-chevauchement.md`. |
| Pas de f-string dans une requête SQL | **OK** | Vérifié : toutes les requêtes passent par le constructeur ORM SQLAlchemy 2.0 (`select()`, `where()`), entièrement paramétrées. |
| Pas de N+1 sur GET /reservations (si la relation item est chargée) | **OK** | Vérifié : `ReservationRead` lit directement les colonnes `item_id` et `borrower_id` de la table `reservations` sans déclencher de requêtes lazy-loading supplémentaires. |
| Migration relue, downgrade() testé | **OK** | Relu le script généré dans `alembic/versions/`, exécuté `alembic downgrade base` puis `alembic upgrade head` pour confirmer la réversibilité. |
| Aucune dépendance ajoutée sans justification | **OK** | Vérifié : seuls `sqlalchemy`, `alembic` et `psycopg[binary]` ont été ajoutés dans `requirements.txt` pour la migration SQLite $\rightarrow$ PostgreSQL. |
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
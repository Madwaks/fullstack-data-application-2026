# Cas de chevauchement

Intervalles semi-ouverts `[date_debut, date_fin)` : le jour de fin n'est pas occupé. Deux réservations jointives sont donc autorisées, conformément à la convention daterange de séance 3. Conflit si `existant.date_debut < fin_demandée AND existant.date_fin > début_demandé`, uniquement pour statut active et même item.

Réservation active de référence : **10 au 20 décembre 2026**. Chaque cas accepté a été annulé avant le suivant pour conserver la même référence. Résultats obtenus sur l'API HTTP réelle avec PostgreSQL :

| Cas | Créneau demandé | Attendu | Obtenu |
|---|---|---|---|
| Avant | 01–05 décembre | 201 | 201 |
| Après | 25–28 décembre | 201 | 201 |
| Chevauchement au début | 08–12 décembre | 409 | 409 |
| Chevauchement à la fin | 18–22 décembre | 409 | 409 |
| Englobe entièrement | 08–22 décembre | 409 | 409 |
| Jointif en fin | 20–22 décembre | 201 | 201 |
| Jointif au début | 08–10 décembre | 201 | 201 |
| Entièrement contenu | 12–15 décembre | 409 | 409 |
| Identique | 10–20 décembre | 409 | 409 |

Les neuf cas sont aussi automatisés dans `backend/tests/test_reservations.py` avec `pytest.mark.parametrize`, sur une référence 1–5 septembre 2026 et une base de test isolée.

Autres vérifications : objet absent 404 ; objet indisponible 409 ; dates égales/inversées ou invalides 422 ; annulation PATCH 200 puis 409 au second essai ; après annulation le même créneau redevient réservable. Le frontend affiche un conflit 409 dans le formulaire et conserve les dates ; l'annulation répétée affiche le message « déjà annulée » après redirection 303.

Concurrence : deux POST identiques en parallèle sur un même objet ont retourné `[201, 409]`. Le service verrouille la ligne de l'objet pendant la vérification et l'insertion, jusqu'au commit de la requête.

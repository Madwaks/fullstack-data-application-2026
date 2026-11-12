# Review des couches reservations

Relecture technique effectuée dans cette session. Cette grille ne prétend pas constituer une revue par un autre binôme ni une relecture le lendemain.

| Point de contrôle | Résultat | Vérification / correction |
|---|---|---|
| Aucun SQL ni requête SQLAlchemy dans le router | OK | Routes limitées aux paramètres, schémas, service et réponse. |
| Aucune HTTPException dans le service | OK | Uniquement NotFound et Conflict ; traduction globale dans main.py. |
| Aucun commit dans le repository | OK | Flush autorisé ; commit/rollback dans get_db. |
| response_model sur les quatre routes | OK | POST collection, GET collection, GET détail, PATCH détail ; ancien POST annuler conservé comme alias déprécié. |
| Schéma lu depuis SQLAlchemy, sans champ interne | OK | from_attributes ; statut, dates, id, item_id, borrower_id ; aucune relation complète exposée. |
| Requête couvre les cinq relations, y compris englobant | OK | Deux comparaisons strictes ; neuf cas exécutés, y compris jointifs, contenu et identique. |
| Pas de f-string dans une requête SQL | OK | Expressions SQLAlchemy et paramètres liés ; f-strings réservées aux messages et URLs. |
| Pas de N+1 dans GET reservations | OK | Schéma scalaire sans relation item/borrower ; une seule requête de liste. |
| Migration relue et downgrade testé | OK | Upgrade, downgrade base, upgrade exécutés sur PostgreSQL ; renommage aller-retour également vérifié. |
| Dépendances justifiées | OK | SQLAlchemy ORM, psycopg PostgreSQL, Alembic migrations, pydantic-settings configuration ; dépendances TP1 conservées. |

Corrections principales : remplacement des dictionnaires par les repositories, vérification de l'existence/disponibilité dans le service, vérification de l'emprunteur, détection du chevauchement dans le repository, verrou de ligne pour les créations concurrentes et les annulations, pagination après filtrage avec ordre stable. Les requêtes utilisateur sont regroupées dans UserRepository.

Le frontend ne contient ni SQLAlchemy, ni JavaScript, ni filtre safe ; httpx reste exclusivement dans api_client.py et l'URL de backend provient de l'environnement. Les fixtures utilisent une base explicitement nommée *_test et refusent une base sans ce suffixe.

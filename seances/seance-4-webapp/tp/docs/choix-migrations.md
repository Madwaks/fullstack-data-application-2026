# Choix des migrations au démarrage

## Réponses aux quatre questions

1. **Deuxième lancement.** Alembic lit `alembic_version` ; si la base est à jour, `upgrade head` ne rejoue aucune migration. Les données restent présentes. Un `restart` de tous les services a été vérifié avec un objet et ses réservations en base.
2. **Échec.** Le script utilise `set -eu` : une migration échouée arrête le conteneur backend avec un code non nul. L'erreur apparaît dans ses logs et `docker compose ps -a` indique l'arrêt. `exec uvicorn` n'est pas atteint. Au premier lancement, le frontend attend aussi le healthcheck du backend et ne démarre donc pas sur une migration ratée.
3. **Trois instances en production.** Trois entrypoints pourraient tenter la même migration simultanément ; ce mécanisme seul ne coordonne pas les migrations. Il faudrait une tâche unique de migration avant le déploiement, ou un verrou PostgreSQL. Ce scénario n'a pas été testé localement et le Compose fourni vise le développement avec un seul backend.
4. **Reload.** Les migrations s'exécutent une fois avant le processus Uvicorn superviseur. Les rechargements Python ne relancent pas le script ; après un changement de modèle, il faut générer une migration et redémarrer le conteneur pour l'appliquer.

## Décision

Option 1, `backend/entrypoint.sh` : elle conserve trois services et garantit que l'API démarre après `alembic upgrade head`. Le script termine avec `exec "$@"` pour transmettre correctement les signaux. Le Dockerfile normalise les fins de ligne Windows du script avant de le rendre exécutable.

La base dispose d'un healthcheck `pg_isready`, le backend attend `service_healthy`, puis le frontend attend le healthcheck HTTP du backend. PostgreSQL utilise un volume nommé. Seul le backend charge `.env` ; le frontend reçoit uniquement `API_BASE_URL`.

## Vérification

Un projet Compose isolé, `seance4verify`, a été créé avec un volume vide : un unique `docker compose -p seance4verify up --build -d` a créé la base, appliqué la révision `08f63883bba8`, créé l'identité de démonstration, puis lancé l'API et le frontend. Aucun SQL manuel n'a été nécessaire pour rendre le parcours utilisable. Les données ont survécu au redémarrage. Le volume de l'application habituelle n'a pas été supprimé pour cet essai.

Depuis `seances/seance-4-webapp/tp`, le démarrage normal reste : copier `.env.example` en `.env`, puis exécuter `docker compose up --build -d`.

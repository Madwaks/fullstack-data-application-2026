# Choix d'architecture — Migrations Alembic au démarrage (Étape 6.2)

## Réponses aux quatre questions de conception

1. **Pourquoi ne pas utiliser `Base.metadata.create_all(engine)` en production ?**
   `create_all()` crée uniquement les tables inexistantes et ignore toute modification ultérieure (ajout, suppression ou renommage de colonne, changement de type ou de contrainte). Il ne conserve aucun historique versionné des évolutions du schéma et ne permet pas de revenir en arrière (`downgrade`). Alembic gère un graphe de révisions traçable (`alembic_version`) et des scripts réversibles (`upgrade` / `downgrade`).

2. **Comment garantir que PostgreSQL est prêt avant de lancer les migrations ?**
   Dans `docker-compose.yml`, le service `db` déclare un `healthcheck` basé sur `pg_isready -U gearshare -d gearshare` et le service `backend` déclare `depends_on: db: condition: service_healthy`. Docker Compose attend ainsi que PostgreSQL accepte effectivement les connexions avant de démarrer le conteneur `backend`.

3. **Que se passe-t-il si deux conteneurs `backend` démarrent simultanément (scale > 1) ?**
   Si plusieurs réplicas exécutent `alembic upgrade head` en parallèle au démarrage, une condition de course (*race condition*) peut survenir sur la table `alembic_version` ou sur les instructions DDL (`CREATE TABLE`), provoquant l'échec de l'un des conteneurs. En environnement multi-réplicas, un verrou explicite (ex. *PostgreSQL advisory lock*) ou un job dédié doit sérialiser la migration.

4. **Quelle est la différence entre exécuter `alembic upgrade head` dans l'entrypoint du backend vs dans un service Docker dédié (`migrate`) ?**
   - **Dans l'entrypoint / commande de démarrage du `backend`** : simple, autonome sur un mono-conteneur, garantit que l'API ne démarre jamais sans schéma à jour (`alembic upgrade head && uvicorn ...`).
   - **Dans un service dédié (`migrate` avec `restart: "no"` et `condition: service_completed_successfully`)** : découple l'exécution des migrations du cycle de vie de l'API (utile en production multi-réplicas), au prix d'un service supplémentaire dans `docker-compose.yml`.

---

## Choix retenu et justification

* **Option retenue :** Exécution de `alembic upgrade head` directement au démarrage du conteneur **`backend`** (après validation du `healthcheck` `service_healthy` sur `db`).
* **Justification :** Le projet fonctionne avec une instance unique du service `backend`. Enchaîner `alembic upgrade head` puis `uvicorn app.main:app` garantit qu'un simple `docker compose up` depuis un clone propre applique automatiquement toutes les migrations avant d'ouvrir le port `8000`, tout en évitant d'alourdir `docker-compose.yml` avec un conteneur éphémère supplémentaire.
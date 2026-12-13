# Review des migrations et évolutions — TP 2

## 1. Piège du renommage de colonne (`tarif_jour` -> `prix_jour`)
- **Migration générée par Alembic :** Alembic détecte une suppression de colonne (`op.drop_column('items', 'tarif_jour')`) et un ajout de nouvelle colonne (`op.add_column('items', sa.Column('prix_jour', ...))`).
- **Prédiction :** Appliquer cette migration entraînerait la perte définitive des tarifs existants en base (et échouerait à l'exécution à cause de la contrainte `NOT NULL` sur la nouvelle colonne sans valeur par défaut).
- **Correction apportée :** Remplacement par `op.alter_column('items', 'tarif_jour', new_column_name='prix_jour')` dans `upgrade()` et l'opération inverse dans `downgrade()`. Après `upgrade head`, les tarifs (`8.50` et `5.00`) ont bien été conservés.


## 2. Traduction des exceptions métier en codes HTTP
- **Choix retenu :** Gestionnaires d'exceptions globaux (`@app.exception_handler`) dans `app/main.py` plutôt que des blocs `try/except` répétés dans chaque route.
- **Justification :** Ce mécanisme centralise la correspondance entre exceptions métier (`NotFoundError` -> 404, `ConflictError` -> 409, `ForbiddenError` -> 403) et codes HTTP, gardant les routers légers et garantissant des réponses d'erreur uniformes sur toute l'API.

## 3. Résolution du problème N+1 sur `GET /items`
- **Déclencheur :** La sérialisation Pydantic de `ItemRead` accède à `item.owner`, déclenchant un chargement paresseux (*lazy loading*) par propriétaire distinct.
- **Mesure avant correction :** 3 requêtes `SELECT` (1 requête `SELECT ... FROM items` + 2 requêtes `SELECT ... FROM users WHERE users.id = ...` pour les 2 propriétaires distincts).
- **Correction :** Ajout de `.options(joinedload(Item.owner))` dans `ItemRepository.list()` (et `get()`).
- **Mesure après correction :** 1 seule requête `SELECT` avec `LEFT OUTER JOIN users`.


# Choix d'architecture pour l'exécution des migrations — Étape 6.2

## Réponses aux questions d'analyse (Option 1 : exécution avant Uvicorn dans le conteneur backend)

1. **Deuxième `docker compose up` sur une base déjà à jour :**
   Alembic lit la révision enregistrée dans la table `alembic_version`, constate qu'elle correspond déjà à `head`, n'exécute aucune requête DDL (opération idempotente) et passe immédiatement la main à Uvicorn.

2. **Échec d'une migration dans `docker compose ps` et les logs :**
   La commande `alembic upgrade head && uvicorn ...` s'interrompt immédiatement sur le code de retour non nul d'Alembic grâce à l'opérateur `&&`. Le traceback SQL/Alembic s'affiche dans `docker compose logs backend`, le processus conteneur s'arrête avec un statut `Exited (1)` dans `docker compose ps -a`, et **le backend Uvicorn ne démarre pas** (évitant de servir une API sur un schéma incohérent).

3. **Démarrage simultané de trois instances du backend en production :**
   Si 3 réplicas démarrent en parallèle sur une base non migrée, ils exécutent `alembic upgrade head` simultanément : cela provoque une *race condition* (verrous concurrents sur la table `alembic_version` ou erreurs `relation already exists`). En production multi-instances, on privilégie l'Option 2 (un Job / conteneur `migrate` unique exécuté avant le déploiement des réplicas).

4. **Impact du mode `--reload` en développement :**
   Avec `CMD ["sh", "-c", "alembic upgrade head && uvicorn ... --reload"]`, Alembic s'exécute une seule fois au démarrage du conteneur, puis Uvicorn surveille les fichiers Python : lors d'une sauvegarde de code, seul le worker Uvicorn redémarre, pas le `CMD` du conteneur, donc l'Option 1 reste totalement compatible avec `--reload`.

## Choix retenu et justification

- **Option retenue :** **Option 1** (exécution d'`alembic upgrade head && uvicorn ...` dans le `CMD` du backend).
- **Justification :** Pour une application mono-instance de développement et de démonstration, l'Option 1 évite d'ajouter un quatrième service dans `docker-compose.yml` et garantit qu'Uvicorn ne démarre jamais si la migration échoue (`&&`).

## 4. Adaptation du frontend au nouveau contrat d'API (`POST /items`)
- **Changement de contrat :** La création d'un item (`ItemCreate`) exige désormais un champ obligatoire `owner_id: int`, et `tarif_jour` est sérialisé en chaîne décimale (`"8.50"`) au lieu d'un flottant.
- **Comportement observé avant modification :** La liste et le détail fonctionnent sans modification, mais la soumission du formulaire de création sur `/items/new` échoue avec une erreur HTTP `422 Unprocessable Entity` (`owner_id : Field required`), correctement affichée par le frontend.
- **Modification apportée dans `frontend/` :** Dans `frontend/app/routers/items.py` (`create_item_action`), ajout provisoire de `"owner_id": 1` dans le payload `POST /items` (annoté `# TODO séance 5`). Après `docker compose restart`, l'item créé depuis l'interface web persiste bien en base.

- **Réservations (`POST /reservations`) :** La création d'une réservation (`ReservationCreate`) exige désormais un emprunteur `borrower_id: int`. Dans `frontend/app/api_client.py` (`create_reservation`), ajout provisoire de `"borrower_id": 2` dans le payload JSON (annoté `# TODO séance 5`).

- **Initialisation après `docker compose down -v` :** Insérer les deux utilisateurs de démonstration (`id = 1` propriétaire et `id = 2` emprunteur) en base :
  `docker compose exec db psql -U gearshare -d gearshare -c "INSERT INTO users (email, display_name, password_hash) VALUES ('demo@esiee.fr', 'Démo', 'x'), ('bob@esiee.fr', 'Bob', 'x');"`
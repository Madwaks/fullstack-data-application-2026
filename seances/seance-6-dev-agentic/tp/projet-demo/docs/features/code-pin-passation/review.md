# Rapport de revue — `feature/code-pin-passation`

Revue confrontée à `docs/features/code-pin-passation/fiche.md` et `docs/features/code-pin-passation/plan.md`. **Aucun défaut fonctionnel de confidentialité, d’autorisation ou de contournement n’a été relevé.**

## 1. Défauts détectés (mineurs)
- **[P2] `backend/tests/test_passations.py`** : aucune vérification automatisée de la migration `passations_pin` et de son retour arrière.
  - *Note de validation :* l’aller-retour Alembic (`upgrade head` → `downgrade b54fd39e12ab` → `upgrade head`) a été exécuté et validé manuellement lors de l’Étape 1 sur PostgreSQL.
- **[P3] `frontend/pytest.ini`** : fichier ajouté hors de la liste initiale de l’Étape 5 du plan.
  - *Justification :* nécessaire pour configurer `pythonpath = .` afin que `docker compose run --rm frontend pytest -q` résolve les imports du module `app`.

## 2. Points vérifiés conformes
- **Confidentialité :** le service construit une réponse selon le rôle ; `response_model_exclude_none=True` exclut le code adverse du JSON. Le template `detail.html` n’affiche les codes et formulaires qu’aux participants. Aucun bouton de clôture unilatérale n’est rendu.
- **Anti-brute-force :** génération par `secrets.randbelow`, comparaison en temps constant par `secrets.compare_digest`, verrouillage transactionnel `FOR UPDATE`, persistance de chaque échec avant l’exception et réponse `423 Locked` au troisième échec.
- **Autorisations et statuts :** les trois routes PIN exigent `CurrentUser` ; l’identité provient du jeton. La validation retrait est réservée au prêteur, la restitution à l’emprunteur et `/terminer` est rejetée en `409 Conflict`.
- **API et schémas :** le payload impose exactement six chiffres ; les erreurs métier sont mappées aux statuts prévus.
- **Base et couches :** contraintes `CHECK`, `UNIQUE` et FK nommées (`d9e7c1a4b602_create_passations_pin.py`, `down_revision = "b54fd39e12ab"`). La logique métier est dans le service et l’accès SQL dans les repositories.
- **Critères et UI :** les tests couvrent les critères `AC-01.1` à `AC-03.4`, les réponses JSON masquées, les trois endpoints non authentifiés et les parcours UI prévus.
- **Vérifications exécutées :** backend `85 passed` ; UI frontend `5 passed`.
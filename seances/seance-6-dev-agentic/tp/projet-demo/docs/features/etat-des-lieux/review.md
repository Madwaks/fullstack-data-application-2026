## Défauts détectés

### Gravité moyenne
- `c83f71a2d904_create_etats_des_lieux.py:26` — `etat_general` et `accessoires` sont nullable en base alors qu’ils sont requis par les schémas de création; repository ou SQL peuvent donc enregistrer un constat incomplet — les rendre `NOT NULL` et aligner le modèle et le repository, via une nouvelle migration si nécessaire.
- `c83f71a2d904_create_etats_des_lieux.py:52` — les contraintes limitent la longueur, mais laissent enregistrer un retour non conforme sans motif et une réponse vide — ajouter des `CHECK` nommés pour ces règles conditionnelles, avec des tests SQL dédiés.
- `etat_des_lieux.py:31` — le départ insère le constat sans verrouiller la réservation ni revalider son statut dans la transaction; une clôture ou annulation concurrente peut donc laisser un départ associé à une réservation inactive — verrouiller la réservation ou effectuer une insertion conditionnelle atomique, et couvrir cette course par un test.

### Gravité faible
- `plan.md:217` — le plan prévoit des recettes frontend, mais aucun test frontend n’est présent dans le diff — ajouter des tests d’interface couvrant les formulaires, la visibilité privée et les erreurs, ou fournir une recette vérifiable.
- `plan.md:1` — le fichier est vide dans `HEAD`; le plan de 267 lignes présent dans le worktree est une modification non commitée et ne fait donc pas partie de la branche examinée — inclure le plan dans la branche.
- `c83f71a2d904_create_etats_des_lieux.py:65` — la contrainte de clé primaire n’a pas de nom explicite, contrairement à la checklist de revue — lui donner un nom dans la migration et le modèle.

## Points vérifiés conformes

- **API** : les schémas valident les entrées; les routes d’écriture sont protégées par `CurrentUser`; les codes attendus sont couverts par les tests HTTP.
- **Tests backend** : chaque critère AC-01.1 à AC-04.4 dispose d’un test dédié; la rétrocompatibilité de la clôture et le blocage des avis en litige sont vérifiés.
- **Base** : unicité `(reservation_id, type_etape)`, FK en cascade, valeurs autorisées et contraintes de longueur sont présentes et nommées; la contrainte de statut inclut `litige`.
- **Couches** : les règles métier sont dans le service et les accès SQL dans le repository. Le downgrade documente l’incompatibilité avec les réservations encore en litige.
- **Sécurité** : l’identité provient de l’utilisateur authentifié; le GET des constats est réservé au prêteur et à l’emprunteur; les tests couvrent les refus tiers/anonymes.
- **Validation** : `docker compose run --rm backend pytest -v` — **119 passés**, 1 avertissement de dépréciation Starlette.

Decisions de tri:

À corriger(très pertinent et rapide) :

    plan.md non commité dans HEAD : le fichier docs/features/etat-des-lieux/plan.md avait été sauvegardé après ton premier commit de docs (donc il était vide dans HEAD). Il faut l'ajouter au commit !

    Race condition sur add_depart (backend/app/repositories/etat_des_lieux.py:31) : verrouiller la réservation (with_for_update()) ou vérifier atomiquement que statut == 'active' dans la transaction d'insertion du départ, avec un test dédié.

    Contraintes SQL (NOT NULL + CHECK conditionnel) : ajouter une petite migration Alembic complémentaire (sans modifier la migration c83f71a2d904 déjà appliquée !) rendant etat_general et accessoires NOT NULL et ajoutant le CHECK sur motif_litige quand conforme = false et reponse_emprunteur non vide.

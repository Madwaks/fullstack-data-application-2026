---
name: fiche-feature
description: Rédige la fiche de spécification d'une nouvelle fonctionnalité de GearShare dans
  docs/features/<nom>/fiche.md à partir du modèle docs/templates/fiche-feature.md. À utiliser
  dès qu'on demande de cadrer, spécifier, décrire ou rédiger la spec, la PRD ou la fiche
  feature d'une fonctionnalité, avant tout plan d'implémentation ou écriture de code.
---

# Rédiger une fiche feature

1. Ne rédige rien tout de suite. Pose d'abord des questions ciblées, une série à la fois, sur :
   le problème à résoudre, les utilisateurs concernés, les cas de refus attendus et ce qui est
   explicitement hors périmètre.
2. Lis le code existant concerné (modèles, repositories, services, routers) pour remplir
   l'évaluation technique et repérer les contraintes de sécurité ou de données. Signale
   explicitement tout prérequis manquant dans l'existant.
3. Utilise exactement la structure de `docs/templates/fiche-feature.md` et écris la fiche
   complète dans `docs/features/<nom>/fiche.md`.
4. Rédige chaque user story sous forme observable et ajoute **au moins un critère d'acceptation
   de refus** (cas d'erreur ou d'interdiction) par story.
5. Garde les critères d'acceptation purement fonctionnels : **ne mentionne ni route HTTP, ni
   méthode, ni code de statut HTTP, ni nom de table SQL** (les détails techniques iront dans
   le plan d'implémentation).
6. Dans la section « Options et compromis », propose des options réalistes avec leurs
   avantages/inconvénients, mais laisse la colonne « Décision » vide : c'est à l'humain de
   trancher avant de passer au plan.
7. Termine en demandant explicitement validation de la fiche et arbitrage des options ouvertes
   avant toute création de plan.

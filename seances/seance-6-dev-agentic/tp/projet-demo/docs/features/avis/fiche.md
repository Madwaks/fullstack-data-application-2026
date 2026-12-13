# Fiche feature — Avis et réputation

> Copiez ce fichier dans `docs/features/<nom-feature>/fiche.md`. Les sections 1 à 5 décrivent le
> **quoi** et le **pourquoi** ; les sections 6 à 8 le **coût** et les **décisions**. Rien sur le
> **comment** détaillé : c'est le rôle du plan d'implémentation.

**Statut** : validée
**Auteurs** : Achveiya et Dina
**Date** : 2026-12-09

## 1. Le problème

Les emprunteurs hésitent à réserver du matériel auprès d'une personne qu'ils ne connaissent pas :
ils ne peuvent pas évaluer la fiabilité du prêteur ni confronter la description du matériel à
l'expérience d'un ancien emprunteur. Les prêteurs réguliers ne peuvent pas valoriser leur sérieux
ni se distinguer grâce à leurs prêts passés.

Le signal disponible est une enquête GearShare : six utilisateurs sur dix déclarent hésiter à
emprunter du matériel à quelqu'un qu'ils ne connaissent pas. Plusieurs prêteurs regrettent aussi
de ne pas pouvoir se construire une réputation.

## 2. L'hypothèse et la métrique

> *Si les anciens emprunteurs peuvent évaluer un prêt terminé et que ces retours vérifiés sont
> visibles sur chaque annonce, alors les emprunteurs potentiels auront davantage confiance pour
> choisir un matériel et son prêteur.*

- **Métrique** : évolution de la part des utilisateurs déclarant hésiter à emprunter à un inconnu
  (référence actuelle : 6 sur 10) ; taux de réservation des annonces consultées avec avis, comparé
  aux annonces sans avis. Suivre également la part des réservations terminées qui reçoivent un avis.

## 3. Les utilisateurs concernés

- **Prêteur / propriétaire du matériel** : clôture explicitement une réservation active après la
  restitution du matériel afin que l'emprunteur puisse donner son avis.
- **Emprunteur** : consulte les retours des anciens emprunteurs avant de réserver et évalue une
  réservation qu'il a réellement effectuée une fois celle-ci terminée.
- **Visiteur ou emprunteur potentiel** : consulte sur la fiche d'une annonce la note moyenne, le
  nombre d'avis, leur contenu et l'identité affichée de leurs auteurs.

## 4. User stories et critères d'acceptation

### US-01 — Clôturer un prêt après restitution

En tant que prêteur, je veux clôturer une réservation après la restitution du matériel afin de
confirmer la fin du prêt et de permettre à l'emprunteur de laisser un avis.

```text
AC-01.1  Given une réservation active et un prêteur connecté qui possède le matériel
         When  il clôture la réservation après restitution
         Then  la réservation est marquée comme terminée et l'emprunteur peut déposer un avis

AC-01.2  Given une réservation inexistante
         When  un utilisateur tente de la clôturer
         Then  la clôture est refusée et aucune réservation n'est modifiée

AC-01.3  Given une réservation appartenant à un autre prêteur
         When  l'utilisateur connecté tente de la clôturer
         Then  la clôture est refusée et aucune réservation n'est modifiée

AC-01.4  Given un utilisateur non connecté
         When  il tente de clôturer une réservation
         Then  la clôture est refusée

AC-01.5  Given une réservation annulée ou déjà terminée
         When  le prêteur tente de la clôturer
         Then  la clôture est refusée et son état reste inchangé
```

### US-02 — Déposer un avis vérifié

En tant qu'emprunteur, je veux attribuer une note de 1 à 5 et écrire un commentaire facultatif
sur une réservation terminée afin de partager mon expérience réelle du prêt.

```text
AC-02.1  Given une réservation terminée dont je suis l'emprunteur
         When  je dépose une note entière de 1 à 5, avec ou sans commentaire
         Then  mon avis est publié et associé à cette réservation

AC-02.2  Given une réservation inexistante
         When  un utilisateur tente de déposer un avis
         Then  l'avis est refusé et aucun avis n'est publié

AC-02.3  Given une réservation dont l'utilisateur connecté n'est pas l'emprunteur
         When  il tente de déposer un avis
         Then  l'avis est refusé, y compris si cet utilisateur est le propriétaire du matériel

AC-02.4  Given une réservation qui n'est pas terminée
         When  son emprunteur tente de déposer un avis
         Then  l'avis est refusé

AC-02.5  Given une réservation ayant déjà reçu un avis
         When  son emprunteur tente d'en déposer un autre
         Then  le nouvel avis est refusé et l'avis publié reste inchangé

AC-02.6  Given un utilisateur non connecté ou une note qui n'est pas un entier entre 1 et 5
         When  un avis est soumis
         Then  l'avis est refusé
```

### US-03 — Consulter les avis d'une annonce

En tant que visiteur ou emprunteur potentiel, je veux consulter la note moyenne, le nombre d'avis
et les avis publiés sur une annonce afin de choisir un matériel et son prêteur en connaissance de
cause.

```text
AC-03.1  Given une annonce qui possède des avis publiés
         When  un visiteur consulte sa fiche
         Then  il voit la note moyenne, le nombre total d'avis, ainsi que chaque note, commentaire
               éventuel et nom affiché de l'emprunteur auteur

AC-03.2  Given une annonce sans avis publié
         When  un visiteur consulte sa fiche
         Then  un état explicite indique qu'aucun avis n'a encore été publié et aucune note fictive
               n'est affichée

AC-03.3  Given une annonce inexistante
         When  un visiteur tente de consulter sa fiche
         Then  la fiche et ses avis ne sont pas présentés comme disponibles
```

## 5. Hors périmètre

- Modifier ou supprimer un avis après sa publication.
- Noter ou évaluer l'emprunteur en retour.
- Modérer ou signaler les avis, automatiquement ou manuellement.
- Permettre au prêteur de répondre à un avis.
- Publier des avis anonymes : l'avis est associé à son auteur et son identité affichée est visible.
- Ajouter des photos ou autres pièces jointes aux avis.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Ajouter la persistance des avis liés à une réservation, avec une contrainte d'unicité par réservation et une note entière bornée de 1 à 5. Créer une nouvelle révision Alembic ; ne pas modifier la migration initiale. La politique de suppression des avis avec leur réservation ou leur annonce reste à arbitrer. |
| Modèle métier (règles, où elles sont vérifiées) | Ajouter les opérations de clôture et de dépôt d'avis, avec vérification de l'état, de la propriété du matériel et de l'identité de l'emprunteur. L'agrégat note moyenne / nombre d'avis doit être calculé à partir des avis publiés. |
| API (routes, codes de statut) | Ajouter les opérations de clôture et de dépôt ainsi que la consultation publique des avis et de leur agrégat. Les schémas de réservation doivent pouvoir représenter « terminée ». À ce jour, le modèle et la contrainte de base acceptent cet état, mais `ReservationRead` ne l'expose pas et `ReservationUpdate` ne permet que l'annulation. |
| Autorisation (qui a le droit de quoi) | Clôture réservée au propriétaire de l'annonce liée à la réservation ; dépôt réservé à l'emprunteur authentifié de cette réservation terminée, une seule fois. La consultation des avis et de la réputation est publique. Les identifiants d'auteur et de propriétaire doivent provenir de l'utilisateur authentifié, pas du corps de la requête. |
| Frontend (écrans, formulaires) | Ajouter une action de clôture dans le parcours des réservations du prêteur, un formulaire de note/commentaire pour l'emprunteur éligible, et l'affichage des avis et de l'agrégat dans `frontend/app/templates/items/detail.html`. Le routeur de détail charge actuellement l'annonce et les réservations, mais aucun avis. |
| Prérequis absents de l'existant | Aucun parcours métier ne clôture explicitement une réservation ; le service sait annuler mais pas terminer. Le schéma de réponse ne représente pas « terminée » et aucun modèle, service, dépôt, schéma ou affichage d'avis n'existe. L'application n'a pas d'état « acceptée » distinct : les réservations utilisent actuellement « active », « annulee » et « terminee ». Il faut confirmer si « active » correspond au prêt accepté pour cette feature. |

### 6.2. Risques

- **Sécurité** : lier l'avis à l'identité issue de l'authentification et à l'emprunteur de la
  réservation est essentiel pour éviter les faux avis. Les commentaires publiés sans modération
  peuvent contenir du contenu abusif ; ils doivent être traités comme du texte non fiable à
  l'affichage.
- **Données existantes** : la base autorise déjà des réservations « terminee », mais l'application
  n'offre pas de clôture explicite. Les éventuelles réservations déjà dans cet état ne prouvent pas
  qu'un prêteur les a clôturées après restitution ; leur éligibilité aux avis doit être déterminée
  avant la mise en service. Les suppressions en cascade actuelles des annonces et utilisateurs
  peuvent également entraîner la suppression de réservations et donc d'avis associés.
- **Performance** : l'affichage public devra agréger et charger les avis d'une annonce sans
  multiplier inutilement les requêtes. Prévoir une pagination ou une limite si le volume d'avis
  l'exige.

### 6.3. Taille estimée

**M** — la feature touche le modèle de réservation existant, ajoute une entité et une migration,
nécessite des contrôles d'autorisation dédiés ainsi que des changements aux parcours backend et
frontend. Elle reste circonscrite à une note et un commentaire optionnel par réservation terminée.

## 7. Options et compromis

Une ligne par choix structurant. La colonne « Décision » est remplie par vous, pas par l'agent.

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Portée de la réputation affichée | Note et avis propres à chaque annonce (MVP demandé) | Ajouter aussi une réputation agrégée par prêteur, regroupant ses annonces | Option A : note et avis propres à chaque annonce uniquement pour le MVP (la réputation agrégée par prêteur est reportée en V2 pour garder le périmètre simple).|
| Précision de la note moyenne | Afficher une décimale | Afficher un arrondi à l'entier ou au demi-point | Option A : afficher une décimale (ex. 4,5 / 5), plus lisible et standard.|
| Longueur maximale du commentaire | Limite courte (par exemple 500 caractères), simple à lire | Limite plus longue (par exemple 2 000 caractères), plus expressive |Option A : limite courte de 500 caractères, suffisante pour un retour d'expérience concis et rapide à lire. |
| Suppression d'une annonce ou réservation ayant des avis | Supprimer également les avis liés, comme les réservations le sont actuellement à leur annonce | Préserver l'historique des avis et empêcher ou encadrer la suppression des données liées |Option A : suppression en cascade cohérente avec les réservations existantes sur l'annonce (évite des avis orphelins dans le MVP). |

## 8. MVP et itérations suivantes

- **MVP** : US-01 clôture explicite par le prêteur, US-02 avis unique de l'emprunteur sur une
  réservation terminée, US-03 consultation publique de la note moyenne, du nombre d'avis et de la
  liste des avis sur la fiche de chaque annonce.
- **V2** : réputation agrégée du prêteur sur son profil ; outils de signalement et de modération.
- **Plus tard / backlog** : droit de réponse du prêteur, évaluation réciproque de l'emprunteur,
  pièces jointes ou photos. La modification et la suppression d'avis restent exclues du MVP ; toute
  évolution à ce sujet nécessitera un nouvel arbitrage.

## 9. Questions ouvertes

- « Active » désigne-t-il bien la réservation acceptée / en cours pour autoriser sa clôture ? Le
  modèle existant ne distingue pas un état « acceptée ».
- Les réservations déjà marquées « terminee », le cas échéant, sont-elles éligibles aux avis malgré
  l'absence de preuve de clôture explicite par le prêteur ?
- Quelle identité publique de l'auteur afficher : son nom affiché actuel ou une page de profil ?
- Quel arbitrage retenir pour l'agrégation par prêteur, l'arrondi de la moyenne, la longueur du
  commentaire et la conservation des avis lors d'une suppression ?

Oui, l'état existant active correspond bien à la réservation acceptée pouvant être clôturée par le prêteur.

Toute réservation au statut terminee est éligible à un avis unique de son emprunteur (aucune clôture rétroactive complexe n'est requise dans le MVP).

Afficher le nom affiché (display_name / nom) actuel de l'emprunteur auteur (pas de page de profil dédiée dans le MVP).

**Merci de valider cette fiche et d'arbitrer les options ouvertes avant toute création de plan
d'implémentation.**

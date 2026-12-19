# Fiche feature — Favoris et alertes de disponibilité

> Les sections 1 à 5 décrivent le **quoi** et le **pourquoi** ; les sections 6 à 8 le **coût** et les **décisions**. Rien sur le **comment** détaillé : c'est le rôle du plan d'implémentation.

**Statut** : validé
**Auteurs** :
**Date** : 2026-12-19

## 1. Le problème

Lorsqu'un utilisateur repère un objet qui l'intéresse mais qui est déjà réservé ou indisponible, il n'a aucun moyen de le garder de côté ni d'être prévenu lorsqu'il redevient libre. Il doit revenir vérifier l'annonce manuellement et risque de rater le prochain créneau au profit d'un autre emprunteur. Il manque également un moyen simple de retrouver les objets qu'il souhaite comparer plus tard.

Le signal rapporté est ce besoin de suivi et de vérifications répétées. Son ampleur n'est pas encore mesurée.

## 2. L'hypothèse et la métrique

> *Si les utilisateurs peuvent enregistrer des objets et demander une alerte interne unique à leur retour en disponibilité, alors ils retrouveront plus facilement les objets qui les intéressent et auront moins besoin de vérifier les annonces manuellement.*

- **Métrique** : part des alertes déclenchées qui sont consultées, et délai entre leur déclenchement et leur consultation. Le nombre de vérifications manuelles évitées n'est pas mesuré aujourd'hui ; il pourra être évalué par retour utilisateur.

## 3. Les utilisateurs concernés

- **Membre connecté (emprunteur potentiel)** : conserver les objets d'autres utilisateurs, les retrouver dans sa liste et recevoir une alerte interne lors de leur retour en disponibilité.
- **Propriétaire d'un objet** : le repasser en disponibilité ; les utilisateurs qui le suivent et ont activé une alerte sont prévenus.
- **Visiteur** : comprendre que la connexion est nécessaire pour gérer favoris et alertes.
- **Administrateur connecté** : peut utiliser la fonctionnalité pour ses propres favoris et alertes, sans accès aux données d'un autre utilisateur. L'existant ne distingue pas les rôles ; pour le MVP, les mêmes règles de périmètre personnel s'appliquent à tout compte connecté.

## 4. User stories et critères d'acceptation

Format des stories : *En tant que [rôle], je veux [action] afin de [bénéfice].*
Format des critères : *Given / When / Then*, observables de l'extérieur. Les cas de refus sont inclus.

### US-01 — Gérer et retrouver mes favoris

En tant qu'utilisateur connecté, je veux ajouter et retirer des objets de mes favoris et consulter ma liste afin de retrouver facilement le matériel qui m'intéresse.

```text
AC-01.1  Given un utilisateur connecté et un objet existant appartenant à un autre membre
         When  il ajoute cet objet à ses favoris
         Then  l'objet apparaît dans sa liste de favoris

AC-01.2  Given un objet présent dans la liste de favoris de l'utilisateur
         When  il le retire de ses favoris
         Then  l'objet n'apparaît plus dans sa liste

AC-01.3  Given un visiteur non connecté
         When  il tente de gérer ou consulter ses favoris
         Then  l'action est refusée et il est invité à se connecter

AC-01.4  Given un utilisateur connecté
         When  il tente d'ajouter un objet inexistant, son propre objet ou un objet déjà favori
         Then  l'ajout est refusé et aucun favori supplémentaire n'est créé

AC-01.5  Given un favori qui appartient à un autre utilisateur, ou un favori inexistant
         When  l'utilisateur tente de le consulter ou de le retirer
         Then  l'accès ou la suppression est refusé et les favoris d'autrui restent inchangés
```

### US-02 — Activer ou désactiver une alerte

En tant qu'utilisateur connecté, je veux activer ou désactiver une alerte sur un objet que j'ai mis en favori afin de choisir les objets pour lesquels je souhaite être prévenu.

```text
AC-02.1  Given un objet présent dans les favoris de l'utilisateur
         When  il active une alerte de disponibilité
         Then  il peut constater que l'alerte est active pour cet objet

AC-02.2  Given une alerte active sur un favori
         When  l'utilisateur la désactive avant le retour en disponibilité
         Then  aucun nouvel avis de disponibilité ne lui est créé pour cette activation

AC-02.3  Given un utilisateur connecté
         When  il tente d'activer une alerte sur un objet absent de ses favoris,
               inexistant ou dont il est propriétaire
         Then  l'activation est refusée

AC-02.4  Given un visiteur non connecté ou un utilisateur tentant de gérer
               l'alerte d'un autre membre
         When  il consulte ou modifie cette alerte
         Then  l'accès ou l'action est refusé et l'alerte de son propriétaire reste inchangée
```

### US-03 — Recevoir et acquitter une alerte de disponibilité

En tant qu'utilisateur qui suit un objet, je veux voir une alerte interne lorsqu'il redevient disponible afin de pouvoir réagir sans vérifier l'annonce manuellement.

```text
AC-03.1  Given un favori avec une alerte active
         When  une réservation active sur l'objet est annulée ou terminée,
               ou que son propriétaire le fait passer d'indisponible à disponible
         Then  une alerte non lue apparaît dans la page « Mes alertes »

AC-03.2  Given une alerte déjà déclenchée pour une activation
         When  l'objet connaît d'autres retours en disponibilité
         Then  aucune seconde alerte n'est créée pour cette activation
               et l'utilisateur peut réactiver l'alerte pour un retour ultérieur

AC-03.3  Given une alerte non lue appartenant à l'utilisateur
         When  il la marque comme lue
         Then  elle apparaît comme lue et n'est plus signalée comme non lue

AC-03.4  Given un visiteur non connecté, une alerte d'un autre utilisateur
               ou une alerte inexistante
         When  il tente de consulter ou d'acquitter cette alerte
         Then  l'accès ou l'action est refusé et l'état de l'alerte d'autrui reste inchangé
```

## 5. Hors périmètre

- Notifications par e-mail, SMS ou push ; le MVP utilise uniquement les alertes internes à l'application.
- Paramètres de canal, de fréquence, de créneaux silencieux ou d'autres préférences de notification.
- Alertes limitées à une plage de dates.
- Classement, dossiers personnalisés, recommandations ou suggestions d'objets similaires.
- Expiration automatique des favoris ou des alertes ; une alerte se désactive après son premier déclenchement.
- Partage de favoris et statistiques publiques de popularité sur les annonces.
- Mise en favori ou activation d'une alerte par le propriétaire sur son propre objet.

## 6. Évaluation technique

### 6.1. Impacts par couche

| Couche | Impact |
|---|---|
| Base de données (tables, contraintes, migration) | Ajouter le stockage des favoris, des abonnements aux alertes et des alertes consultables, avec liens vers l'utilisateur et l'objet, contraintes d'unicité pour empêcher les doublons, états actif/déclenché et lu/non lu, ainsi que des index pour les listes d'un utilisateur. Une migration réversible est nécessaire. |
| Modèle métier (règles, où elles sont vérifiées) | Les services doivent vérifier l'existence de l'objet, interdire l'auto-favori et l'auto-alerte, isoler les données par utilisateur et ne déclencher qu'une alerte par activation. Les événements doivent être liés aux transitions de réservation et de disponibilité de l'objet. |
| API (routes, codes de statut) | Ajouter les opérations de gestion et consultation des favoris, d'activation/désactivation d'alertes et de consultation/acquittement des alertes. Les écritures doivent utiliser l'identité authentifiée et fournir des refus cohérents pour objet absent, doublon, accès interdit et état incompatible. |
| Autorisation (qui a le droit de quoi) | L'existant fournit un utilisateur courant issu du jeton. Chaque utilisateur ne gère et ne consulte que ses favoris et alertes ; aucune identité fournie par le client ne doit élargir ce périmètre. Le MVP n'accorde pas de droit transversal aux administrateurs. |
| Frontend (écrans, formulaires) | Ajouter l'action favori sur une annonce, une page « Mes favoris », l'activation/désactivation d'alerte, une page « Mes alertes » avec indicateur non lu et action « marquer comme lue », ainsi que l'invitation à se connecter. Le frontend existant est rendu côté serveur avec des templates et un client API. |
| Prérequis absents de l'existant | Il n'existe ni modèle de favoris, ni abonnement/notification interne, ni écran correspondant. La disponibilité est représentée par un booléen indépendant du statut des réservations ; l'annulation et la restitution ne publient actuellement pas d'événement de disponibilité. La réservation est marquée terminée dans le service de passation après validation du code PIN de restitution par l'emprunteur. Le modèle utilisateur ne porte pas de rôle membre/administrateur ; le MVP peut appliquer les mêmes règles à tout compte connecté. Il faut définir la disponibilité effective et le traitement des événements avant l'implémentation. |

### 6.2. Risques

- **Sécurité** : une erreur de filtrage pourrait exposer favoris ou alertes d'autres utilisateurs. Le destinataire doit être déterminé par l'identité authentifiée, y compris lors de l'acquittement.
- **Données existantes** : aucun favori ou système d'alerte antérieur à migrer. La suppression d'un objet ou d'un compte devra préserver la cohérence des favoris, abonnements et alertes associés.
- **Performance** : les listes et l'émission d'alertes doivent être indexées par utilisateur et objet. Un même événement peut concerner plusieurs utilisateurs ; les déclenchements concurrents ne doivent pas générer de doublons.
- **Disponibilité** : le booléen de l'objet et les réservations ne forment pas aujourd'hui un état de disponibilité unifié. Une règle de transition explicite est nécessaire pour ne pas envoyer une alerte alors que l'objet n'est pas réellement réservable.

### 6.3. Taille estimée

**M** — la feature ajoute plusieurs parcours et de nouvelles données, avec une migration, des règles d'autorisation par utilisateur, des déclenchements sur plusieurs transitions métier et des vues frontend. L'absence de mécanisme d'événement et de notification interne augmente le travail, mais les canaux externes sont exclus.

## 7. Options et compromis

Une ligne par choix structurant. La colonne « Décision » est remplie par vous, pas par l'agent.

| Question | Option A | Option B | Décision et raison |
|---|---|---|---|
| Quelle condition fait qu'un retour de réservation déclenche une alerte ? | Chaque annulation/clôture d'une réservation active est un événement déclencheur, comme demandé ; règle simple, mais peut notifier si l'objet reste marqué indisponible. | N'alerter que si l'objet est effectivement réservable après la transition ; plus cohérent, mais nécessite de définir l'interaction entre le booléen de disponibilité et les autres réservations. | option A, Règle simple et déterministe pour le MVP, facile à tester de bout en bout sans introduire de calcul complexe d'agenda global entre réservations futures. |
| Que deviennent les alertes déjà créées si le favori est retiré ? | Supprimer également l'abonnement et les alertes associées ; cycle de vie simple et liste d'alertes épurée. | Désactiver l'abonnement mais conserver les alertes déjà reçues ; l'utilisateur garde son historique. | Option A — Supprimer également l'abonnement et les alertes associées. Plus simple à modéliser pour le MVP (ON DELETE CASCADE), évite les alertes orphelines sur un objet que l'utilisateur ne suit plus et garde la liste « Mes alertes » épurée. |
| Que se passe-t-il si l'utilisateur marque à nouveau comme lue une alerte déjà lue ? | Conserver l'état lu sans erreur ; action idempotente et prévisible. | Refuser l'action ; distingue explicitement l'absence de changement, au prix d'une interaction moins tolérante. | Option A — Conserver l'état lu sans erreur (idempotent). Évite une erreur inutile si l'utilisateur double-clique dans l'interface ou rafraîchit la page, et garantit un comportement prévisible.|

## 8. MVP et itérations suivantes

- **MVP** : US-01, US-02 et US-03 ; favoris personnels, abonnement séparé et optionnel, alertes internes non lues générées une seule fois après activation, consultation et acquittement. Les options ouvertes ci-dessus doivent être arbitrées avant le plan.
- **V2** : mesurer plus directement la réduction des vérifications manuelles et évaluer l'envoi par e-mail ou push si le besoin est confirmé.
- **Plus tard / backlog** : préférences de notification, alertes sur période, partage ou classement des favoris, recommandations et statistiques publiques.

## 9. Questions ouvertes

- Aucune question ouverte restante : les 3 points ont été tranchés dans la section « Options et compromis ».

Merci de valider la fiche et d'arbitrer les options ouvertes avant toute création du plan d'implémentation.

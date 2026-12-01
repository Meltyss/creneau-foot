# Créneau

Dans beaucoup de complexes de football à 5, on réserve par téléphone et le gérant note les matchs dans un cahier. Il suffit de deux appels rapprochés pour promettre le même terrain à deux équipes.

Créneau remplace le cahier : les joueurs voient les horaires libres et réservent avec leur numéro, le gérant suit sa journée et ses encaissements.

![Horaires libres vus par un joueur](docs/horaires.png)

![Journée vue par le gérant](docs/gerant.png)

## Fonctionnalités

**Joueur, sans compte**
- horaires des 14 prochains jours, tarif de jour et tarif du soir ;
- réservation avec un nom et un mobile, confirmation par un code à 6 caractères ;
- annulation en ligne jusqu'à 3 heures avant le match.

**Gérant**
- qui joue, à quelle heure, avec son numéro ;
- encaissement sur place et total de la journée ;
- blocage d'un créneau (entretien, tournoi, équipe habituée).

## Choix techniques

**La double réservation est interdite par la base.** Vérifier que le créneau est libre puis écrire laisse une fenêtre entre les deux. Un index unique partiel ferme cette fenêtre :

```sql
CREATE UNIQUE INDEX booking_one_per_slot
    ON booking (pitch_id, starts_at) WHERE cancelled_at IS NULL;
```

La condition `WHERE` permet de garder les réservations annulées tout en libérant le créneau.

**La limite par numéro utilise une transaction.** « Au maximum 2 matchs à venir » ne s'exprime pas avec un index. Le comptage et l'insertion se font dans une transaction `BEGIN IMMEDIATE`, qui prend le verrou d'écriture avant de lire. `tests/test_concurrency.py` lance 20 requêtes en même temps ; sans la transaction, les 20 passent.

**Les règles sont hors des routes.** `bookings.py` et `slots.py` ne connaissent pas Flask. L'heure courante leur est passée en argument, les tests choisissent donc le moment qu'ils veulent.

**Sans JavaScript.** Des formulaires et des liens suffisent, et les pages restent légères sur une connexion mobile faible.

**Sécurité.** Requêtes paramétrées, jeton CSRF sur chaque formulaire, mots de passe hachés, essais de connexion limités, en-tête `Content-Security-Policy`, et aucun nom ni numéro sur les pages publiques.

# section: scripts | 📜 | Scripts | Petites erreurs, grandes conséquences

## lecon: set-e | La petite erreur qui annulait toute la nuit
source: homelab, scripts/backup/backup-local.sh
terme: set -e = L'option de Bash qui arrête le script à la première erreur.; trap = La commande de Bash qui réagit à un événement, par exemple une erreur.
### Que s'est-il passé ?
Mon script de sauvegarde commençait par `set -e`. Un audit a posé la question : que se passe-t-il si **un** conteneur est arrêté ce soir-là ? Réponse : le script s'arrête, et aucune copie ne part, ni sur le disque ni hors de la maison.
### Pourquoi ?
`set -e` est une bonne règle quand chaque étape dépend de la précédente. Ici, les étapes sont **indépendantes**. L'échec de l'une ne doit pas annuler les autres.
### Comment ça marche ?
```schema
set -e -> ! Étape 3 échoue -> ! Étapes 4 à 18 annulées
trap ERR -> ! Étape 3 échoue -> + Étapes 4 à 18 faites -> Alerte à la fin
```
Le script note l'erreur, continue, et se termine quand même par un échec. L'alerte part, mais les copies aussi.
### La vraie commande
```
set -Euo pipefail
FAIL=0
trap 'FAIL=1; echo "erreur ligne $LINENO"' ERR
# ... les étapes ...
exit $FAIL
```
- `trap … ERR` : à chaque erreur, noter et continuer.
- `-E` : le piège vaut aussi dans les fonctions.
- `exit $FAIL` : le résultat final reste honnête.
### À dire en entretien
> Je choisis la réaction à l'erreur selon les étapes. Si elles dépendent les unes des autres, je m'arrête. Si elles sont indépendantes, je continue et je signale l'échec à la fin.

? choix a | Quand `set -e` est-il un bon choix ?
+ Quand chaque étape a besoin de la précédente
- Toujours, c'est une règle de base :: Entre des étapes indépendantes, il annule du travail utile.
- Jamais, il cache les erreurs :: Au contraire, il s'arrête dessus.
= La question à poser : si cette étape échoue, les suivantes ont-elles encore un sens ?
? completer b | Complète pour que le script signale l'échec à la fin : `exit …`
+ `$FAIL`
- `0` :: `0` veut dire « tout va bien », même après une erreur.
- `$LINENO` :: C'est un numéro de ligne, pas un résultat.
= systemd lit ce code de sortie pour décider d'envoyer l'alerte.
? ordonner c | Que fait le script corrigé quand une étape échoue ?
1. L'étape échoue
2. `trap` note l'erreur
3. Les étapes suivantes se font quand même
4. Le script se termine par un échec
5. L'alerte part
= Rien n'est caché, et rien d'utile n'est annulé.

## lecon: tester-la-bonne-condition | 17 555 redémarrages en 22 heures
source: homelab, docs/lessons-learned.md, n° 5
terme: systemd; NRestarts = Le compteur systemd des redémarrages automatiques d'un service.
### Que s'est-il passé ?
Pour refroidir le serveur, j'ai limité le processeur à 3,4 GHz dans la configuration d'un service. Huit secondes plus tard, tout allait bien. En 22 heures, ce service a redémarré **17 555 fois**.
### Pourquoi ?
Quand le mode turbo s'éteint, le maximum du processeur descend à 2,6 GHz. Ma limite de 3,4 devenait alors une valeur interdite, et le service s'arrêtait avec une erreur. Mon test avait eu lieu **avant** cette situation.
### Comment ça marche ?
```schema
Turbo allumé -> 3,4 autorisé -> + Le service tourne
Turbo éteint -> maximum 2,6 -> ! 3,4 refusé -> ! Arrêt -> Relance automatique
```
Vu de loin, le service était presque toujours « actif » : systemd le relançait aussitôt.
### La vraie commande
```
systemctl show mon-service -p NRestarts
journalctl -u mon-service -n 20
```
- `NRestarts` devrait rester près de zéro.
- Le journal donnait la cause en clair : valeur hors limites.
### À dire en entretien
> Un correctif se teste dans la situation qui provoque la panne, pas seulement juste après. Et je regarde le compteur de redémarrages, pas seulement l'état « actif ».

? choix a | Pourquoi le premier test n'a-t-il rien montré ?
+ Le turbo était encore allumé : la limite était acceptée
- Huit secondes ne suffisent pas à lire un journal :: Le journal était correct, la panne n'avait pas encore eu lieu.
- Le service ne relit sa configuration que le lendemain :: Il l'avait déjà lue, et elle était valable à ce moment.
= La condition qui casse n'était pas encore arrivée.
? situation b | Un service est « actif », mais tu as un doute. Que regardes-tu d'abord ?
+ Son compteur de redémarrages et son journal
- Seulement `systemctl is-active` :: Entre deux relances, il répond « active ».
- Je le redémarre pour être tranquille :: Cela efface les indices sans expliquer la panne.
= Un service qui tombe et se relève sans cesse a l'air en bonne santé.
? entretien c | « Racontez une panne que vous avez causée vous-même. »
= J'ai mis une limite de fréquence dans la configuration d'un service. Elle devenait invalide quand le turbo s'éteignait, et le service redémarrait en boucle. J'ai comparé le compteur de redémarrages avec les mesures de fréquence, puis placé la limite dans le noyau. Depuis, je teste dans la condition qui casse.

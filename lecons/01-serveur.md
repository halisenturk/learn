# section: serveur | 🖥️ | Serveur | Conteneurs, pare-feu, sauvegarde, surveillance

## lecon: conteneur-et-donnees | Le conteneur part, les données restent
source: homelab, README (Docker Compose)
terme: Conteneur; Volume; Docker Compose; Image = Le modèle figé à partir duquel on crée un conteneur.
### Que s'est-il passé ?
Mettre à jour une application sur mon serveur, c'est **supprimer son conteneur** et en créer un autre. Dit comme ça, c'est inquiétant. Pourtant rien ne se perd.
### Pourquoi ?
Un conteneur est jetable. Ce qui compte vit ailleurs, dans un **volume** : un dossier que Docker garde de côté.
### Comment ça marche ?
```schema
Image 1.0 -> Conteneur -> + Volume
Image 1.1 -> Nouveau conteneur -> + Le même volume
```
L'image est la recette, le conteneur est le plat, le volume est le placard. On refait le plat, on ne vide pas le placard.
### La vraie commande
```
docker compose pull
docker compose up -d
```
- `pull` télécharge l'image écrite dans le fichier.
- `up -d` compare : si l'image a changé, le conteneur est recréé avec le même volume.
- La version est écrite en toutes lettres (`3.7.5`, jamais `latest`) : c'est moi qui décide du jour de la mise à jour.
### À dire en entretien
> Mes services sont décrits dans des fichiers Compose, avec des versions fixes. Une mise à jour recrée le conteneur, les données restent dans un volume, et je sauvegarde ce volume chaque nuit.

? choix a | Que perd-on quand on supprime un conteneur dont les données sont dans un volume ?
+ Rien d'important : le volume existe toujours
- Toutes les données de l'application :: Elles sont dans le volume, pas dans le conteneur.
- L'image, qu'il faudra télécharger encore une fois :: L'image reste sur le disque tant qu'on ne l'efface pas.
= Le conteneur est jetable, le volume ne l'est pas.
? completer b | Complète la commande qui recrée les conteneurs en arrière-plan : `docker compose … -d`
+ `up`
- `pull` :: `pull` télécharge seulement les images.
- `restart` :: `restart` relance le même conteneur, avec l'ancienne image.
= `up -d` applique ce qui est écrit dans le fichier, nouvelle image comprise.
? situation c | Une application te demande d'utiliser l'image `latest`. Que fais-tu ?
+ J'écris le numéro de version exact dans le fichier Compose
- Je garde `latest`, c'est toujours la version la plus sûre :: `latest` peut changer un jour où personne ne regarde.
- Je désactive les mises à jour de cette application :: Une version fixe se met à jour, mais au moment choisi.
= Une version écrite se relit, se compare et permet de revenir en arrière.

## lecon: actif-ne-veut-pas-dire | « Actif » ne veut pas dire « protège »
source: homelab, docs/lessons-learned.md, n° 1
terme: Pare-feu; Port; systemd
### Que s'est-il passé ?
`systemctl is-active ufw` répondait `active`. J'en ai conclu que le pare-feu filtrait. `sudo ufw status` répondait `inactive` : **rien n'était filtré.**
### Pourquoi ?
Les deux commandes ne posent pas la même question. La première demande si le service a bien démarré. La seconde demande si les règles sont appliquées.
### Comment ça marche ?
| Commande | Ce qu'elle dit vraiment |
|---|---|
| `systemctl is-active ufw` | le service qui charge les règles s'est lancé |
| `sudo ufw status` | le filtrage est actif, avec telles règles |
### La vraie commande
```
sudo ufw default deny incoming
sudo ufw allow in on tailscale0 to any port 22 proto tcp
sudo ufw enable
sudo ufw status verbose
```
- Tout ce qui entre est refusé, sauf ce qui est écrit.
- SSH n'est ouvert que sur l'interface du réseau privé.
- La dernière ligne est la seule preuve.
> Avant `enable`, vérifier que la règle SSH existe. Sinon on se ferme la porte à soi-même.
### À dire en entretien
> J'ai appris à vérifier la chose elle-même, pas un indicateur voisin. Un service « actif » n'est pas une preuve que le pare-feu filtre.

? choix a | Quelle commande prouve que le pare-feu filtre ?
+ `sudo ufw status`
- `systemctl is-active ufw` :: Elle dit seulement que le service a démarré.
- `ping` vers le serveur :: Une réponse au ping ne dit rien sur les règles.
= On interroge le pare-feu, pas le service qui le lance.
? ordonner b | Mets la mise en place dans un ordre sans danger
1. Refuser par défaut ce qui entre
2. Autoriser SSH depuis le réseau privé
3. Activer le pare-feu
4. Vérifier avec `sudo ufw status`
= Autoriser SSH avant d'activer, sinon la connexion en cours est la dernière.
? entretien c | « Comment vérifiez-vous qu'une protection fonctionne ? »
= Je teste le résultat, pas le voyant. Pour un pare-feu, je lis les règles actives, puis j'essaie une connexion qui doit être refusée depuis une autre machine.

## lecon: panne-silencieuse | La tâche qui échouait en silence
source: homelab, docs/lessons-learned.md, n° 3
terme: systemd; OnFailure = La ligne systemd qui dit quoi lancer quand une tâche échoue.
### Que s'est-il passé ?
Une tâche de nuit a échoué **chaque nuit pendant deux semaines**. Personne ne l'a su.
### Pourquoi ?
Ma surveillance demandait « est-ce que c'est allumé ? ». Une tâche planifiée n'est ni allumée ni éteinte : elle passe, et elle réussit ou non. Personne ne posait la deuxième question.
### Comment ça marche ?
```schema
Tâche -> + Réussie -> Rien à dire
Tâche -> ! Échouée -> OnFailure -> Message sur le téléphone
```
La cause elle-même tenait en deux signes. Une option acceptait plusieurs valeurs et avalait le texte qui suivait. `--` veut dire : **les options s'arrêtent ici.**
### La vraie commande
```
[Unit]
Description=Sauvegarde de nuit
OnFailure=notify-failure@%n.service
```
- `OnFailure=` : le service à lancer en cas d'échec.
- `%n` : le nom de la tâche, pour savoir laquelle a échoué.
### À dire en entretien
> Je surveille le résultat des tâches planifiées, pas seulement la disponibilité des services. Chaque tâche a une alerte en cas d'échec.

? choix a | Pourquoi la surveillance n'a-t-elle rien vu ?
+ Elle vérifiait les services allumés, pas le résultat des tâches
- Elle était en panne pendant ces deux semaines :: Elle marchait, mais elle posait une autre question.
- La tâche ne laissait aucune trace :: Les erreurs étaient dans le journal. Personne n'avait de raison de le lire.
= « Allumé » et « réussi » sont deux contrôles différents.
? erreur b | Cette tâche peut échouer sans que personne le sache. Que manque-t-il ?
```
[Unit]
Description=Sauvegarde de nuit
[Service]
Type=oneshot
ExecStart=/home/moi/sauvegarde.sh
```
+ La ligne `OnFailure=` dans `[Unit]`
- La ligne `Restart=always` dans `[Service]` :: Relancer sans fin une sauvegarde qui échoue ne prévient personne.
- Un `sleep` avant la commande :: Attendre ne change rien au résultat.
= `OnFailure=` lance un autre service, qui envoie le message.
? choix c | Que veut dire `--` seul dans une commande ?
+ Fin des options : la suite est du texte ou des fichiers
- Un commentaire, comme `#` :: En shell, le commentaire commence par `#`.
- Répéter la dernière option :: Aucune commande ne lit `--` ainsi.
= Utile aussi pour effacer un fichier dont le nom commence par un tiret : `rm -- -fichier`.

## lecon: sauvegarde-restauree | Une sauvegarde qu'on n'a pas restaurée n'existe pas encore
source: homelab, docs/lessons-learned.md, n° 7 et 8
terme: restic = Un outil de sauvegarde qui chiffre, et n'écrit jamais deux fois le même morceau.; 3-2-1 = Trois copies, sur deux supports, dont une hors de la maison.
### Que s'est-il passé ?
J'ai reconstruit tout le serveur dans une machine virtuelle vide, seulement avec mes sauvegardes et mes notes : **3 h 15, et douze manques** trouvés dans la procédure.
### Pourquoi ?
Tant qu'on ne restaure pas, on ne connaît que la moitié de l'histoire : les fichiers partent bien. Un audit a trouvé pire ensuite. Des dossiers créés **après** le script n'étaient dans aucune sauvegarde.
### Comment ça marche ?
```schema
Serveur -> Copie locale -> + Deuxième disque
Copie locale -> + Hors de la maison, chiffrée
```
Chaque copie répond à une peur : l'erreur de manipulation, le disque qui meurt, l'incendie ou le vol.
### La vraie commande
```
restic backup /backup/latest --tag daily
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 2 --prune
restic check --read-data-subset=5%
```
- `forget` choisit les versions à garder.
- `check --read-data-subset` relit vraiment une partie des données.
- Le vrai test reste `restic restore`, puis comparer avec l'original.
### À dire en entretien
> J'applique la règle 3-2-1 et je teste la restauration. J'ai reconstruit mon serveur à partir des sauvegardes en 3 h 15 et corrigé les douze points qui manquaient.

? choix a | Que prouve une sauvegarde qui se termine sans erreur ?
+ Que des fichiers ont été copiés, pas qu'on sait repartir
- Que le serveur peut être reconstruit :: Seule une restauration le montre.
- Que tous les dossiers importants y sont :: Des dossiers créés après le script peuvent manquer.
= La restauration est le test. Le reste est un bon signe.
? situation b | Tu ajoutes une application au serveur. Que fais-tu pour la sauvegarde ?
+ J'ajoute ses données au script, puis je teste leur restauration
- Rien : le script prend tout automatiquement :: Il ne prend que ce qui est écrit dedans.
- J'attends le prochain audit :: Entre-temps, une panne emporte les données.
= La portée d'une sauvegarde vieillit. On la relit à chaque nouveau projet.
? choix c | Dans la règle 3-2-1, que veut dire le 1 ?
+ Une copie hors de la maison
- Une sauvegarde par jour :: La règle parle des copies, pas de la fréquence.
- Un seul outil pour toutes les copies :: Deux outils différents sont même un avantage.
= 3 copies, 2 supports, 1 ailleurs.

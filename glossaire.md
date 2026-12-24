# Glossaire

Le programme `generer.py` lit ces tableaux. Un titre donne le thème, une ligne donne deux questions.

## Linux

| Terme | Sens |
|---|---|
| **systemd** | Le chef d’orchestre de Linux : il démarre les programmes, les relance et les lance à heure fixe. |
| **cron** | Le planificateur historique de Linux : telle commande à telle heure. |
| **SSH** | Une connexion chiffrée au terminal d’une machine distante. |
| **Journal (log)** | Ce qu’un programme écrit pendant qu’il travaille ; le premier endroit où regarder en cas de panne. |
| **Machine virtuelle** | Un ordinateur complet simulé à l’intérieur d’un autre. |
| **KVM** | Le moteur de virtualisation intégré à Linux. |
| **Git** | L’historique de chaque fichier : qui a changé quoi, quand, et comment revenir en arrière. |

## Réseau et sécurité

| Terme | Sens |
|---|---|
| **Réseau privé (VPN)** | Un tunnel chiffré entre mes appareils, invisible depuis Internet. |
| **Tailscale** | Un VPN bâti sur WireGuard qui relie mes appareils sans ouvrir de port sur la box. |
| **Port** | Une porte numérotée d’une machine ; chaque service écoute derrière la sienne. |
| **Pare-feu** | Le gardien qui décide qui peut frapper à quelle porte. |
| **Reverse proxy** | L’accueil unique : il reçoit toutes les demandes et les dirige vers le bon service. |
| **HTTPS** | La connexion chiffrée du web, avec un certificat qui prouve l’identité du site. |
| **DNS** | L’annuaire qui traduit un nom en adresse. |
| **DNS-01** | Une façon de prouver qu’un nom de domaine est à soi en y écrivant un code temporaire. |
| **.env** | Le fichier des secrets, gardé hors de Git. |

## Docker

| Terme | Sens |
|---|---|
| **Conteneur** | Une application enfermée dans sa propre boîte, avec tout ce qu’il lui faut ; si elle tombe, les autres continuent. |
| **Docker** | Le logiciel qui fait tourner les conteneurs. |
| **Docker Compose** | Un fichier texte qui décrit un service : quelle version, quels dossiers, quels accès. |
| **Volume** | Le dossier où un conteneur garde ses données ; il survit quand on recrée le conteneur. |
| **sidecar** | Un petit conteneur attaché à un autre pour lui prêter une fonction, ici son réseau. |

## Sauvegarde et supervision

| Terme | Sens |
|---|---|
| **restic** | Un outil de sauvegarde libre qui chiffre et n’envoie que ce qui a changé. |
| **Déduplication** | Deux morceaux identiques ne sont stockés qu’une fois. |
| **RPO** | La quantité de données qu’on accepte de perdre, comptée en temps. |
| **RTO** | Le temps qu’il faut pour tout remettre en marche. |
| **Métrique** | Une mesure prise régulièrement : température, mémoire, espace disque. |
| **Homme mort** | Le principe est inversé : c’est l’absence de signal qui déclenche l’alerte. |

## Données et web

| Terme | Sens |
|---|---|
| **API** | La porte d’entrée prévue pour les programmes, là où une page est prévue pour les humains. |
| **SQLite** | Une base de données complète dans un seul fichier. |
| **PostgreSQL** | Une base de données libre, utilisée en entreprise. |
| **OCR** | La lecture automatique du texte sur une image ou un papier scanné. |
| **Modèle de langage** | Une IA qui lit et écrit du texte, ici celles de la famille Claude. |
| **token** | L’unité de facturation d’une IA, à peu près un morceau de mot. |
| **410 Gone** | La réponse d’un site qui dit : cette page a été supprimée pour de bon. |
| **Cloudflare Worker** | Un petit programme qui répond depuis les serveurs de Cloudflare, près du visiteur. |

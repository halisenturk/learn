# learn

Une petite application pour apprendre à partir de mes propres projets. Elle explique d'abord (une leçon de deux minutes sur quelque chose qui
s'est vraiment passé sur mon serveur), puis elle interroge, et repose chaque question après 1, 3, 7 et 14 jours.

![Accueil, leçon, réponse expliquée](docs/screens.png)

## Pourquoi elle a changé

La première version transformait un glossaire en questions. Je l'ai utilisée, puis j'ai regardé mes résultats : **environ la moitié de mes
réponses étaient fausses.** Un quiz n'enseigne pas, il mesure. J'ai donc inversé l'ordre : *expliquer d'abord, demander ensuite.*

## Comment ça marche

- **Une leçon, cinq parties :** ce qui s'est passé, pourquoi, comment ça marche, la vraie commande ligne par ligne, et comment le dire en entretien.
- **Six sortes de questions :** choisir, compléter la commande, trouver l'erreur, remettre dans l'ordre, « que ferais-tu ? », et une question d'entretien à voix haute.
- **Une erreur s'explique :** pourquoi cette réponse-là est fausse, avec un bouton pour revoir la leçon.
- **Cinq boîtes (méthode de Leitner).** Une bonne réponse fait monter la question, une erreur la renvoie à la première boîte.
- **Pas de question avant la leçon,** et trois questions de vocabulaire au plus dans une série mélangée.

## Essayer

```bash
mkdir -p donnees            # à créer avant, sinon Docker le crée au nom de root
docker compose up -d --build
```

Puis ouvrir http://localhost:8000. Pour ajouter une leçon : l'écrire dans `lecons/` ([format](lecons/FORMAT.txt)), lancer `python3 generer.py`, reconstruire.

## Choix et limites

- **Pas de compte ni de mot de passe.** L'application est prévue pour une personne, derrière un réseau privé.
- **SQLite suffit** pour un seul utilisateur, et la sauvegarde se réduit à un fichier.
- Le programme ne tourne pas en administrateur dans son conteneur.
- Cette version contient 6 leçons, tirées de mes articles publics. La mienne en a 84, sur tous mes projets, et elles restent privées.

## Comment c'est fait

Je travaille avec Claude Code, une IA qui a écrit une grande partie du code et préparé les leçons. J'ai fixé le besoin et les règles, j'ai vécu
les histoires, et je l'utilise pour réviser.

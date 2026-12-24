# learn

Une petite application de révision : elle transforme un glossaire en questions, et repose chaque question au bon moment.

Je l'ai faite pour apprendre le vocabulaire de mon propre serveur. Les applications de cartes mémoire existent, mais elles ne connaissent pas mes notes.

*English: a small spaced-repetition quiz (FastAPI, SQLite, one HTML page) generated from a glossary. Interface and comments are in French.*

## Comment ça marche

```mermaid
flowchart LR
  G[glossaire.md] --> P[generer.py]
  M[questions-main.json] --> P
  P --> Q[questions.json]
  Q --> A[FastAPI]
  A <--> S[(SQLite : progression)]
  A --> N[Une page web]
```

- **Deux questions par terme** : du mot vers le sens, puis du sens vers le mot. Si le mot apparaît dans sa définition, il est masqué.
- **Les mauvaises réponses viennent du même thème.** On apprend à distinguer, pas à éliminer.
- **Cinq boîtes (méthode de Leitner).** Une bonne réponse fait monter la question, une erreur la renvoie à la première boîte. Elle revient le jour même, puis après 1, 3, 7 et 14 jours.

## Essayer

```bash
mkdir -p donnees            # à créer avant, sinon Docker le crée au nom de root
docker compose up -d --build
```

Puis ouvrir http://localhost:8000. Pour changer les questions : modifier `glossaire.md`, lancer `python3 generer.py`, reconstruire.

## Choix et limites

- **Pas de compte ni de mot de passe.** L'application est prévue pour une personne, derrière un réseau privé. Elle n'est pas faite pour être exposée sur Internet.
- **SQLite suffit** pour un seul utilisateur, et la sauvegarde se réduit à un fichier.
- Le programme ne tourne pas en administrateur dans son conteneur.
- Cette version contient un glossaire court. La mienne lit mes notes, qui restent privées.

## Comment c'est fait

Je travaille avec Claude Code, une IA qui a écrit une grande partie du code. J'ai fixé le besoin et les règles, et je l'utilise pour réviser.

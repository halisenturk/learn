# learn — spaced-repetition quiz generated from my own notes

A small review app: it turns a glossary into questions and asks each one again at the right time.
I built it to learn the vocabulary of my own home server ([homelab](https://github.com/halisenturk/homelab)):
flash-card apps exist, but they don't know my notes. *Interface and comments are in French.* [Version française →](README.fr.md)

> **Built with Claude Code.** An AI coding assistant wrote much of the code; I set the needs and the rules, and I use it to revise.

```mermaid
flowchart LR
  G[glossaire.md] --> P[generer.py]
  M[questions-main.json<br/>hand-written questions] --> P
  P --> Q[questions.json]
  Q --> A[FastAPI]
  A <--> S[(SQLite: progress)]
  A --> N[One web page, installable on a phone]
```

- **Two questions per term:** word → meaning, then meaning → word. If the word appears in its own definition, it is masked.
- **Wrong answers come from the same topic,** so you learn to tell close things apart instead of eliminating nonsense.
- **Five boxes (Leitner system).** A right answer moves the question up, a mistake sends it back to box 1.
  It comes back the same day, then after 1, 3, 7 and 14 days.

## Try it

```bash
mkdir -p donnees            # create it first, otherwise Docker creates it owned by root
docker compose up -d --build
```

Open http://localhost:8000. To change the questions: edit `glossaire.md`, run `python3 generer.py`, rebuild.

## Choices and limits

- **No accounts, no passwords.** One user, behind a private network (Tailscale). Not meant to be exposed to the internet.
- **SQLite is enough** for one user, and the backup is a single file (copied with SQLite's backup API in the nightly job).
- The app does not run as root in its container.
- This public version ships a short glossary. Mine reads my private notes.

## License
MIT

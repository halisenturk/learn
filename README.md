# learn — short lessons from my own projects, then questions at the right time

A small learning app for one person. It explains first (a two-minute lesson about something that really happened on my server),
then asks, and asks again after 1, 3, 7 and 14 days. *Interface, lessons and comments are in French.* [Version française →](README.fr.md)

![Home page, a lesson, an answer with its explanation](docs/screens.png)

> **Built with Claude Code.** An AI coding assistant wrote much of the code and drafted the lessons; I set the needs and the rules,
> I lived through the stories, and I use it to revise.

## Why it changed

The first version turned a glossary into a quiz. I used it, then looked at my results: **about half of my answers were wrong.**
A quiz does not teach, it measures. So the order was reversed: *explain first, ask later.* A question from a lesson never appears before that
lesson is finished, and vocabulary is limited to three questions in a mixed round.

```mermaid
flowchart LR
  L[lecons/*.md<br/>lessons and their questions] --> P[generer.py]
  G[glossaire.md] --> P
  M[questions-main.json] --> P
  P --> Q[questions.json + lecons.json]
  Q --> A[FastAPI]
  A <--> S[(SQLite: progress)]
  A --> N[One web page, installable on a phone]
```

## What a lesson looks like

1. **What happened?** a real event · 2. **Why?** · 3. **How does it work?** a small diagram or a table
4. **The real command,** explained line by line · 5. **How to say it in a job interview** · then three or more questions

- **Six kinds of questions:** choose, complete the command, find the mistake, put in order, "what would you do?", and an interview question
  you answer aloud and grade yourself.
- **A wrong answer explains itself:** why *that* choice is wrong, and a button that reopens the lesson.
- **Five boxes (Leitner system).** A right answer moves a question up, a mistake sends it back to box 1.
- **Search** in lessons and terms, without caring about accents.

## Try it

```bash
mkdir -p donnees            # create it first, otherwise Docker creates it owned by root
docker compose up -d --build
```

Open http://localhost:8000. To add a lesson, write it in `lecons/` ([format](lecons/FORMAT.txt)), run `python3 generer.py`, rebuild.
Progress survives, because identifiers come from names and never from positions.

Tests (content and rules, on a temporary database):

```bash
docker run --rm -v "$PWD":/src:ro -w /src -e PYTHONDONTWRITEBYTECODE=1 learn-learn python -m unittest discover -s test
```

## Choices and limits

- **No accounts, no passwords.** One user, behind a private network (Tailscale). Not meant to be exposed to the internet.
- **The lesson format is a tiny Markdown,** escaped when it is built, so the page never inserts raw text as HTML.
- **SQLite is enough** for one user, and the backup is a single file.
- The app does not run as root in its container.
- This public version has 6 lessons, all from the [homelab](https://github.com/halisenturk/homelab) write-ups. Mine has 84, about all my
  projects, and they stay private.

## License
MIT

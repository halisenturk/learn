#!/usr/bin/env python3
"""Fabrique la banque de questions : glossaire.md + questions-main.json -> app/questions.json

À relancer quand le glossaire change :  python3 generer.py
L'identifiant d'une question vient du nom du terme : la progression survit à une mise à jour du glossaire.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ICI = Path(__file__).resolve().parent


def identifiant(terme: str) -> str:
    sans_accent = unicodedata.normalize("NFKD", terme).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sans_accent.lower()).strip("-")


def masquer(sens: str, terme: str) -> str:
    """La réponse ne doit pas apparaître dans la question."""
    morceaux = {m.strip() for m in re.split(r"\s*/\s*|\s*\(|\)", terme) if len(m.strip()) >= 3}
    for m in sorted(morceaux, key=len, reverse=True):
        sens = re.sub(re.escape(m), "___", sens, flags=re.IGNORECASE)
    return sens


def du_glossaire() -> list[dict]:
    termes, theme = {}, None
    for ligne in (ICI / "glossaire.md").read_text(encoding="utf-8").splitlines():
        if ligne.startswith("## "):
            theme = ligne[3:].strip()
        elif (m := re.match(r"^\|\s*\*\*(.+?)\*\*\s*\|\s*(.+?)\s*\|\s*$", ligne)) and theme:
            termes[identifiant(m[1])] = {"terme": m[1], "sens": m[2], "theme": theme}
    questions = []
    for cle, t in termes.items():
        questions.append({"id": f"t:{cle}:sens", "type": "terme-sens", **t})
        questions.append({"id": f"t:{cle}:nom", "type": "sens-terme", "masque": masquer(t["sens"], t["terme"]), **t})
    return questions


def main() -> None:
    questions = du_glossaire()
    questions += [{**q, "type": "choix"} for q in json.loads((ICI / "questions-main.json").read_text(encoding="utf-8"))]
    ids = [q["id"] for q in questions]
    if len(ids) != len(set(ids)):
        sys.exit("Erreur : deux questions ont le même identifiant")
    (ICI / "app/questions.json").write_text(json.dumps(questions, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(questions)} questions")


if __name__ == "__main__":
    main()

"""Learn : des questions tirées de mes notes, avec la méthode de Leitner. Une seule personne, dans un réseau privé."""
import json
import os
import random
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ICI = Path(__file__).resolve().parent
BASE = os.environ.get("LEARN_DB", "/donnees/learn.db")
FUSEAU = ZoneInfo(os.environ.get("TZ", "Europe/Paris"))
QUESTIONS_PAR_PARTIE = 10
# Boîte -> nombre de jours avant de reposer la question. Une erreur renvoie à la boîte 1.
DELAI = {1: 0, 2: 1, 3: 3, 4: 7, 5: 14}
XP_REPONSE, XP_PARTIE = 10, 20

QUESTIONS: dict[str, dict] = {q["id"]: q for q in json.loads((ICI / "questions.json").read_text(encoding="utf-8"))}

app = FastAPI(title="Learn")


def aujourdhui() -> date:
    return datetime.now(FUSEAU).date()


@contextmanager
def connexion():
    con = sqlite3.connect(BASE)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


with connexion() as c:
    c.execute("PRAGMA journal_mode=WAL")  # permet de lire pendant une écriture
    c.execute("""CREATE TABLE IF NOT EXISTS boites (
        question_id TEXT PRIMARY KEY, boite INTEGER NOT NULL, justes INTEGER DEFAULT 0, fausses INTEGER DEFAULT 0,
        derniere TEXT, prochaine TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS jours (
        jour TEXT PRIMARY KEY, xp INTEGER DEFAULT 0, parties INTEGER DEFAULT 0,
        justes INTEGER DEFAULT 0, fausses INTEGER DEFAULT 0)""")


def avec_choix(q: dict) -> dict:
    """Prépare une question pour l'écran : le texte, quatre réponses mélangées, la position de la bonne."""
    if q["type"] == "choix":
        texte, juste, fausses = q["question"], q["choix"][0], q["choix"][1:]
        explication = q.get("explication", "")
    else:
        # Les mauvaises réponses viennent du même thème : on apprend à distinguer, pas à éliminer
        autres = [x for x in QUESTIONS.values() if x["type"] == "terme-sens" and x["terme"] != q["terme"]]
        voisins = [x for x in autres if x["theme"] == q["theme"]]
        tirage = random.sample(voisins if len(voisins) >= 3 else autres, 3)
        if q["type"] == "terme-sens":
            texte, juste, fausses = f"Que veut dire « {q['terme']} » ?", q["sens"], [x["sens"] for x in tirage]
        else:
            texte, juste, fausses = f"Quel est ce terme ? « {q['masque']} »", q["terme"], [x["terme"] for x in tirage]
        explication = f"{q['terme']} : {q['sens']}"
    choix = [juste, *fausses]
    random.shuffle(choix)
    return {"id": q["id"], "theme": q["theme"], "question": texte, "choix": choix,
            "juste": choix.index(juste), "explication": explication}


@app.get("/health")
def health():
    return {"ok": True, "questions": len(QUESTIONS)}


@app.get("/api/partie")
def partie(theme: str | None = None):
    """Dix questions : d'abord celles à revoir (boîtes basses en premier), puis des nouvelles, puis les plus proches."""
    candidates = [q for q in QUESTIONS.values() if not theme or q["theme"] == theme]
    if not candidates:
        raise HTTPException(404, "Aucune question dans ce thème")
    with connexion() as c:
        boites = {r["question_id"]: r for r in c.execute("SELECT * FROM boites")}
    jour = aujourdhui().isoformat()
    a_revoir, nouvelles, en_attente = [], [], []
    for q in candidates:
        b = boites.get(q["id"])
        if b is None:
            nouvelles.append(q)
        elif b["prochaine"] <= jour:
            a_revoir.append((b["boite"], random.random(), q))
        else:
            en_attente.append((b["prochaine"], b["boite"], random.random(), q))
    a_revoir.sort(key=lambda x: x[:2])
    random.shuffle(nouvelles)
    en_attente.sort(key=lambda x: x[:3])
    # Au moins trois nouvelles questions par partie, même quand les révisions s'accumulent
    selection = [x[2] for x in a_revoir[: QUESTIONS_PAR_PARTIE - min(3, len(nouvelles))]]
    selection += nouvelles[: QUESTIONS_PAR_PARTIE - len(selection)]
    selection += [x[3] for x in en_attente[: QUESTIONS_PAR_PARTIE - len(selection)]]
    # Les deux sens d'un même terme ne tombent pas dans la même partie
    uniques, vus = [], set()
    for q in selection:
        cle = q.get("terme", q["id"])
        if cle not in vus:
            vus.add(cle)
            uniques.append(q)
    random.shuffle(uniques)
    return {"questions": [avec_choix(q) for q in uniques]}


class Reponse(BaseModel):
    question_id: str
    juste: bool


@app.post("/api/reponse")
def reponse(r: Reponse):
    if r.question_id not in QUESTIONS:
        raise HTTPException(404, "Question inconnue")
    jour = aujourdhui()
    with connexion() as c:
        ligne = c.execute("SELECT boite FROM boites WHERE question_id=?", (r.question_id,)).fetchone()
        avant = ligne["boite"] if ligne else 0
        apres = min(5, (avant or 1) + 1) if r.juste else 1
        prochaine = (jour + timedelta(days=DELAI[apres])).isoformat()
        c.execute("""INSERT INTO boites (question_id, boite, justes, fausses, derniere, prochaine) VALUES (?,?,?,?,?,?)
            ON CONFLICT(question_id) DO UPDATE SET boite=excluded.boite, justes=justes+excluded.justes,
            fausses=fausses+excluded.fausses, derniere=excluded.derniere, prochaine=excluded.prochaine""",
                  (r.question_id, apres, int(r.juste), int(not r.juste), jour.isoformat(), prochaine))
        c.execute("""INSERT INTO jours (jour, xp, justes, fausses) VALUES (?,?,?,?)
            ON CONFLICT(jour) DO UPDATE SET xp=xp+excluded.xp, justes=justes+excluded.justes,
            fausses=fausses+excluded.fausses""",
                  (jour.isoformat(), XP_REPONSE if r.juste else 0, int(r.juste), int(not r.juste)))
    return {"boite": apres, "avant": avant}


@app.post("/api/partie-finie")
def partie_finie():
    with connexion() as c:
        c.execute("""INSERT INTO jours (jour, xp, parties) VALUES (?,?,1)
            ON CONFLICT(jour) DO UPDATE SET xp=xp+excluded.xp, parties=parties+1""",
                  (aujourdhui().isoformat(), XP_PARTIE))
    return etat()


@app.get("/api/etat")
def etat():
    jour = aujourdhui()
    with connexion() as c:
        jours = {r["jour"]: dict(r) for r in c.execute("SELECT * FROM jours")}
        boites = {r["question_id"]: r["boite"] for r in c.execute("SELECT question_id, boite FROM boites")}
        a_revoir = c.execute("SELECT COUNT(*) FROM boites WHERE prochaine<=?", (jour.isoformat(),)).fetchone()[0]
    # Série : jours consécutifs avec au moins une partie, à partir d'aujourd'hui (ou d'hier si rien encore)
    j = jour if jours.get(jour.isoformat(), {}).get("parties") else jour - timedelta(days=1)
    serie = 0
    while jours.get(j.isoformat(), {}).get("parties"):
        serie += 1
        j -= timedelta(days=1)
    themes: dict[str, dict] = {}
    for q in QUESTIONS.values():
        t = themes.setdefault(q["theme"], {"theme": q["theme"], "total": 0, "vues": 0, "sues": 0})
        t["total"] += 1
        if q["id"] in boites:
            t["vues"] += 1
            t["sues"] += boites[q["id"]] >= 3
    b = jours.get(jour.isoformat(), {})
    return {"xp": sum(x["xp"] for x in jours.values()), "serie": serie,
            "aujourdhui": {"xp": b.get("xp", 0), "parties": b.get("parties", 0)},
            "a_revoir": a_revoir, "total": len(QUESTIONS), "sues": sum(1 for v in boites.values() if v >= 3),
            "themes": sorted(themes.values(), key=lambda t: t["theme"])}


@app.get("/")
def index():
    return FileResponse(ICI / "static/index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=ICI / "static"), name="static")

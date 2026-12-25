"""learn : des leçons courtes, puis des questions qui reviennent au bon moment (boîtes de Leitner). Un seul utilisateur, réseau privé."""
import json
import os
import random
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ICI = Path(__file__).resolve().parent
DB = os.environ.get("LEARN_DB", "/donnees/learn.db")
TZ = ZoneInfo(os.environ.get("TZ", "Europe/Paris"))
TAILLE_SERIE = 10
# Boîte -> nombre de jours avant de reposer la question. Une erreur renvoie en boîte 1.
DELAIS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 14}
XP_JUSTE, XP_SERIE = 10, 20
MAX_TERMES = 3   # au plus tant de questions de vocabulaire dans une série mélangée
PLACES_NEUVES = 3       # places gardées pour les nouvelles questions

QUESTIONS: dict[str, dict] = {s["id"]: s for s in json.loads((ICI / "questions.json").read_text(encoding="utf-8"))}
SECTIONS: list[dict] = json.loads((ICI / "lecons.json").read_text(encoding="utf-8"))
LECONS: dict[str, dict] = {d["id"]: d for b in SECTIONS for d in b["lecons"]}
SECTION: dict[str, dict] = {b["id"]: b for b in SECTIONS}

app = FastAPI(title="learn")


def aujourdhui() -> date:
    return datetime.now(TZ).date()


@contextmanager
def connexion():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


with connexion() as c:
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("""CREATE TABLE IF NOT EXISTS boite (
        question_id TEXT PRIMARY KEY, boite INTEGER NOT NULL, juste INTEGER DEFAULT 0, faux INTEGER DEFAULT 0,
        dernier TEXT, suivant TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS journal (
        date_jour TEXT PRIMARY KEY, xp INTEGER DEFAULT 0, series INTEGER DEFAULT 0, juste INTEGER DEFAULT 0, faux INTEGER DEFAULT 0)""")
    c.execute("CREATE TABLE IF NOT EXISTS lecon (lecon_id TEXT PRIMARY KEY, premiere TEXT, dernier TEXT, fois INTEGER DEFAULT 0)")


def est_terme(s: dict) -> bool:
    return s["type"] in ("terme-sens", "sens-terme")


def lecons_finies(c) -> set[str]:
    return {r["lecon_id"] for r in c.execute("SELECT lecon_id FROM lecon")} & LECONS.keys()


def preparer(s: dict) -> dict:
    """La question telle que la page l'affiche, réponses mélangées. Les questions des leçons sont déjà en HTML (champ html)."""
    d = LECONS.get(s.get("lecon", ""))
    commun = {"id": s["id"], "theme": s["theme"], "type": s["type"], "source": s.get("source", ""),
             "lecon": d and {"id": d["id"], "titre": d["titre"]}}
    if s["id"].startswith("s:"):
        commun |= {"html": True, "question": s["question"], "explication": s["explication"]}
        if s["type"] == "entretien":
            return commun
        if s["type"] == "ordonner":
            ordre = list(range(len(s["etapes"])))
            while ordre == sorted(ordre):
                random.shuffle(ordre)
            return commun | {"etapes": [s["etapes"][i] for i in ordre], "ordre": ordre}
        paires = list(enumerate(zip(s["choix"], s["raisons"])))
        random.shuffle(paires)
        return commun | {"choix": [x[1][0] for x in paires], "raisons": [x[1][1] for x in paires],
                        "juste": next(i for i, x in enumerate(paires) if x[0] == 0)}
    if s["type"] == "choix-simple":
        question, juste, erreurs = s["question"], s["choix"][0], s["choix"][1:]
        explication = s.get("explication", "")
    else:
        reserve = [x for x in QUESTIONS.values() if x["type"] == "terme-sens" and x["terme"] != s["terme"]]
        proches = [x for x in reserve if x["theme"] == s["theme"]]
        choisies = random.sample(proches, 3) if len(proches) >= 3 else random.sample(reserve, 3)
        if s["type"] == "terme-sens":
            question = f"Que veut dire « {s['terme']} » ?"
            juste, erreurs = s["sens"], [x["sens"] for x in choisies]
        else:
            question = f"Quel est ce terme ? « {s['masque']} »"
            juste, erreurs = s["terme"], [x["terme"] for x in choisies]
        explication = f"{s['terme']} : {s['sens']}"
    choix = [juste, *erreurs]
    random.shuffle(choix)
    return commun | {"html": False, "question": question, "choix": choix, "juste": choix.index(juste), "explication": explication}


@app.get("/health")
def health():
    return {"ok": True, "question": len(QUESTIONS), "lecon": len(LECONS)}


@app.get("/api/serie")
def serie(theme: str | None = None, section: str | None = None):
    """10 questions : d'abord celles qui sont dues (petite boîte en premier), puis les nouvelles, puis les plus proches.
    Une question de leçon n'arrive jamais avant la fin de sa leçon : expliquer d'abord, demander ensuite."""
    with connexion() as c:
        boites = {r["question_id"]: r for r in c.execute("SELECT * FROM boite")}
        finies = lecons_finies(c)
    candidates = [s for s in QUESTIONS.values() if not s["id"].startswith("s:") or s["lecon"] in finies or s["id"] in boites]
    if section:
        candidates = [s for s in candidates if s.get("section") == section]
    elif theme:
        candidates = [s for s in candidates if s["theme"] == theme and not s["id"].startswith("s:")]
    if not candidates:
        raise HTTPException(404, "Rien à demander ici pour l'instant. Termine d'abord une leçon.")
    jour = aujourdhui().isoformat()
    dues, neuves, attente = [], [], []
    for s in candidates:
        k = boites.get(s["id"])
        if k is None:
            neuves.append(s)
        elif k["suivant"] <= jour:
            dues.append((k["boite"], random.random(), s))
        else:
            attente.append((k["suivant"], k["boite"], random.random(), s))
    dues.sort(key=lambda x: x[:2])
    random.shuffle(neuves)
    neuves.sort(key=lambda s: (not s["id"].startswith("s:"), est_terme(s)))   # nouvelles : leçons, puis pratique, puis vocabulaire
    attente.sort(key=lambda x: x[:3])
    v, b = [x[2] for x in dues], [x[3] for x in attente]
    # Même avec beaucoup de retard, chaque série garde de la place pour du nouveau
    premiere = TAILLE_SERIE - min(PLACES_NEUVES, len(neuves))
    melange = not (theme or section)
    choisies, vues, terme = [], set(), 0

    def ajouter(groupe, limite, max_termes):
        nonlocal terme
        for s in groupe:
            cle = s.get("terme", s["id"])   # pas les deux sens du même terme dans une série
            if len(choisies) >= limite or cle in vues or (est_terme(s) and terme >= max_termes):
                continue
            vues.add(cle)
            terme += est_terme(s)
            choisies.append(s)

    limite = MAX_TERMES if melange else TAILLE_SERIE
    ajouter(v, premiere, limite)
    ajouter(neuves, TAILLE_SERIE, limite)
    ajouter(v, TAILLE_SERIE, limite)
    ajouter(b, TAILLE_SERIE, limite)
    for groupe in (v, neuves, b):                  # s'il en manque encore, la limite de vocabulaire tombe : toujours 10 questions
        ajouter(groupe, TAILLE_SERIE, TAILLE_SERIE)
    random.shuffle(choisies)
    return {"questions": [preparer(s) for s in choisies]}


def resume_lecon(d: dict, finies: set[str]) -> dict:
    return {"id": d["id"], "titre": d["titre"], "minutes": d["minutes"], "finie": d["id"] in finies, "section": d["section"]}


@app.get("/api/section/{section_id}")
def lire_section(section_id: str):
    b = SECTION.get(section_id)
    if not b:
        raise HTTPException(404, "Section inconnue")
    with connexion() as c:
        finies = lecons_finies(c)
    return {"id": b["id"], "nom": b["nom"], "icone": b["icone"], "resume": b["resume"],
            "lecons": [resume_lecon(d, finies) for d in b["lecons"]]}


@app.get("/api/lecon/{lecon_id}")
def lire_lecon(lecon_id: str):
    d = LECONS.get(lecon_id)
    if not d:
        raise HTTPException(404, "Leçon inconnue")
    b = SECTION[d["section"]]
    with connexion() as c:
        finies = lecons_finies(c)
    ordre = [x["id"] for x in b["lecons"]]
    k = ordre.index(lecon_id)
    return {**resume_lecon(d, finies), "section": {"id": b["id"], "nom": b["nom"], "icone": b["icone"]}, "no": k + 1, "total": len(ordre),
            "precedent": ordre[k - 1] if k else None, "suivant": ordre[k + 1] if k + 1 < len(ordre) else None,
            "source": d["source"], "termes": d["termes"], "parties": d["parties"],
            "questions": [preparer(QUESTIONS[q]) for q in d["questions"]]}


def simplifier(texte: str) -> str:
    texte = re.sub(r"<[^>]+>", " ", texte)
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()


INDEX = [(d, simplifier(d["titre"]), simplifier(" ".join(t["nom"] for t in d["termes"])), simplifier(" ".join(p["html"] for p in d["parties"])))
         for d in LECONS.values()]
TERMES: dict[str, dict] = {}
for _s in QUESTIONS.values():
    if _s["type"] == "terme-sens":
        TERMES[simplifier(_s["terme"])] = {"nom": _s["terme"], "sens": _s["sens"], "lecon": _s.get("lecon")}
for _d in LECONS.values():
    for _t in _d["termes"]:
        TERMES.setdefault(simplifier(_t["nom"]), {**_t, "lecon": _d["id"]})


@app.get("/api/chercher")
def chercher(q: str = ""):
    """Recherche sans accents : d'abord dans les titres, puis dans les termes, puis dans le texte."""
    mots = simplifier(q).split()
    if not mots:
        return {"lecons": [], "termes": sorted(TERMES.values(), key=lambda t: simplifier(t["nom"]).lstrip(" -/."))}
    trouvees = []
    for d, titre, terme, texte in INDEX:
        points = [3 if k in titre else 2 if k in terme else 1 if k in texte else 0 for k in mots]
        if all(points):
            trouvees.append((-sum(points), d))
    trouvees.sort(key=lambda x: x[0])
    termes = [(not a.startswith(mots[0]), a, t) for a, t in TERMES.items()
                if all(k in a or k in simplifier(t["sens"]) for k in mots)]
    termes.sort(key=lambda x: (not any(k in x[1] for k in mots), *x[:2]))
    with connexion() as c:
        finies = lecons_finies(c)
    return {"lecons": [resume_lecon(d, finies) | {"section_nom": SECTION[d["section"]]["nom"]} for _, d in trouvees[:20]],
            "termes": [t for _, _, t in termes[:20]]}


class Reponse(BaseModel):
    question_id: str
    juste: bool


@app.post("/api/reponse")
def repondre(c_: Reponse):
    if c_.question_id not in QUESTIONS:
        raise HTTPException(404, "Question inconnue")
    jour = aujourdhui()
    with connexion() as c:
        r = c.execute("SELECT boite FROM boite WHERE question_id=?", (c_.question_id,)).fetchone()
        avant = r["boite"] if r else 0
        nouvelle = min(5, (avant or 1) + 1) if c_.juste else 1
        suivant = (jour + timedelta(days=DELAIS[nouvelle])).isoformat()
        c.execute("""INSERT INTO boite (question_id, boite, juste, faux, dernier, suivant) VALUES (?,?,?,?,?,?)
            ON CONFLICT(question_id) DO UPDATE SET boite=excluded.boite, juste=juste+excluded.juste,
            faux=faux+excluded.faux, dernier=excluded.dernier, suivant=excluded.suivant""",
                  (c_.question_id, nouvelle, int(c_.juste), int(not c_.juste), jour.isoformat(), suivant))
        c.execute("""INSERT INTO journal (date_jour, xp, juste, faux) VALUES (?,?,?,?)
            ON CONFLICT(date_jour) DO UPDATE SET xp=xp+excluded.xp, juste=juste+excluded.juste, faux=faux+excluded.faux""",
                  (jour.isoformat(), XP_JUSTE if c_.juste else 0, int(c_.juste), int(not c_.juste)))
    return {"boite": nouvelle, "precedente": avant}


class FinSerie(BaseModel):
    lecon: str | None = None


@app.post("/api/fin-serie")
def fin_serie(t: FinSerie):
    """Fin d'une série ou d'une leçon. Une leçon finie ouvre ses questions aux révisions."""
    if t.lecon and t.lecon not in LECONS:
        raise HTTPException(404, "Leçon inconnue")
    with connexion() as c:
        if t.lecon:
            jour = aujourdhui().isoformat()
            c.execute("""INSERT INTO lecon (lecon_id, premiere, dernier, fois) VALUES (?,?,?,1)
                ON CONFLICT(lecon_id) DO UPDATE SET dernier=excluded.dernier, fois=fois+1""", (t.lecon, jour, jour))
        c.execute("""INSERT INTO journal (date_jour, xp, series) VALUES (?,?,1)
            ON CONFLICT(date_jour) DO UPDATE SET xp=xp+excluded.xp, series=series+1""", (aujourdhui().isoformat(), XP_SERIE))
    return etat()


@app.get("/api/etat")
def etat():
    with connexion() as c:
        jours = {r["date_jour"]: dict(r) for r in c.execute("SELECT * FROM journal")}
        # Les boîtes de questions supprimées ne comptent pas
        lignes = [r for r in c.execute("SELECT question_id, boite, suivant FROM boite") if r["question_id"] in QUESTIONS]
        boites = {r["question_id"]: r["boite"] for r in lignes}
        finies = lecons_finies(c)
        dernieres_lecons = c.execute("SELECT lecon_id FROM lecon ORDER BY dernier DESC, rowid DESC").fetchall()
        finies_aujourdhui = c.execute("SELECT COUNT(*) FROM lecon WHERE premiere=?", (aujourdhui().isoformat(),)).fetchone()[0]
    jour = aujourdhui()
    # Jours de suite, à partir d'aujourd'hui (ou d'hier si rien n'est encore fait)
    g = jour if jours.get(jour.isoformat(), {}).get("series") else jour - timedelta(days=1)
    suite = 0
    while jours.get(g.isoformat(), {}).get("series"):
        suite += 1
        g -= timedelta(days=1)
    themes: dict[str, dict] = {}
    for s in QUESTIONS.values():
        if s["id"].startswith("s:"):
            continue
        k = themes.setdefault(s["theme"], {"theme": s["theme"], "total": 0, "vues": 0, "acquises": 0})
        k["total"] += 1
        if s["id"] in boites:
            k["vues"] += 1
            k["acquises"] += boites[s["id"]] >= 3
    dues = sum(r["suivant"] <= jour.isoformat() for r in lignes)
    b = jours.get(jour.isoformat(), {})
    # Leçon suivante : rester dans la section de la dernière leçon, sinon la première qui n'est pas finie
    derniere_section = next((LECONS[r["lecon_id"]]["section"] for r in dernieres_lecons if r["lecon_id"] in LECONS), None)
    rangees = sorted(LECONS.values(), key=lambda d: d["section"] != derniere_section)
    suivante = next((d for d in rangees if d["id"] not in finies), None)
    return {
        "lecon": {"total": len(LECONS), "finies": len(finies), "aujourdhui": finies_aujourdhui,
                 "suivante": suivante and resume_lecon(suivante, finies) | {"section_nom": SECTION[suivante["section"]]["nom"],
                                                                         "icone": SECTION[suivante["section"]]["icone"]}},
        "sections": [{"id": x["id"], "nom": x["nom"], "icone": x["icone"], "resume": x["resume"], "total": len(x["lecons"]),
                      "finies": sum(d["id"] in finies for d in x["lecons"])} for x in SECTIONS],
        "xp": sum(x["xp"] for x in jours.values()),
        "suite": suite,
        "aujourdhui": {"xp": b.get("xp", 0), "series": b.get("series", 0), "juste": b.get("juste", 0), "faux": b.get("faux", 0)},
        "a_revoir": dues,
        "total_questions": len(QUESTIONS),
        "acquises": sum(1 for v in boites.values() if v >= 3),
        "themes": sorted(themes.values(), key=lambda k: k["theme"]),
    }


@app.get("/")
def index():
    return FileResponse(ICI / "static/index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=ICI / "static"), name="static")

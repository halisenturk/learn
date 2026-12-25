#!/usr/bin/env python3
"""Fabrique le contenu : lecons/*.md + glossaire.md + questions-main.json -> app/questions.json + app/lecons.json

À relancer quand une leçon ou le glossaire change :  python3 generer.py
Puis reconstruire l'image :                          docker compose up -d --build

L'identifiant d'une question vient du nom du terme, ou de sa leçon et de sa lettre : la progression survit aux mises à jour.
Le format des leçons est décrit dans lecons/FORMAT.txt
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

ICI = Path(__file__).resolve().parent
GLOSSAIRE = ICI / "glossaire.md"
QUESTIONS_MAIN = ICI / "questions-main.json"
SORTIE = ICI / "app/questions.json"
SORTIE_LECONS = ICI / "app/lecons.json"

TYPES_CHOIX = {"choix", "completer", "erreur", "situation"}


def identifiant(terme: str) -> str:
    sans_accent = unicodedata.normalize("NFKD", terme).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sans_accent.lower()).strip("-")


def masquer(sens: str, terme: str) -> str:
    """La réponse ne doit pas apparaître dans la question."""
    parties = re.split(r"\s*/\s*|\s*\(|\)", terme)
    for p in sorted({p.strip() for p in parties if len(p.strip()) >= 3}, key=len, reverse=True):
        sens = re.sub(re.escape(p), "___", sens, flags=re.IGNORECASE)
    return sens


def du_glossaire() -> list[dict]:
    termes: dict[str, dict] = {}
    theme = None
    for ligne in GLOSSAIRE.read_text(encoding="utf-8").splitlines():
        if ligne.startswith("## "):
            theme = ligne[3:].strip()
            continue
        m = re.match(r"^\|\s*\*\*(.+?)\*\*\s*\|\s*(.+?)\s*\|\s*$", ligne)
        if not m or theme is None:
            continue
        terme, sens = m.group(1), m.group(2)
        termes[identifiant(terme)] = {"terme": terme, "sens": sens, "theme": theme}
    questions = []
    for k, t in termes.items():
        commun = {"theme": t["theme"], "terme": t["terme"], "sens": t["sens"], "source": "glossaire"}
        questions.append({"id": f"t:{k}:sens", "type": "terme-sens", **commun})
        questions.append({"id": f"t:{k}:nom", "type": "sens-terme", "masque": masquer(t["sens"], t["terme"]), **commun})
    return questions


# --- Leçons -----------------------------------------------------------------------------------------

def en_ligne(m: str) -> str:
    """Dans une ligne : `code` et **gras**. Tout le reste est échappé."""
    parties = re.split(r"(`[^`]+`)", m)
    sortie = []
    for p in parties:
        if len(p) > 2 and p.startswith("`") and p.endswith("`"):
            sortie.append(f"<code>{html.escape(p[1:-1])}</code>")
        else:
            sortie.append(re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(p, quote=False)))
    return "".join(sortie)


def schema(lignes: list[str]) -> str:
    """```schema : une ligne = des blocs reliés par des flèches. + en vert, ! en rouge."""
    sortie = []
    for s in lignes:
        if not s.strip():
            continue
        boites = []
        for k in s.split("->"):
            k = k.strip()
            classe = {"+": " bien", "!": " mal"}.get(k[:1], "")
            boites.append(f'<span class="bloc{classe}">{en_ligne(k[1:].strip() if classe else k)}</span>')
        sortie.append('<div class="schema">' + '<i aria-hidden="true">→</i>'.join(boites) + "</div>")
    return "".join(sortie)


def mettre_en_forme(texte: str) -> str:
    """Un petit Markdown : paragraphe, liste, tableau, code, schema, > remarque."""
    sortie, lignes, i = [], texte.strip("\n").split("\n"), 0
    while i < len(lignes):
        s = lignes[i]
        if s.startswith("```"):
            genre, bloc_lignes = s[3:].strip(), []
            i += 1
            while i < len(lignes) and not lignes[i].startswith("```"):
                bloc_lignes.append(lignes[i])
                i += 1
            i += 1
            sortie.append(schema(bloc_lignes) if genre == "schema" else f"<pre><code>{html.escape(chr(10).join(bloc_lignes), quote=False)}</code></pre>")
        elif s.startswith("|"):
            ordre = []
            while i < len(lignes) and lignes[i].startswith("|"):
                cellules = [h.strip().replace("\\|", "|") for h in re.split(r"(?<!\\)\|", lignes[i].strip().strip("|"))]
                if not all(re.fullmatch(r":?-+:?", h) for h in cellules):
                    ordre.append(cellules)
                i += 1
            bas_, *corps = ordre
            sortie.append('<div class="tableau"><table><tr>' + "".join(f"<th>{en_ligne(h)}</th>" for h in bas_) + "</tr>" +
                       "".join("<tr>" + "".join(f"<td>{en_ligne(h)}</td>" for h in g) + "</tr>" for g in corps) + "</table></div>")
        elif re.match(r"(- |\d+\. )", s):
            rangees, element = bool(re.match(r"\d", s)), []
            while i < len(lignes) and re.match(r"(- |\d+\. )", lignes[i]):
                element.append(f"<li>{en_ligne(re.sub(r'^(- |[0-9]+[.] )', '', lignes[i]))}</li>")
                i += 1
            e = "ol" if rangees else "ul"
            sortie.append(f"<{e}>{''.join(element)}</{e}>")
        elif s.startswith("> "):
            bloc_lignes = []
            while i < len(lignes) and lignes[i].startswith("> "):
                bloc_lignes.append(lignes[i][2:])
                i += 1
            sortie.append(f'<p class="remarque">{en_ligne(" ".join(bloc_lignes))}</p>')
        elif s.strip():
            bloc_lignes = []
            while i < len(lignes) and lignes[i].strip() and not re.match(r"(```|\||- |\d+\. |> )", lignes[i]):
                bloc_lignes.append(lignes[i].strip())
                i += 1
            sortie.append(f"<p>{en_ligne(' '.join(bloc_lignes))}</p>")
        else:
            i += 1
    return "".join(sortie)


def lire_question(lecon: dict, section: dict, entete: str, corps: list[str], lieu: str) -> dict:
    m = re.fullmatch(r"\? (\w+) ([a-z]) \| (.+)", entete)
    if not m:
        sys.exit(f"ERREUR {lieu} : début de question illisible : {entete}")
    genre, lettre, texte = m.groups()
    question, juste, faux, etape, expl, cible, code = [texte], [], [], [], [], "question", False
    for s in corps:
        if s.startswith("```"):
            code = not code
        if code or s.startswith("```"):
            (question if cible == "question" else expl).append(s)
        elif s.startswith("+ "):
            juste.append(s[2:].strip())
            cible = "choix"
        elif s.startswith("- "):
            y, _, n = s[2:].partition(" :: ")
            faux.append((y.strip(), n.strip()))
            cible = "choix"
        elif cible != "expl" and re.match(r"\d+\. ", s):
            etape.append(re.sub(r"^\d+\. ", "", s).strip())
            cible = "choix"
        elif s.startswith("= "):
            expl.append(s[2:])
            cible = "expl"
        elif s.strip():
            if cible == "choix":
                sys.exit(f"ERREUR {lieu} {lettre} : ligne inattendue : {s}")
            (question if cible == "question" else expl).append(s)
        elif cible == "expl":
            expl.append("")
    q = {"id": f"s:{lecon['id']}:{lettre}", "type": genre, "theme": section["nom"], "section": section["id"], "lecon": lecon["id"],
         "question": mettre_en_forme("\n".join(question)), "explication": mettre_en_forme("\n".join(expl)), "source": ", ".join(lecon["source"])}
    if genre in TYPES_CHOIX:
        if len(juste) != 1 or len(faux) < 2 or etape:
            sys.exit(f"ERREUR {lieu} {lettre} : il faut une seule bonne réponse (+) et au moins deux fausses (-)")
        q["choix"] = [en_ligne(juste[0])] + [en_ligne(y) for y, _ in faux]
        q["raisons"] = [""] + [en_ligne(n) for _, n in faux]
    elif genre == "ordonner":
        if len(etape) < 3 or juste or faux:
            sys.exit(f"ERREUR {lieu} {lettre} : il faut au moins 3 étapes")
        q["etapes"] = [en_ligne(a) for a in etape]
    elif genre != "entretien" or juste or faux or etape:
        sys.exit(f"ERREUR {lieu} {lettre} : type inconnu ou ligne en trop : {genre}")
    if not expl:
        sys.exit(f"ERREUR {lieu} {lettre} : explication (=) absente")
    return q


def lire_lecons(glossaire: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    sections, questions = [], []
    for fichier in sorted((ICI / "lecons").glob("*.md")):
        section = lecon = partie = question = None
        code = False

        def fermer_question():
            nonlocal question
            if question:
                q = lire_question(lecon, section, question[0], question[1], f"{fichier.name} {lecon['id']}")
                lecon["questions"].append(q["id"])
                questions.append(q)
            question = None

        for no, s in enumerate(fichier.read_text(encoding="utf-8").splitlines(), 1):
            if s.startswith("```"):
                code = not code
            elif not code:
                if s.startswith("# section: "):
                    ident, icone, nom, resume = [x.strip() for x in s[11:].split("|")]
                    section = next((b for b in sections if b["id"] == ident), None)
                    if not section:
                        section = {"id": ident, "icone": icone, "nom": nom, "resume": resume, "lecons": []}
                        sections.append(section)
                    continue
                if s.startswith("## lecon: "):
                    fermer_question()
                    ident, titre = [x.strip() for x in s[10:].split("|")]
                    lecon = {"id": ident, "section": section["id"], "titre": titre, "source": [], "termes": [], "parties": [], "questions": []}
                    section["lecons"].append(lecon)
                    partie = None
                    continue
                if lecon and partie is None and s.startswith("source: "):
                    lecon["source"] = [x.strip() for x in s[8:].split(";")]
                    continue
                if lecon and partie is None and s.startswith("terme: "):
                    for t in s[7:].split(";"):
                        nom, _, sens = [x.strip() for x in t.partition(" = ")]
                        if not sens:
                            if identifiant(nom) not in glossaire:
                                sys.exit(f"ERREUR {fichier.name}:{no} : absent du glossaire : {nom}")
                            nom, sens = glossaire[identifiant(nom)]["terme"], glossaire[identifiant(nom)]["sens"]
                        else:
                            glossaire.setdefault(identifiant(nom), {"terme": nom, "sens": sens})
                        lecon["termes"].append({"nom": nom, "sens": sens})
                    continue
                if s.startswith("### "):
                    fermer_question()
                    partie = {"titre": s[4:].strip(), "ligne": []}
                    lecon["parties"].append(partie)
                    continue
                if s.startswith("? "):
                    fermer_question()
                    question = (s, [])
                    continue
            if question:
                question[1].append(s)
            elif partie is not None:
                partie["ligne"].append(s)
            elif s.strip():
                sys.exit(f"ERREUR {fichier.name}:{no} : ligne sans place : {s}")
        fermer_question()
    for b in sections:
        for d in b["lecons"]:
            brut = " ".join(" ".join(p["ligne"]) for p in d["parties"])
            d["minutes"] = max(2, round(len(brut.split()) / 130))
            for p in d["parties"]:
                p["html"] = mettre_en_forme("\n".join(p.pop("ligne")))
    return sections, questions


def main() -> None:
    questions = du_glossaire()
    glossaire = {s["id"].split(":")[1]: s for s in questions if s["type"] == "terme-sens"}
    for s in json.loads(QUESTIONS_MAIN.read_text(encoding="utf-8")):
        s["type"] = "choix-simple"
        questions.append(s)
    sections, questions_lecons = lire_lecons(glossaire)
    # La leçon proposée après une erreur de vocabulaire : la première qui cite le terme
    lecon_du_terme: dict[str, str] = {}
    for b in sections:
        for d in b["lecons"]:
            for t in d["termes"]:
                lecon_du_terme.setdefault(identifiant(t["nom"]), d["id"])
    for s in questions:
        if s["id"].startswith("t:") and s["id"].split(":")[1] in lecon_du_terme:
            s["lecon"] = lecon_du_terme[s["id"].split(":")[1]]
    questions += questions_lecons
    identifiants = [s["id"] for s in questions]
    if len(identifiants) != len(set(identifiants)):
        sys.exit("ERREUR : identifiant en double : " + ", ".join(sorted({k for k in identifiants if identifiants.count(k) > 1})))
    SORTIE.write_text(json.dumps(questions, ensure_ascii=False, indent=1), encoding="utf-8")
    SORTIE_LECONS.write_text(json.dumps(sections, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(questions)} questions ({len(questions_lecons)} dans les leçons), {sum(len(b['lecons']) for b in sections)} leçons")
    for b in sections:
        print(f"  {b['nom']}: {len(b['lecons'])} leçons, {sum(len(d['questions']) for d in b['lecons'])} questions, "
              f"~{sum(d['minutes'] for d in b['lecons'])} min")


if __name__ == "__main__":
    main()

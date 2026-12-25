"""Contenu et règles de l'application. Base de données temporaire, rien d'autre n'est touché.

docker run --rm -v "$PWD":/src:ro -w /src -e PYTHONDONTWRITEBYTECODE=1 learn-learn python -m unittest discover -s test
"""
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ["LEARN_DB"] = tempfile.mkdtemp() + "/learn.db"
sys.path[:0] = [str(RACINE / "app"), str(RACINE)]
import generer  # noqa: E402
import main  # noqa: E402
from fastapi import HTTPException  # noqa: E402

PARTIES = ["Que s'est-il passé ?", "Pourquoi ?", "Comment ça marche ?", "La vraie commande", "À dire en entretien"]


class Contenu(unittest.TestCase):
    def test_les_fichiers_generes_sont_a_jour(self):
        questions = generer.du_glossaire()
        glossaire = {q["id"].split(":")[1]: q for q in questions if q["type"] == "terme-sens"}
        sections, _ = generer.lire_lecons(glossaire)
        self.assertEqual(sections, json.loads((RACINE / "app/lecons.json").read_text(encoding="utf-8")), "relancer generer.py")

    def test_chaque_lecon_est_complete(self):
        for lecon in main.LECONS.values():
            with self.subTest(lecon["id"]):
                self.assertEqual([p["titre"] for p in lecon["parties"]], PARTIES)
                self.assertTrue(lecon["source"] and lecon["termes"])
                self.assertGreaterEqual(len(lecon["questions"]), 3)
                self.assertIn("<pre>", lecon["parties"][3]["html"])

    def test_une_mauvaise_reponse_dit_pourquoi(self):
        for q in main.QUESTIONS.values():
            if q["id"].startswith("s:") and "choix" in q:
                with self.subTest(q["id"]):
                    self.assertEqual(len(q["choix"]), len(set(q["choix"])))
                    self.assertTrue(all(q["raisons"][1:]))
                    self.assertTrue(re.sub("<[^>]+>", "", q["explication"]).strip())


class Regles(unittest.TestCase):
    """Dans l'ordre alphabétique : la base se remplit d'un test à l'autre."""

    def test_1_expliquer_avant_de_demander(self):
        for _ in range(50):
            serie = main.serie()["questions"]
            self.assertEqual(len({q["id"] for q in serie}), 10)
            self.assertFalse([q for q in serie if q["id"].startswith("s:")])

    def test_2_les_reponses_melangees_restent_justes(self):
        for q in main.QUESTIONS.values():
            vue = main.preparer(q)
            if q["type"] == "ordonner":
                self.assertEqual([vue["etapes"][vue["ordre"].index(i)] for i in range(len(q["etapes"]))], q["etapes"])
            elif q["id"].startswith("s:") and "choix" in vue:
                self.assertEqual(vue["choix"][vue["juste"]], q["choix"][0])
                self.assertEqual(vue["raisons"][vue["juste"]], "")

    def test_3_une_lecon_finie_ouvre_ses_questions(self):
        lecon = main.lire_lecon("panne-silencieuse")
        rate, *reste = lecon["questions"]
        main.repondre(main.Reponse(question_id=rate["id"], juste=False))
        for q in reste:
            main.repondre(main.Reponse(question_id=q["id"], juste=True))
        etat = main.fin_serie(main.FinSerie(lecon=lecon["id"]))
        self.assertEqual((etat["lecon"]["finies"], etat["suite"], etat["xp"]), (1, 1, 10 * len(reste) + 20))
        self.assertIn(rate["id"], {q["id"] for _ in range(20) for q in main.serie()["questions"]})

    def test_4_une_bonne_reponse_revient_plus_tard(self):
        q = main.lire_lecon("panne-silencieuse")["questions"][1]["id"]
        vrai = main.aujourdhui
        self.addCleanup(setattr, main, "aujourdhui", vrai)
        for jours, boite in ((1, 3), (4, 4), (11, 5)):
            main.aujourdhui = lambda j=jours: vrai() + timedelta(days=j)
            self.assertEqual(main.repondre(main.Reponse(question_id=q, juste=True))["boite"], boite)
        self.assertEqual(main.repondre(main.Reponse(question_id=q, juste=False))["boite"], 1)

    def test_5_recherche_sans_accents(self):
        self.assertIn("panne-silencieuse", [x["id"] for x in main.chercher("tache echouait")["lecons"]])
        self.assertEqual(main.chercher("zzzz"), {"lecons": [], "termes": []})

    def test_6_identifiant_inconnu(self):
        for appel in (lambda: main.lire_lecon("x"), lambda: main.serie(section="x"), lambda: main.fin_serie(main.FinSerie(lecon="x"))):
            with self.assertRaises(HTTPException) as e:
                appel()
            self.assertEqual(e.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()

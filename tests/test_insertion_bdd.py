"""
Tests de insertion_bdd.py.

La vraie base est MariaDB ; ici on utilise le faux MariaDB de
faux_mariadb.py (SQLite en mémoire). Cela teste la logique d'insertion,
pas les particularités de MariaDB : un essai sur la vraie base reste
nécessaire.
"""

import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "UP-planning-programmes"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import insertion_bdd  # noqa: E402
from faux_mariadb import ConnexionSqlite  # noqa: E402

def seance(uid="U1", **changements):
    """Fabrique une séance au format de nettoyage_ade.py."""
    donnees = {
        "uid": uid, "date": date(2026, 11, 2), "debut": time(14, 0),
        "duree": 3.0, "type": "TP", "salle": "RT28",
        "groupes": ["RT2 TP1 FA S3"], "enseignants": ["COIRAULT PATRICK"],
        "code": "R304", "enseignement": "Services d'annuaires",
        "formation": "BUT2",
    }
    donnees.update(changements)
    return donnees


class TestFormationDuGroupe(unittest.TestCase):

    def test_groupes(self):
        self.assertEqual(insertion_bdd.formation_du_groupe("RT2 TP1 FA S3"),
                         "BUT2")
        self.assertEqual(insertion_bdd.formation_du_groupe("RT1 promo S1"),
                         "BUT1")
        self.assertIsNone(insertion_bdd.formation_du_groupe("Autre"))


class TestInsertion(unittest.TestCase):

    def setUp(self):
        self.connexion = ConnexionSqlite()

    def test_insertion_simple(self):
        bilan = insertion_bdd.inserer_seances([seance()], self.connexion)
        self.assertEqual(bilan, {"inserees": 1, "mises_a_jour": 0})
        for table in ("seances", "enseignants", "enseignements",
                      "groupes", "seance_groupes", "seance_enseignants"):
            self.assertEqual(self.connexion.compter(table), 1, table)
        ligne = self.connexion.base.execute(
            "SELECT date_seance, heure_debut, duree, type_seance, salle "
            "FROM seances").fetchone()
        self.assertEqual(ligne, ("2026-11-02", "14:00:00", 3.0, "TP", "RT28"))

    def test_reimport_sans_doublon(self):
        insertion_bdd.inserer_seances([seance()], self.connexion)
        bilan = insertion_bdd.inserer_seances([seance(salle="RT05")],
                                              self.connexion)
        self.assertEqual(bilan, {"inserees": 0, "mises_a_jour": 1})
        self.assertEqual(self.connexion.compter("seances"), 1)
        self.assertEqual(self.connexion.compter("enseignants"), 1)
        self.assertEqual(self.connexion.compter("groupes"), 1)
        salle = self.connexion.base.execute(
            "SELECT salle FROM seances").fetchone()[0]
        self.assertEqual(salle, "RT05")

    def test_seance_sans_enseignant(self):
        insertion_bdd.inserer_seances([seance(enseignants=[])], self.connexion)
        self.assertEqual(self.connexion.compter("seances"), 1)
        self.assertEqual(self.connexion.compter("seance_enseignants"), 0)

    def test_plusieurs_groupes_et_enseignants(self):
        insertion_bdd.inserer_seances([seance(
            groupes=["RT2 TP2 FI S3", "RT2 TP3 FI S3"],
            enseignants=["CAMARDA FLORENT", "COUDERC TURQ SEBASTIEN"])],
            self.connexion)
        self.assertEqual(self.connexion.compter("seance_groupes"), 2)
        self.assertEqual(self.connexion.compter("seance_enseignants"), 2)

    def test_liens_remplaces_au_reimport(self):
        insertion_bdd.inserer_seances([seance()], self.connexion)
        insertion_bdd.inserer_seances(
            [seance(groupes=["RT2 TP2 FI S3"], enseignants=[])],
            self.connexion)
        self.assertEqual(self.connexion.compter("seance_groupes"), 1)
        self.assertEqual(self.connexion.compter("seance_enseignants"), 0)

    def test_enseignant_et_enseignement_partages(self):
        insertion_bdd.inserer_seances(
            [seance("U1"), seance("U2", date=date(2026, 11, 3))],
            self.connexion)
        self.assertEqual(self.connexion.compter("seances"), 2)
        self.assertEqual(self.connexion.compter("enseignants"), 1)
        self.assertEqual(self.connexion.compter("enseignements"), 1)

    def test_formation_du_groupe_renseignee(self):
        insertion_bdd.inserer_seances([seance()], self.connexion)
        code = self.connexion.base.execute(
            "SELECT formations.code FROM groupes JOIN formations "
            "ON formations.id_formation = groupes.id_formation").fetchone()[0]
        self.assertEqual(code, "BUT2")

    def test_annulation_complete_en_cas_d_erreur(self):
        invalide = seance("U2")
        del invalide["code"]
        with self.assertRaises(KeyError):
            insertion_bdd.inserer_seances([seance("U1"), invalide],
                                          self.connexion)
        self.assertEqual(self.connexion.compter("seances"), 0)
        self.assertEqual(self.connexion.compter("enseignants"), 0)

    def test_enseignant_espaces_normalises(self):
        insertion_bdd.inserer_seances([seance(
            enseignants=["COIRAULT  PATRICK", " COIRAULT PATRICK "])],
            self.connexion)
        noms = [n for (n,) in self.connexion.base.execute(
            "SELECT nom_complet FROM enseignants")]
        self.assertEqual(noms, ["COIRAULT PATRICK"])
        self.assertEqual(self.connexion.compter("seance_enseignants"), 1)

    def test_nom_enseignant_vide(self):
        with self.assertRaises(ValueError):
            insertion_bdd.inserer_seances([seance(enseignants=["  "])],
                                          self.connexion)
        self.assertEqual(self.connexion.compter("seances"), 0)

    def test_liste_vide(self):
        self.assertEqual(insertion_bdd.inserer_seances([], self.connexion),
                         {"inserees": 0, "mises_a_jour": 0})


if __name__ == "__main__":
    unittest.main()

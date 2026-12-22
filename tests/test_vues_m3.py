"""Tests des écrans M3 sur le vrai export ADE, sans serveur ni affichage."""

import os
import sys
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "UP-planning-programmes"))

from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import QApplication

from fenetre_m3 import ClientDemo, FenetreM3
from vue_heures import CLES, annee_scolaire, creer_ligne, lignes_formation

APPLICATION = QApplication.instance() or QApplication([])


class TestVues(unittest.TestCase):
    """Parcours complets : clic, thread, dispatcher, tableau."""

    def setUp(self):
        self.client = ClientDemo()
        self.fenetre = FenetreM3(self.client)
        self.services = self.fenetre.widget(0)
        self.bilans = self.fenetre.widget(1)
        for vue in (self.services, self.bilans):
            vue.date_debut.setDate(QDate(2026, 11, 2))
            vue.date_fin.setDate(QDate(2026, 11, 6))

    def rechercher(self, vue):
        """Clique, attend la réponse et renvoie les lignes affichées."""
        vue.bouton.click()
        limite = time.monotonic() + 5
        while vue.en_cours and time.monotonic() < limite:
            APPLICATION.processEvents()
        self.assertFalse(vue.en_cours)
        return [[vue.tableau.item(i, j).text() for j in range(10)]
                for i in range(vue.tableau.rowCount())]

    def test_annee_scolaire(self):
        self.assertEqual(annee_scolaire(QDate(2026, 9, 1))[0], QDate(2026, 9, 1))
        self.assertEqual(annee_scolaire(QDate(2026, 8, 31))[1], QDate(2026, 8, 31))

    def test_lignes(self):
        heures = dict.fromkeys(CLES, 1 / 3)
        self.assertEqual(creer_ligne(["a", "b", "c"], heures)[3:], ["0.33"] * 7)
        self.assertEqual(len(lignes_formation(
            {"formation": "BUT1", "modules": [], "total": heures})), 1)

    def test_tous_puis_un_enseignant(self):
        self.assertGreater(len(self.rechercher(self.services)), 10)
        choix = self.services.enseignant
        choix.setCurrentIndex(choix.findData("REY LAURENT"))
        lignes = self.rechercher(self.services)
        self.assertEqual([l[0] for l in lignes],
                         ["BUT2", "BUT2", "Total BUT2", "Total REY LAURENT"])
        self.assertEqual(lignes[-1][-1], "10.0")

    def test_bilan(self):
        self.bilans.formation.setCurrentText("BUT2")
        self.assertEqual(self.rechercher(self.bilans)[-1][0], "Total BUT2")
        self.assertIn("sans enseignant", self.bilans.message.text())
        self.bilans.formation.setCurrentText("BUT3")
        self.assertEqual(self.rechercher(self.bilans), [])
        self.assertIn("Aucune séance", self.bilans.message.text())

    def test_enseignant_simple(self):
        self.client.session.update(roles=["enseignant"],
                                   droits={"service_enseignant"})
        fenetre = FenetreM3(self.client)
        self.assertEqual(fenetre.count(), 1)
        self.assertFalse(fenetre.widget(0).enseignant.isEnabled())
        self.assertEqual(self.rechercher(fenetre.widget(0)), [])
        self.assertIn("aucun enseignant", fenetre.widget(0).message.text())


if __name__ == "__main__":
    unittest.main()

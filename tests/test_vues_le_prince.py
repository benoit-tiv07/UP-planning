import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import threading
import time
import unittest
from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import QApplication
from Le_Prince.interfaces import VueVacataires, VueControles


class ClientFictif:
    def __init__(self):
        self.appels = []
        self.resultat = []
        self.erreur = ""
        self.attente = None

    def envoyer(self, commande, **params):
        self.appels.append((commande, params, threading.get_ident()))
        if self.attente is not None:
            self.attente.wait(2)
        if self.erreur:
            raise RuntimeError(self.erreur)
        if commande == "liste_vacataires":
            return ["Romain LEROY"]
        return {"lignes": self.resultat, "message": "Test partiel"}


class TestVues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def attendre(self, vue):
        fin = time.monotonic() + 3
        while vue.en_cours and time.monotonic() < fin:
            self.application.processEvents()
            time.sleep(0.005)
        self.assertFalse(vue.en_cours, "La demande ne s'est pas terminée.")

    def test_sans_connexion(self):
        for classe in (VueVacataires, VueControles):
            vue = classe()
            self.assertFalse(vue.bouton.isEnabled())
            self.assertEqual(vue.tableau.rowCount(), 0)
            vue.close()

    def test_vacataire_et_criteres(self):
        client = ClientFictif()
        vue = VueVacataires(client)
        self.attendre(vue)
        vue.vacataire.setCurrentIndex(1)
        vue.date_debut.setDate(QDate(2026, 12, 7))
        vue.date_fin.setDate(QDate(2026, 12, 8))
        vue.rechercher()
        self.attendre(vue)
        self.assertEqual(client.appels[-1][:2], ("seances_vacataire", {
            "vacataire": "Romain LEROY", "date_debut": "2026-12-07",
            "date_fin": "2026-12-08"}))
        self.assertIn("Aucun résultat", vue.message.text())
        vue.close()

    def test_recharger_apres_erreur(self):
        client = ClientFictif()
        client.erreur = "Indisponible"
        vue = VueVacataires(client)
        self.attendre(vue)
        client.erreur = ""
        vue.bouton.click()
        self.attendre(vue)
        self.assertEqual(vue.vacataire.count(), 2)
        self.assertTrue(vue.vacataire.isEnabled())
        vue.close()

    def test_dates_invalides_sans_reseau(self):
        client = ClientFictif()
        vue = VueControles(client)
        vue.date_debut.setDate(QDate(2026, 12, 8))
        vue.date_fin.setDate(QDate(2026, 12, 7))
        vue.rechercher()
        self.assertEqual(client.appels, [])
        self.assertIn("date de début", vue.message.text())
        vue.close()

    def test_reponse_et_erreur_effacent_anciens_resultats(self):
        client = ClientFictif()
        client.resultat = [["08/12/2026", "10h00", "1h30", "Contrôle",
                            "Salle fictive", "G-test", "R-test"]]
        vue = VueControles(client)
        vue.rechercher()
        self.attendre(vue)
        self.assertEqual(vue.tableau.item(0, 3).text(), "Contrôle")
        self.assertIn("Test partiel", vue.message.text())
        client.erreur = "ADE indisponible"
        vue.rechercher()
        self.attendre(vue)
        self.assertEqual(vue.tableau.rowCount(), 0)
        self.assertEqual(vue.message.text(), client.erreur)
        vue.close()

    def test_interface_reactive_et_fermeture(self):
        client = ClientFictif()
        client.attente = threading.Event()
        vue = VueControles(client)
        vue.rechercher()
        self.assertTrue(vue.en_cours)
        self.assertFalse(vue.bouton.isEnabled())
        self.assertFalse(vue.close())
        self.application.processEvents()
        client.attente.set()
        self.attendre(vue)
        self.assertNotEqual(client.appels[0][2], threading.get_ident())
        self.assertTrue(vue.bouton.isEnabled())
        vue.close()


if __name__ == "__main__":
    unittest.main()

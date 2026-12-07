"""Recherche des séances d'un vacataire, via le serveur commun."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt5.QtWidgets import QApplication, QComboBox
from Le_Prince.vue_recherche import VueRecherche


class VueVacataires(VueRecherche):
    def __init__(self, client=None):
        super().__init__(client, "Séances d'un vacataire", "seances_vacataire")
        self.vacataire = QComboBox()
        self.vacataire.addItem("Choisir un vacataire", "")
        self.formulaire.insertRow(0, "Vacataire :", self.vacataire)
        self.vacataire.setEnabled(False)
        if client is not None:
            self.demander("liste_vacataires", {}, self.remplir_vacataires)

    def remplir_vacataires(self, noms):
        for nom in noms:
            self.vacataire.addItem(nom, nom)
        self.vacataire.setEnabled(True)
        self.message.setText("Choisissez un vacataire et une période.")

    def criteres(self):
        params = super().criteres()
        if not self.vacataire.currentData():
            raise ValueError("Choisissez un vacataire.")
        params["vacataire"] = self.vacataire.currentData()
        return params


if __name__ == "__main__":
    application = QApplication(sys.argv)
    fenetre = VueVacataires()
    fenetre.show()
    sys.exit(application.exec_())

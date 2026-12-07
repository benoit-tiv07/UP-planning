"""Recherche des contrôles à venir, via le serveur commun."""

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt5.QtWidgets import QApplication, QTableWidgetItem
from Le_Prince.vue_recherche import VueRecherche


class VueControles(VueRecherche):
    def __init__(self, client=None):
        super().__init__(client, "Contrôles à venir", "controles_a_venir")
        self.tableau.setHorizontalHeaderItem(3, QTableWidgetItem("Type de contrôle"))


if __name__ == "__main__":
    application = QApplication(sys.argv)
    fenetre = VueControles()
    fenetre.show()
    sys.exit(application.exec_())

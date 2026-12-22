"""Écran des bilans BUT1, BUT2 et BUT3."""

from PyQt5.QtWidgets import QComboBox

from vue_heures import VueHeures, lignes_formation


class VueBilans(VueHeures):
    """Affiche les heures de chaque module d'une promotion."""

    def __init__(self, client):
        """Ajoute la liste des promotions."""
        super().__init__(client, "Bilan par promotion", "bilan_formation")
        self.formation = QComboBox()
        self.formation.addItems(["BUT1", "BUT2", "BUT3"])
        self.formulaire.insertRow(0, "Promotion :", self.formation)

    def criteres(self):
        """Ajoute la promotion choisie aux dates."""
        params = super().criteres()
        params["formation"] = self.formation.currentText()
        return params

    def afficher(self, resultat):
        """Affiche les modules de la promotion et leur total."""
        lignes = []
        if resultat["modules"]:
            lignes = lignes_formation(resultat)
        self.remplir(lignes, resultat["avertissements"])

"""Écran du service d'un enseignant ou de tous les enseignants."""

from PyQt5.QtWidgets import QComboBox

from vue_heures import VueHeures, creer_ligne, lignes_formation


class VueServices(VueHeures):
    """Affiche les heures par formation et par module."""

    def __init__(self, client):
        """Ajoute la liste des enseignants, bloquée pour un enseignant."""
        super().__init__(client, "Service enseignant", "service_enseignant")
        roles = client.session.get("roles", [])
        self.peut_choisir = ("directeur_etudes" in roles
                             or "chef_departement" in roles)
        self.enseignant = QComboBox()
        if self.peut_choisir:
            self.enseignant.addItem("Tous les enseignants", "")
        else:
            self.enseignant.addItem("Mon service", "")
        self.enseignant.setEnabled(self.peut_choisir)
        self.formulaire.insertRow(0, "Enseignant :", self.enseignant)

    def criteres(self):
        """Ajoute l'enseignant choisi aux dates."""
        params = super().criteres()
        if self.enseignant.currentData():
            params["enseignant"] = self.enseignant.currentData()
        return params

    def afficher(self, resultat):
        """Affiche les services et complète la liste des enseignants."""
        lignes = []
        for service in resultat["services"]:
            nom = service["enseignant"]
            for formation in service["formations"]:
                lignes += lignes_formation(formation)
            lignes.append(creer_ligne([f"Total {nom}", "", ""],
                                      service["total"]))
            if self.peut_choisir and self.enseignant.findData(nom) == -1:
                self.enseignant.addItem(nom, nom)
        self.remplir(lignes, resultat["avertissements"])

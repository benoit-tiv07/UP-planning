"""Base commune des deux écrans M3 : période et tableau des heures."""

from PyQt5.QtCore import QDate, Qt
from PyQt5.QtWidgets import QHeaderView, QTableWidgetItem

from Le_Prince.vue_recherche import VueRecherche

ENTETES = ["Formation", "Code du module", "Nom du module", "H cours", "H TD",
           "H TP", "H ctrl cours", "H ctrl TP", "H présence", "H ETD"]
CLES = ["hC", "hTD", "hTP", "hcC", "hcTP", "hP", "hETD"]


def annee_scolaire(jour):
    """Renvoie le 1er septembre et le 31 août de l'année scolaire du jour."""
    annee = jour.year()
    if jour.month() < 9:
        annee -= 1
    return QDate(annee, 9, 1), QDate(annee + 1, 8, 31)


def creer_ligne(debut, heures):
    """Ajoute les sept colonnes d'heures aux trois premiers textes."""
    return debut + [str(round(float(heures[cle]), 2)) for cle in CLES]


def lignes_formation(formation):
    """Prépare une ligne par module, puis la ligne de total."""
    nom = formation["formation"]
    lignes = []
    for module in formation["modules"]:
        debut = [nom, module["code"], module["enseignement"]]
        lignes.append(creer_ligne(debut, module))
    lignes.append(creer_ligne([f"Total {nom}", "", ""], formation["total"]))
    return lignes


class VueHeures(VueRecherche):
    """Écran de recherche qui affiche un tableau d'heures."""

    def __init__(self, client, titre, commande):
        """Prépare les dix colonnes et la période par défaut."""
        super().__init__(client, titre, commande)
        self.setWindowTitle("UPplanning — " + titre)
        debut, fin = annee_scolaire(QDate.currentDate())
        self.date_debut.setDate(debut)
        self.date_fin.setDate(fin)
        self.tableau.setColumnCount(len(ENTETES))
        self.tableau.setHorizontalHeaderLabels(ENTETES)
        entete = self.tableau.horizontalHeader()
        entete.setStretchLastSection(False)
        entete.setSectionResizeMode(2, QHeaderView.Stretch)

    def remplir(self, lignes, avertissements):
        """Remplit le tableau, avec les totaux en gras, et le message."""
        self.tableau.setRowCount(len(lignes))
        for i, ligne in enumerate(lignes):
            for j, texte in enumerate(ligne):
                case = QTableWidgetItem(texte)
                if j >= 3:
                    case.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if ligne[0].startswith("Total"):
                    police = case.font()
                    police.setBold(True)
                    case.setFont(police)
                self.tableau.setItem(i, j, case)
        message = "\n".join(avertissements)
        if not lignes:
            message = "Aucune séance comptée sur cette période.\n" + message
        self.message.setText(message)

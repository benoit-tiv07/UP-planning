"""Widgets communs aux deux recherches Le Prince, sans lecture directe d'ADE."""

from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QDateEdit, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
)
from Le_Prince.demande_reseau import DemandeReseau


class VueRecherche(QWidget):
    def __init__(self, client, titre, commande):
        super().__init__()
        self.client, self.commande = client, commande
        self.en_cours = False
        self.setWindowTitle("UPplanning — Le Prince — " + titre)
        self.resize(1000, 420)
        disposition = QVBoxLayout(self)
        self.formulaire = QFormLayout()
        self.date_debut = QDateEdit(QDate.currentDate())
        self.date_fin = QDateEdit(QDate.currentDate())
        for champ in (self.date_debut, self.date_fin):
            champ.setDisplayFormat("dd/MM/yyyy")
            champ.setCalendarPopup(True)
        self.formulaire.addRow("Date de début :", self.date_debut)
        self.formulaire.addRow("Date de fin :", self.date_fin)
        disposition.addLayout(self.formulaire)
        self.bouton = QPushButton("Rechercher")
        self.bouton.setEnabled(client is not None)
        self.bouton.clicked.connect(self.rechercher)
        disposition.addWidget(self.bouton)
        self.tableau = QTableWidget(0, 7)
        self.tableau.setHorizontalHeaderLabels([
            "Date", "Début", "Durée", "Type", "Salle", "Groupe", "Enseignement"])
        self.tableau.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tableau.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tableau.horizontalHeader().setStretchLastSection(True)
        disposition.addWidget(self.tableau)
        self.message = QLabel("Choisissez une période." if client else
                              "Connexion requise : ouvrir depuis le lanceur Le Prince.")
        self.message.setWordWrap(True)
        disposition.addWidget(self.message)

    def criteres(self):
        """Prépare les dates ISO transmises au serveur."""
        if self.date_debut.date() > self.date_fin.date():
            raise ValueError("La date de début doit précéder la date de fin.")
        return {"date_debut": self.date_debut.date().toString("yyyy-MM-dd"),
                "date_fin": self.date_fin.date().toString("yyyy-MM-dd")}

    def rechercher(self):
        self.tableau.setRowCount(0)
        try:
            params = self.criteres()
        except ValueError as erreur:
            self.message.setText(str(erreur))
            return
        self.demander(self.commande, params, self.afficher)

    def demander(self, commande, params, retour):
        """Un seul échange par écran ; la réponse revient au fil graphique."""
        if self.client is None or self.en_cours:
            return
        self.en_cours = True
        self.bouton.setEnabled(False)
        self.retour = retour
        self.message.setText("Demande en cours…")
        self.demande = DemandeReseau(self.client, commande, params)
        self.demande.terminee.connect(self.recevoir)
        self.demande.demarrer()

    def recevoir(self, resultat, erreur):
        self.en_cours = False
        self.bouton.setEnabled(True)
        if erreur:
            self.tableau.setRowCount(0)
            self.message.setText(erreur)
        else:
            self.retour(resultat)

    def afficher(self, lignes):
        """Affiche seulement les sept colonnes reçues du serveur."""
        self.tableau.setRowCount(len(lignes))
        for i, ligne in enumerate(lignes):
            for j, valeur in enumerate(ligne):
                self.tableau.setItem(i, j, QTableWidgetItem(str(valeur)))
        self.message.setText(f"{len(lignes)} séance(s)." if lignes else "Aucun résultat.")

    def closeEvent(self, evenement):
        """Attend la réponse avant de détruire un écran utilisant un thread."""
        if self.en_cours:
            self.message.setText("Attendez la fin de la demande avant de fermer.")
            evenement.ignore()
        else:
            evenement.accept()

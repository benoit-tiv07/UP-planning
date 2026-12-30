from threading import Thread
from PyQt5.QtCore import QDate, pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QComboBox, QVBoxLayout, QFormLayout, QDateEdit, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
)


def envoyer_demande(client, commande, params, terminee):
    try:
        resultat = client.envoyer(commande, **params)
    except Exception as erreur:
        terminee.emit(None, str(erreur) or "Erreur de communication.")
    else:
        terminee.emit(resultat, "")


class VueRecherche(QWidget):
    terminee = pyqtSignal(object, str)

    def __init__(self, client, titre, commande):
        super().__init__()
        self.terminee.connect(self.recevoir)
        self.client, self.commande = client, commande
        self.en_cours = False
        self.setWindowTitle("UPplanning — Le Prince — " + titre)
        self.resize(1000, 420)
        disposition = QVBoxLayout(self)
        self.champs = QWidget()
        self.formulaire = QFormLayout(self.champs)
        self.date_debut = QDateEdit(QDate.currentDate())
        self.date_fin = QDateEdit(QDate.currentDate())
        for champ in (self.date_debut, self.date_fin):
            champ.setDisplayFormat("dd/MM/yyyy")
            champ.setCalendarPopup(True)
        self.formulaire.addRow("Date de début :", self.date_debut)
        self.formulaire.addRow("Date de fin :", self.date_fin)
        disposition.addWidget(self.champs)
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
        self.message = QLabel("Choisissez une période.")
        if client is None:
            self.message.setText("Lancez le_prince.py pour vous connecter.")
        self.message.setWordWrap(True)
        disposition.addWidget(self.message)

    def criteres(self):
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
        if self.client is None or self.en_cours:
            return
        self.en_cours = True
        self.bouton.setEnabled(False)
        self.champs.setEnabled(False)
        self.retour = retour
        self.message.setText("Demande en cours…")
        arguments = (self.client, commande, params, self.terminee)
        thread = Thread(target=envoyer_demande, args=arguments, daemon=True)
        thread.start()

    def recevoir(self, resultat, erreur):
        self.en_cours = False
        self.bouton.setEnabled(True)
        self.champs.setEnabled(True)
        if erreur:
            self.tableau.setRowCount(0)
            self.message.setText(erreur)
        else:
            self.retour(resultat)

    def afficher(self, reponse):
        lignes = reponse["lignes"]
        self.tableau.setRowCount(len(lignes))
        for i, ligne in enumerate(lignes):
            for j, valeur in enumerate(ligne):
                self.tableau.setItem(i, j, QTableWidgetItem(str(valeur)))
        texte = "Aucun résultat."
        if lignes:
            texte = f"{len(lignes)} séance(s)."
        self.message.setText(texte + " " + reponse["message"])

    def closeEvent(self, evenement):
        if self.en_cours:
            self.message.setText("Attendez la fin de la demande avant de fermer.")
            evenement.ignore()
        else:
            evenement.accept()


class VueVacataires(VueRecherche):
    def __init__(self, client=None):
        super().__init__(client, "Séances d'un vacataire", "seances_vacataire")
        self.vacataire = QComboBox()
        self.vacataire.addItem("Choisir un vacataire")
        self.formulaire.insertRow(0, "Vacataire :", self.vacataire)
        self.vacataire.setEnabled(False)
        if client is not None:
            self.rechercher()

    def rechercher(self):
        if self.vacataire.count() == 1:
            self.bouton.setText("Recharger la liste")
            self.demander("liste_vacataires", {}, self.remplir_vacataires)
        else:
            super().rechercher()

    def remplir_vacataires(self, noms):
        self.bouton.setText("Rechercher")
        self.vacataire.addItems(noms)
        self.vacataire.setEnabled(True)
        self.message.setText("Choisissez un vacataire et une période.")

    def criteres(self):
        params = super().criteres()
        if self.vacataire.currentIndex() < 1:
            raise ValueError("Choisissez un vacataire.")
        params["vacataire"] = self.vacataire.currentText()
        return params


class VueControles(VueRecherche):
    def __init__(self, client=None):
        super().__init__(client, "Contrôles à venir", "controles_a_venir")
        self.tableau.setHorizontalHeaderItem(3, QTableWidgetItem("Type de contrôle"))

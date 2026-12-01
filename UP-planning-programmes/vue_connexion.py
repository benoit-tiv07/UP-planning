"""
Écran de connexion d'UPplanning (partie M4).

Lancement pour tester (le serveur doit tourner : python3 serveur.py) :
    python3 vue_connexion.py

Comptes de test : chef / chef123, secretaire / secret123, admin / admin123
"""

import sys

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QFormLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
    QWidget,
)

from client_reseau import ClientReseau, ErreurReseau, ErreurServeur


class VueConnexion(QWidget):
    """
    Fenêtre de saisie de l'identifiant et du mot de passe.

    Signal émis après une connexion réussie :
        connexion_reussie(dict) avec {"identifiant", "roles", "droits"}
    """

    connexion_reussie = pyqtSignal(dict)

    def __init__(self, client):
        """
        :param client: ClientReseau partagé par toute l'application
        """
        super().__init__()
        self.client = client
        self.setWindowTitle("UPplanning — Connexion")
        self.setMinimumWidth(360)

        disposition = QVBoxLayout(self)

        titre = QLabel("Connexion à UPplanning")
        titre.setAlignment(Qt.AlignCenter)
        titre.setStyleSheet("font-size: 16px; font-weight: bold;")
        disposition.addWidget(titre)

        formulaire = QFormLayout()
        self.champ_identifiant = QLineEdit()
        self.champ_identifiant.setPlaceholderText("Identifiant")
        self.champ_mot_de_passe = QLineEdit()
        self.champ_mot_de_passe.setPlaceholderText("Mot de passe")
        self.champ_mot_de_passe.setEchoMode(QLineEdit.Password)
        formulaire.addRow("Identifiant :", self.champ_identifiant)
        formulaire.addRow("Mot de passe :", self.champ_mot_de_passe)
        disposition.addLayout(formulaire)

        self.bouton = QPushButton("Se connecter")
        self.bouton.setDefault(True)
        disposition.addWidget(self.bouton)

        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setAlignment(Qt.AlignCenter)
        disposition.addWidget(self.message)

        # Clic sur le bouton ou touche Entrée dans l'un des champs
        self.bouton.clicked.connect(self.se_connecter)
        self.champ_identifiant.returnPressed.connect(self.se_connecter)
        self.champ_mot_de_passe.returnPressed.connect(self.se_connecter)

        self.champ_identifiant.setFocus()

    def afficher_erreur(self, texte):
        """Affiche un message d'erreur en rouge sous le bouton."""
        self.message.setStyleSheet("color: #c0392b;")
        self.message.setText(texte)

    def afficher_info(self, texte):
        """Affiche un message neutre sous le bouton."""
        self.message.setStyleSheet("")
        self.message.setText(texte)

    def se_connecter(self):
        """
        Vérifie la saisie, interroge le serveur et réagit à la réponse.

        Succès : émet connexion_reussie. Échec : affiche l'erreur et vide
        le mot de passe. (L'appel réseau bloque l'interface au plus
        `client.delai` secondes, ce qui est acceptable pour cet écran.)
        """
        identifiant = self.champ_identifiant.text().strip()
        mot_de_passe = self.champ_mot_de_passe.text()

        if not identifiant or not mot_de_passe:
            self.afficher_erreur("Saisissez votre identifiant et votre mot de passe.")
            return

        self.bouton.setEnabled(False)
        self.afficher_info("Connexion en cours…")
        QApplication.processEvents()    # force l'affichage du message

        try:
            infos = self.client.connexion(identifiant, mot_de_passe)
        except ErreurServeur as erreur:
            self.afficher_erreur(str(erreur))
            self.champ_mot_de_passe.clear()
            self.champ_mot_de_passe.setFocus()
        except ErreurReseau as erreur:
            self.afficher_erreur(str(erreur))
        else:
            self.champ_mot_de_passe.clear()
            self.afficher_info("")
            self.connexion_reussie.emit(infos)
        finally:
            self.bouton.setEnabled(True)


if __name__ == "__main__":
    application = QApplication(sys.argv)
    client = ClientReseau()
    fenetre = VueConnexion(client)
    fenetre.connexion_reussie.connect(
        lambda infos: print("Connecté :", infos))
    fenetre.show()
    sys.exit(application.exec_())

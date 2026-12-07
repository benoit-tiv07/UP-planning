"""Lance les écrans Le Prince après la connexion commune de M4."""

import sys
from pathlib import Path

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
sys.path.insert(0, str(racine / "UP-planning-programmes"))

from PyQt5.QtWidgets import QApplication, QTabWidget
from client_reseau import ClientReseau
from vue_connexion import VueConnexion
from Le_Prince.vue_vacataires import VueVacataires
from Le_Prince.vue_controles import VueControles


class FenetreLePrince(QTabWidget):
    """Affiche seulement les écrans permis ; le serveur contrôle les droits."""

    def __init__(self, client):
        super().__init__()
        self.client = client
        self.setWindowTitle("UPplanning — Le Prince")
        self.resize(1000, 480)
        if client.a_le_droit("seances_vacataire"):
            self.addTab(VueVacataires(client), "Séances d'un vacataire")
        if client.a_le_droit("controles_a_venir"):
            self.addTab(VueControles(client), "Contrôles à venir")

    def closeEvent(self, evenement):
        for i in range(self.count()):
            vue = self.widget(i)
            if vue.en_cours:
                vue.message.setText("Attendez la fin de la demande avant de fermer.")
                evenement.ignore()
                return
        self.client.fermer()
        evenement.accept()


def main():
    """Partage une seule connexion réseau entre les deux écrans."""
    application = QApplication(sys.argv)
    adresse = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    client = ClientReseau(adresse)
    connexion = VueConnexion(client)

    def ouvrir(infos):
        connexion.fenetre = FenetreLePrince(client)
        if connexion.fenetre.count() == 0:
            connexion.afficher_erreur("Votre compte n'a pas accès aux écrans Le Prince.")
            return
        connexion.fenetre.show()
        connexion.hide()

    connexion.connexion_reussie.connect(ouvrir)
    connexion.show()
    application.aboutToQuit.connect(client.fermer)
    return application.exec_()


if __name__ == "__main__":
    raise SystemExit(main())

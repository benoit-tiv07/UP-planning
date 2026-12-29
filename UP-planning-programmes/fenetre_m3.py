"""Lance les écrans M3. Avec --demo : sans serveur ni base de données."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt5.QtWidgets import QApplication, QTabWidget

from client_reseau import ClientReseau, ErreurServeur
from vue_bilans import VueBilans
from vue_connexion import VueConnexion
from vue_services import VueServices

DELAI = 60


class ClientDemo(ClientReseau):
    """Client de démonstration, connecté comme chef de département."""

    def __init__(self):
        """Crée une session fictive."""
        super().__init__()
        import requetes_m3
        requetes_m3.charger_seances = requetes_m3.charger_fichier
        self.session = {
            "identifiant": "demo",
            "roles": ["chef_departement"],
            "droits": ["service_enseignant", "bilan_formation"],
        }

    def envoyer(self, commande, **params):
        """Appelle directement le dispatcher, sans passer par le réseau."""
        from dispatcher import traiter_requete
        requete = {"commande": commande, "params": params}
        reponse = traiter_requete(requete, self.session)
        if reponse["statut"] != "ok":
            raise ErreurServeur(reponse["message"])
        return reponse["donnees"]


class FenetreM3(QTabWidget):
    """Fenêtre avec un onglet par écran autorisé."""

    def __init__(self, client):
        """Ajoute les onglets selon les droits de l'utilisateur."""
        super().__init__()
        self.client = client
        self.setWindowTitle("UPplanning — Services et bilans")
        self.resize(1100, 620)
        if client.a_le_droit("service_enseignant"):
            self.addTab(VueServices(client), "Service enseignant")
        if client.a_le_droit("bilan_formation"):
            self.addTab(VueBilans(client), "Bilans BUT")

    def closeEvent(self, evenement):
        """Attend la fin de la demande en cours avant de fermer."""
        for i in range(self.count()):
            vue = self.widget(i)
            if vue.en_cours:
                vue.message.setText(
                    "Attendez la fin de la demande avant de fermer.")
                evenement.ignore()
                return
        self.client.fermer()
        evenement.accept()


def main():
    """Ouvre la démonstration, ou la connexion puis les écrans M3."""
    application = QApplication(sys.argv)
    if "--demo" in sys.argv:
        fenetre = FenetreM3(ClientDemo())
        fenetre.show()
        return application.exec_()

    adresse = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    client = ClientReseau(adresse, delai=DELAI)
    connexion = VueConnexion(client)

    def ouvrir(infos):
        connexion.fenetre = FenetreM3(client)
        if connexion.fenetre.count() == 0:
            connexion.afficher_erreur("Votre compte n'a pas accès à ces écrans.")
            return
        connexion.fenetre.show()
        connexion.hide()

    connexion.connexion_reussie.connect(ouvrir)
    connexion.show()
    application.aboutToQuit.connect(client.fermer)
    return application.exec_()


if __name__ == "__main__":
    sys.exit(main())

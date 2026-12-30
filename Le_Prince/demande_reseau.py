from threading import Thread
from PyQt5.QtCore import QObject, pyqtSignal
from Le_Prince.interfaces import envoyer_demande


class DemandeReseau(QObject):
    terminee = pyqtSignal(object, str)

    def __init__(self, client, commande, params):
        super().__init__()
        self.client = client
        self.commande = commande
        self.params = params

    def demarrer(self):
        Thread(target=self.executer, daemon=True).start()

    def executer(self):
        envoyer_demande(self.client, self.commande, self.params, self.terminee)

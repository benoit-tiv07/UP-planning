"""Exécute un échange réseau dans un thread, sans toucher aux widgets."""

from threading import Thread
from PyQt5.QtCore import QObject, pyqtSignal


class DemandeReseau(QObject):
    terminee = pyqtSignal(object, str)

    def __init__(self, client, commande, params):
        super().__init__()
        self.client, self.commande, self.params = client, commande, params

    def demarrer(self):
        """Le signal transmet le résultat au fil graphique de PyQt."""
        Thread(target=self.executer, daemon=True).start()

    def executer(self):
        try:
            resultat = self.client.envoyer(self.commande, **self.params)
        except Exception as erreur:
            self.terminee.emit(None, str(erreur))
        else:
            self.terminee.emit(resultat, "")

"""
Client réseau d'UPplanning (partie M4).

Tous les écrans PyQt passent par la classe ClientReseau pour parler au
serveur. Protocole : un objet JSON par ligne, dans les deux sens.

Requête :  {"commande": "...", "params": {...}}
Réponse :  {"statut": "ok", "donnees": ...}
           {"statut": "erreur", "message": "..."}

Exemple d'utilisation :

    client = ClientReseau()
    client.connecter()
    infos = client.connexion("chef", mot_de_passe)
    seances = client.envoyer("seances_vacataire", vacataire="DUPONT")
    client.deconnexion()
"""

import json
import socket
import threading

ADRESSE_DEFAUT = "localhost"
PORT_DEFAUT = 55300      # même port que serveur.py
DELAI_DEFAUT = 60        # secondes : le serveur télécharge les calendriers ADE


class ErreurReseau(Exception):
    """Problème de communication : serveur injoignable, connexion coupée..."""


class ErreurServeur(Exception):
    """Le serveur a répondu {"statut": "erreur"} ; le message est lisible."""


class ClientReseau:
    """
    Connexion TCP avec le serveur UPplanning.

    Un seul objet ClientReseau doit être partagé par toute l'application :
    le serveur garde la session (identifiant, rôles, droits) par connexion.
    """

    def __init__(self, adresse=ADRESSE_DEFAUT, port=PORT_DEFAUT,
                 delai=DELAI_DEFAUT):
        """
        Prépare le client sans se connecter.

        :param adresse: nom ou adresse IP du serveur (str)
        :param port: port TCP du serveur (int)
        :param delai: délai maximal d'attente en secondes (int ou float)
        """
        self.adresse = adresse
        self.port = port
        self.delai = delai
        self.session = {}          # rempli après une connexion réussie
        self._socket = None
        self._fichier = None
        self._verrou = threading.Lock()

    # ------------------------------------------------------------------
    # Connexion TCP
    # ------------------------------------------------------------------

    def est_connecte(self):
        """Retourne True si la connexion TCP est ouverte."""
        return self._socket is not None

    def connecter(self):
        """
        Ouvre la connexion TCP (ne fait rien si elle est déjà ouverte).

        :raises ErreurReseau: si le serveur est injoignable
        """
        if self.est_connecte():
            return
        try:
            self._socket = socket.create_connection(
                (self.adresse, self.port), timeout=self.delai)
            self._fichier = self._socket.makefile("r", encoding="utf-8")
        except OSError as erreur:
            self._socket = None
            self._fichier = None
            raise ErreurReseau(
                f"Impossible de joindre le serveur "
                f"({self.adresse}:{self.port}) : {erreur}") from erreur

    def fermer(self):
        """Ferme la connexion TCP et efface la session locale."""
        with self._verrou:
            self._fermer_sans_verrou()

    def _fermer_sans_verrou(self):
        for objet in (self._fichier, self._socket):
            if objet is not None:
                try:
                    objet.close()
                except OSError:
                    pass
        self._fichier = None
        self._socket = None
        self.session = {}

    # ------------------------------------------------------------------
    # Échange avec le serveur
    # ------------------------------------------------------------------

    def envoyer(self, commande, **params):
        """
        Envoie une commande au serveur et retourne ses données.

        :param commande: nom de la commande (ex. "seances_vacataire")
        :param params: paramètres de la commande, en arguments nommés
        :return: le champ "donnees" de la réponse (liste, dict, str...)
        :raises ErreurReseau: connexion absente, coupée ou réponse invalide
        :raises ErreurServeur: le serveur a refusé ou échoué (message lisible)
        """
        requete = {"commande": commande, "params": params}
        with self._verrou:
            if not self.est_connecte():
                raise ErreurReseau("Non connecté au serveur")
            try:
                message = json.dumps(requete, ensure_ascii=False) + "\n"
                self._socket.sendall(message.encode("utf-8"))
                ligne = self._fichier.readline()
            except OSError as erreur:
                self._fermer_sans_verrou()
                raise ErreurReseau(f"Connexion perdue : {erreur}") from erreur
            if not ligne:
                self._fermer_sans_verrou()
                raise ErreurReseau("Le serveur a fermé la connexion")
            try:
                reponse = json.loads(ligne)
            except json.JSONDecodeError as erreur:
                raise ErreurReseau("Réponse du serveur invalide") from erreur

        if not isinstance(reponse, dict) or reponse.get("statut") != "ok":
            message = "Erreur inconnue"
            if isinstance(reponse, dict):
                message = reponse.get("message", message)
            raise ErreurServeur(message)
        return reponse.get("donnees")

    # ------------------------------------------------------------------
    # Raccourcis pour la connexion des utilisateurs (M4)
    # ------------------------------------------------------------------

    def connexion(self, identifiant, mot_de_passe):
        """
        Authentifie l'utilisateur auprès du serveur.

        Ouvre la connexion TCP si besoin et mémorise la session.

        :param identifiant: identifiant du compte (str)
        :param mot_de_passe: mot de passe en clair (str), jamais stocké
        :return: dict {"identifiant", "roles", "droits"}
        :raises ErreurReseau: serveur injoignable
        :raises ErreurServeur: identifiant ou mot de passe incorrect
        """
        self.connecter()
        infos = self.envoyer("connexion", identifiant=identifiant,
                             mot_de_passe=mot_de_passe)
        self.session = infos
        return infos

    def deconnexion(self):
        """Ferme la session côté serveur puis la connexion TCP."""
        try:
            if self.est_connecte():
                self.envoyer("deconnexion")
        except (ErreurReseau, ErreurServeur):
            pass    # on ferme de toute façon
        finally:
            self.fermer()

    def a_le_droit(self, commande):
        """
        Indique si l'utilisateur connecté peut utiliser une commande.

        Sert uniquement à afficher ou masquer des écrans : la vraie
        vérification est toujours faite par le serveur.

        :param commande: nom de la commande (str)
        :return: True si la commande figure dans les droits de la session
        """
        return commande in self.session.get("droits", [])

"""Vue PyQt5 : séquence d'un enseignement (écran M2).

Deux modes :

* avec un ``client`` (objet du serveur commun, méthode ``envoyer``) : les
  enseignements et les séances sont demandés au serveur par les commandes
  ``liste_enseignements`` et ``sequence_enseignement`` ; l'échange se fait dans
  un fil séparé (DemandeReseau de Le Prince) pour ne pas bloquer l'écran ;
* sans client : l'écran fonctionne avec des séances locales (fictives ou lues
  dans un fichier .ics), pour les essais.

Lancement depuis la racine du dépôt :
    python3 -m Yande.vue_sequences                  (séances fictives)
    python3 -m Yande.vue_sequences data/ADECal.ics  (séances d'un fichier .ics)

Auteur : Ndèye Yandé Seck
Créé le : 2026-10-19
Dernière modification : 2026-12-29
"""
import sys
from datetime import date

from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QCheckBox,
                             QComboBox, QDateEdit, QHBoxLayout, QHeaderView,
                             QLabel, QPushButton, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from Yande.traitements_m2 import (COLONNES, lister_enseignements,
                                  preparer_sequence, seances_fictives)

TOUS = "Tous les enseignements"


class VueSequences(QWidget):
    """Écran « Séquence d'un enseignement » (formulaire en haut, tableau).

    Auteur : Ndèye Yandé Seck
    Créé le : 2026-10-19 ; dernière modification : 2026-12-29

    Exemple :
        >>> app = QApplication([])          # doctest: +SKIP
        >>> VueSequences().show()           # doctest: +SKIP
    """

    def __init__(self, client=None, seances=None):
        """Crée les widgets : choix de l'enseignement, période, tableau.

        :param client: client du serveur commun ; None pour le mode local
        :type client: object | None
        :param seances: séances du mode local ; si None, séances fictives
        :type seances: list[dict] | None

        Exemple :
            >>> VueSequences()              # doctest: +SKIP
        """
        super().__init__()
        self.client = client
        self.en_cours = False
        self.retour = None
        self.demande = None
        self.seances = [] if client is not None else (
            seances if seances is not None else seances_fictives())
        self.setWindowTitle("Séquence d'enseignement")
        self.resize(900, 500)

        self.combo_ressource = QComboBox()
        self.combo_ressource.addItem(TOUS, None)
        for code, nom in lister_enseignements(self.seances):
            self.combo_ressource.addItem(f"{code} - {nom}", code)

        self.case_periode = QCheckBox("Filtrer par période")
        self.date_debut = QDateEdit(QDate(2026, 9, 1))
        self.date_fin = QDateEdit(QDate(2027, 1, 31))
        for champ in (self.date_debut, self.date_fin):
            champ.setCalendarPopup(True)
            champ.setDisplayFormat("dd-MM-yyyy")
            champ.setEnabled(False)
        self.case_periode.toggled.connect(self.date_debut.setEnabled)
        self.case_periode.toggled.connect(self.date_fin.setEnabled)

        self.bouton = QPushButton("Afficher")
        self.bouton.clicked.connect(self.afficher)

        self.message = QLabel("")
        self.message.setWordWrap(True)

        self.tableau = QTableWidget(0, len(COLONNES))
        self.tableau.setHorizontalHeaderLabels(COLONNES)
        self.tableau.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tableau.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch)

        haut = QHBoxLayout()
        haut.addWidget(QLabel("Enseignement :"))
        haut.addWidget(self.combo_ressource, 1)
        haut.addWidget(self.case_periode)
        haut.addWidget(self.date_debut)
        haut.addWidget(QLabel("au"))
        haut.addWidget(self.date_fin)
        haut.addWidget(self.bouton)

        principal = QVBoxLayout(self)
        principal.addLayout(haut)
        principal.addWidget(self.message)
        principal.addWidget(self.tableau)

        if client is not None:
            self.combo_ressource.setEnabled(False)
            self.demander("liste_enseignements", {}, self.remplir_liste)

    # ----- critères -----

    def criteres(self):
        """Lit le formulaire et prépare les paramètres de la requête.

        :return: dictionnaire avec "code" (peut être None) et, si le filtre de
            période est coché, "date_debut" et "date_fin" (AAAA-MM-JJ)
        :rtype: dict
        :raises ValueError: si la période est inversée ou si, avec un serveur,
            aucun enseignement n'est choisi

        Exemple :
            >>> VueSequences().criteres()   # doctest: +SKIP
        """
        params = {"code": self.combo_ressource.currentData()}
        if self.case_periode.isChecked():
            debut, fin = self.date_debut.date(), self.date_fin.date()
            if debut > fin:
                raise ValueError(
                    "La date de début est postérieure à la date de fin.")
            params["date_debut"] = debut.toString("yyyy-MM-dd")
            params["date_fin"] = fin.toString("yyyy-MM-dd")
        if self.client is not None and params["code"] is None:
            raise ValueError("Choisissez un enseignement.")
        return params

    # ----- actions -----

    def afficher(self):
        """Lance la recherche (serveur ou séances locales) et remplit le tableau.

        En cas de critère invalide, un message est affiché et le tableau vidé.

        Exemple :
            >>> VueSequences().afficher()   # doctest: +SKIP
        """
        try:
            params = self.criteres()
        except ValueError as erreur:
            self.remplir_tableau([])
            self.message.setText(str(erreur))
            return
        if self.client is not None:
            self.demander("sequence_enseignement", params,
                          self.remplir_tableau)
            return
        debut = fin = None
        if "date_debut" in params:
            debut = date.fromisoformat(params["date_debut"])
            fin = date.fromisoformat(params["date_fin"])
        self.remplir_tableau(
            preparer_sequence(self.seances, debut, fin, params["code"]))

    def remplir_liste(self, enseignements):
        """Remplit la liste des enseignements reçue du serveur.

        :param enseignements: liste de couples [code, nom]
        :type enseignements: list[list[str]]

        Exemple :
            >>> VueSequences().remplir_liste([["R304", "Annuaires"]])  # doctest: +SKIP
        """
        for code, nom in enseignements:
            self.combo_ressource.addItem(f"{code} - {nom}", code)
        self.combo_ressource.setEnabled(True)
        self.message.setText("Choisissez un enseignement.")

    def remplir_tableau(self, lignes):
        """Affiche les lignes dans le tableau.

        :param lignes: liste de lignes de 7 textes ; liste vide possible
        :type lignes: list[list[str]]

        Exemple :
            >>> VueSequences().remplir_tableau([])   # doctest: +SKIP
        """
        self.tableau.setRowCount(len(lignes))
        for i, ligne in enumerate(lignes):
            for j, texte in enumerate(ligne):
                self.tableau.setItem(i, j, QTableWidgetItem(str(texte)))
        self.message.setText(
            f"{len(lignes)} séance(s)." if lignes else "Aucune séance trouvée.")

    # ----- échanges avec le serveur -----

    def demander(self, commande, params, retour):
        """Envoie une commande au serveur sans bloquer l'écran.

        Un seul échange à la fois ; la réponse revient au fil graphique.

        :param commande: nom de la commande ("sequence_enseignement"...)
        :type commande: str
        :param params: paramètres de la commande
        :type params: dict
        :param retour: fonction appelée avec la réponse du serveur
        :type retour: callable

        Exemple :
            >>> VueSequences().demander("liste_enseignements", {}, print)  # doctest: +SKIP
        """
        if self.client is None or self.en_cours:
            return
        from Le_Prince.demande_reseau import DemandeReseau
        self.en_cours = True
        self.bouton.setEnabled(False)
        self.retour = retour
        self.message.setText("Demande en cours…")
        self.demande = DemandeReseau(self.client, commande, params)
        self.demande.terminee.connect(self.recevoir)
        self.demande.demarrer()

    def recevoir(self, resultat, erreur):
        """Traite la réponse du serveur : affiche le résultat ou l'erreur.

        :param resultat: données renvoyées par le serveur
        :type resultat: object
        :param erreur: message d'erreur, vide si tout s'est bien passé
        :type erreur: str

        Exemple :
            >>> VueSequences().recevoir([], "Accès refusé")   # doctest: +SKIP
        """
        self.en_cours = False
        self.bouton.setEnabled(True)
        self.combo_ressource.setEnabled(True)
        if erreur:
            self.tableau.setRowCount(0)
            self.message.setText(erreur)
        else:
            self.retour(resultat)

    def closeEvent(self, evenement):
        """Empêche de fermer l'écran pendant un échange avec le serveur.

        :param evenement: événement de fermeture Qt
        :type evenement: QCloseEvent
        """
        if self.en_cours:
            self.message.setText(
                "Attendez la fin de la demande avant de fermer.")
            evenement.ignore()
        else:
            evenement.accept()


def charger_seances_ade(chemin):
    """Lit un fichier .ics ADE et retourne les séances nettoyées.

    Sert à essayer l'écran avec de vraies données, sans serveur.

    :param chemin: chemin du fichier .ics
    :type chemin: str
    :return: séances nettoyées
    :rtype: list[dict]
    :raises ImportError: si extraction_ade.py est introuvable
    :raises OSError: si le fichier est introuvable
    :raises ValueError: si le fichier est mal formé

    Exemple :
        >>> charger_seances_ade("data/ADECal.ics")   # doctest: +SKIP
    """
    try:
        from Le_Prince.extraction_ade import extraire_evenements
    except ImportError:
        from extraction_ade import extraire_evenements
    from Yande.nettoyage_ade import nettoyer_evenements
    seances, _ = nettoyer_evenements(extraire_evenements(chemin))
    return seances


def main():
    """Point d'entrée : ouvre la fenêtre (avec un .ics en argument, facultatif).

    Exemple :
        >>> main()                          # doctest: +SKIP
    """
    seances = None
    if len(sys.argv) > 1:
        try:
            seances = charger_seances_ade(sys.argv[1])
        except (ImportError, OSError, ValueError) as erreur:
            print(f"Chargement impossible : {erreur}")
            return 1
    application = QApplication(sys.argv[:1])
    fenetre = VueSequences(seances=seances)
    fenetre.show()
    return application.exec_()


if __name__ == "__main__":
    sys.exit(main())

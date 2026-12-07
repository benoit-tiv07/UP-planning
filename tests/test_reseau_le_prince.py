"""Échanges réels sur sockets locales ; compte et séances fictifs de test."""

import socket
import sys
import threading
import unittest
from datetime import date, time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "UP-planning-programmes"))
from authentification import hacher_mot_de_passe
from client_reseau import ClientReseau, ErreurServeur
from serveur import gerer_client
from Le_Prince import commandes_le_prince as commandes


class TestReseau(unittest.TestCase):
    def setUp(self):
        with socket.socket() as ecoute:
            ecoute.settimeout(2)
            ecoute.bind(("127.0.0.1", 0))
            ecoute.listen(1)
            client = socket.create_connection(ecoute.getsockname(), timeout=2)
            serveur, adresse = ecoute.accept()
        self.client = ClientReseau()
        self.client._socket = client
        self.client._fichier = client.makefile("r", encoding="utf-8")
        self.thread = threading.Thread(target=gerer_client,
                                       args=(serveur, "test-local"), daemon=True)
        self.thread.start()

    def tearDown(self):
        self.client.fermer()
        self.thread.join(2)
        self.assertFalse(self.thread.is_alive())

    def test_connexion_recherche_droits_et_deconnexion(self):
        sel, hache = hacher_mot_de_passe("mot-de-passe-fictif")
        compte = {"sel": sel, "hache": hache, "roles": ["secretaire"]}
        seance = {"date": date(2026, 12, 8), "debut": time(10), "duree": 1.5,
                  "enseignants": ["LEROY ROMAIN"], "groupes": ["G-test"],
                  "type": "TP", "salle": "Salle fictive", "code": "R-test",
                  "enseignement": "Enseignement fictif"}
        with patch("dispatcher.chercher_compte", return_value=compte), \
                patch.object(commandes, "charger_seances", return_value=[seance]):
            with self.assertRaisesRegex(ErreurServeur, "Connexion requise"):
                self.client.envoyer("liste_vacataires")
            self.client.connexion("compte-fictif", "mot-de-passe-fictif")
            noms = self.client.envoyer("liste_vacataires")
            self.assertIn("Romain LEROY", noms)
            lignes = self.client.envoyer("seances_vacataire", vacataire=noms[0],
                date_debut="2026-12-07", date_fin="2026-12-09")
            self.assertEqual(lignes[0][:3], ["08/12/2026", "10h00", "1h30"])
            with self.assertRaisesRegex(ErreurServeur, "Accès refusé"):
                self.client.envoyer("controles_a_venir")
            self.client.envoyer("deconnexion")
            with self.assertRaisesRegex(ErreurServeur, "Connexion requise"):
                self.client.envoyer("liste_vacataires")


if __name__ == "__main__":
    unittest.main()

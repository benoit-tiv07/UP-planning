"""Tests de requetes_m3 : calculs, vrai export ADE, droits et réseau."""

import socket
import sys
import threading
import unittest
from datetime import date, time
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "UP-planning-programmes"))
import dispatcher
import requetes_m3 as m3
from authentification import hacher_mot_de_passe
from client_reseau import ClientReseau
from serveur import gerer_client
from Yande.chargement_ade import CODES_ENSEIGNANTS
from Yande.telechargement_ade import ErreurTelechargement

CHARGER = m3.charger_seances

ANNEE = ("2026-09-01", "2027-08-31")
SEMAINE = {"date_debut": "2026-11-02", "date_fin": "2026-11-06"}


def seance(**champs):
    """Crée une séance fictive, modifiable par les paramètres."""
    return {"date": date(2026, 11, 9), "debut": time(8), "duree": 1.5,
            "type": "TD", "salle": "RT03", "groupes": ["RT1 TD1 FI S1"],
            "enseignants": ["MODELE ALICE"], "code": "R107",
            "enseignement": "Programmation", "formation": "BUT1", **champs}


class TestCalculs(unittest.TestCase):
    """Conversion, regroupement et doubles comptages."""

    def test_convertir_chaque_type(self):
        for type_seance, cle in m3.CLE_PAR_TYPE.items():
            heures = m3.convertir_en_heures(seance(type=type_seance))
            self.assertEqual((heures[cle], heures["hP"]), (1.5, 1.5))

    def test_filtrer_periode_et_autonomie(self):
        liste = [seance(), seance(type="TP auto"), seance(date=date(2026, 8, 31))]
        self.assertEqual(m3.filtrer_seances(liste, *ANNEE), [liste[0]])
        with self.assertRaises(ValueError):
            m3.filtrer_seances(liste, *reversed(ANNEE))

    def test_repartir_doublon_et_ordre_du_nom(self):
        copie = seance(enseignants=["Alice Modèle"], groupes=["RT1 TD2 FI S1"])
        resultat = m3.repartir_par_enseignant([seance(), copie])
        self.assertEqual({n: len(s) for n, s in resultat.items()},
                         {"MODELE ALICE": 1})

    def test_repartir_plusieurs_enseignants(self):
        commune = seance(enseignants=["B LUC", "A EVA"])
        self.assertEqual(list(m3.repartir_par_enseignant([commune])),
                         ["A EVA", "B LUC"])

    def test_signaler_chevauchements(self):
        suivante = seance(debut=time(9, 30))
        self.assertEqual(m3.signaler_chevauchements("X", [seance(), suivante]), [])
        croisee = seance(debut=time(9), code="R108")
        messages = m3.signaler_chevauchements("X", [croisee, seance()])
        self.assertEqual(len(messages), 1)
        self.assertIn("R108", messages[0])

    def test_signaler_sans_enseignant(self):
        self.assertEqual(m3.signaler_sans_enseignant([seance()]), [])
        self.assertIn("1.5 h (R107)",
                      m3.signaler_sans_enseignant([seance(enseignants=[])])[0])

    def test_totaliser_modules(self):
        heures = [m3.convertir_en_heures(s) for s in
                  (seance(), seance(type="Cours", duree=2.0), seance(code="R101"))]
        modules = m3.totaliser_modules(heures)
        self.assertEqual([m["code"] for m in modules], ["R101", "R107"])
        self.assertEqual((modules[1]["hP"], modules[1]["hETD"]), (3.5, 4.5))

    def test_construire_service(self):
        service = m3.construire_service("X", [
            seance(), seance(formation="BUT3", duree=2.0), seance(formation=None)])
        self.assertEqual([f["formation"] for f in service["formations"]],
                         ["BUT1", "BUT3", m3.FORMATION_INCONNUE])
        self.assertEqual(service["total"]["hETD"], 5.0)

    def test_bilan_invalide_ou_formation_absente(self):
        with self.assertRaises(ValueError):
            m3.rechercher_bilan([], *ANNEE, "BUT4")
        bilan = m3.rechercher_bilan([seance(formation=None)], *ANNEE, "BUT1")
        self.assertIn("sans formation", bilan["avertissements"][0])


class TestVraiExport(unittest.TestCase):
    """Résultats comptés à la main dans data/ADECal.ics (2 au 6/11/2026)."""

    def setUp(self):
        self.seances, _ = m3.charger_fichier(*ANNEE)

    def test_service_de_laurent_rey(self):
        """R316 : 4 TD de 1h30 ; R317 : un TP de 3h et un contrôle de TP de 1h."""
        resultat = m3.rechercher_services(self.seances, *ANNEE, "Laurent Rey")
        total = resultat["services"][0]["total"]
        self.assertEqual(total, {"hC": 0, "hTD": 6.0, "hTP": 3.0, "hcTP": 1.0,
                                 "hcC": 0, "hP": 10.0, "hETD": 10.0})

    def test_bilan_egal_a_la_somme_des_services(self):
        services = m3.rechercher_services(self.seances, *ANNEE)["services"]
        bilan = m3.rechercher_bilan(self.seances, *ANNEE, "BUT2")
        for cle, valeur in bilan["total"].items():
            self.assertAlmostEqual(
                valeur, sum(s["total"][cle] for s in services), msg=cle)
        self.assertGreater(bilan["total"]["hP"], 0)

    def test_enseignant_inconnu(self):
        self.assertEqual(m3.rechercher_services(
            self.seances, *ANNEE, "Personne")["services"], [])


class TestChargement(unittest.TestCase):
    """Chaîne de Yande, avec un téléchargement simulé."""

    def charger(self, telecharger):
        """Appelle charger_seances sans accéder à Internet."""
        with patch("Yande.chargement_ade.telecharger_ical_avec_cache",
                   telecharger):
            return CHARGER(SEMAINE["date_debut"], SEMAINE["date_fin"])

    def test_calendriers_identiques_comptes_une_fois(self):
        texte = m3.FICHIER_ADE.read_text(encoding="utf-8")
        seances, avertissements = self.charger(lambda *_: texte)
        self.assertEqual(seances, m3.charger_fichier(*ANNEE)[0])
        self.assertEqual(len(avertissements), 1)
        self.assertIn("2 événement(s)", avertissements[0])

    def test_seance_sans_type_signalee(self):
        """« SAE 501 » n'a pas de type dans ADE : signalée, jamais comptée."""
        texte = m3.FICHIER_ADE.read_text(encoding="utf-8").replace(
            "SUMMARY:R313 PPP CM", "SUMMARY:SAE 501 Projet")
        seances, avertissements = self.charger(lambda *_: texte)
        self.assertIn("1 séance(s) sans type", avertissements[0])
        bilan = m3.rechercher_bilan(seances, *ANNEE, "BUT2")
        self.assertNotIn("SAE501", [m["code"] for m in bilan["modules"]])

    def test_un_calendrier_en_echec_est_signale(self):
        def telecharger(code, *_):
            if code == CODES_ENSEIGNANTS["BT"]:
                raise ErreurTelechargement("en panne")
            return m3.FICHIER_ADE.read_text(encoding="utf-8")
        seances, avertissements = self.charger(telecharger)
        self.assertGreater(len(seances), 0)
        self.assertIn("1 calendrier(s) non chargé(s)", avertissements[0])

    def test_annee_scolaire_non_configuree(self):
        with self.assertRaisesRegex(ValueError, "01/09/2026"):
            CHARGER("2025-09-01", "2026-08-31")

    def test_tous_les_calendriers_en_echec(self):
        def telecharger(*_):
            raise ErreurTelechargement("UPplanning est injoignable.")
        with self.assertRaisesRegex(dispatcher.ErreurCommande, "injoignable"):
            self.charger(telecharger)


class TestCommandes(unittest.TestCase):
    """Passage par le dispatcher commun, sans téléchargement."""

    def setUp(self):
        remplacement = patch.object(m3, "charger_seances", m3.charger_fichier)
        remplacement.start()
        self.addCleanup(remplacement.stop)

    def envoyer(self, commande, role, params=SEMAINE, **session):
        session.update(identifiant="test", roles=[role],
                       droits=dispatcher.droits_des_roles([role]))
        return dispatcher.traiter_requete(
            {"commande": commande, "params": params}, session)

    def test_enseignant_limite_a_son_service(self):
        demande = {**SEMAINE, "enseignant": "REY LAURENT"}
        reponse = self.envoyer("service_enseignant", "enseignant", demande,
                               enseignant="LEROY ROMAIN")
        self.assertEqual([s["enseignant"] for s in reponse["donnees"]["services"]],
                         ["LEROY ROMAIN"])
        reponse = self.envoyer("service_enseignant", "enseignant", demande)
        self.assertIn("relié à aucun enseignant", reponse["message"])
        self.assertEqual(self.envoyer("bilan_formation", "enseignant")["message"],
                         "Accès refusé")

    def test_directeur_voit_tout(self):
        reponse = self.envoyer("service_enseignant", "directeur_etudes")
        self.assertGreater(len(reponse["donnees"]["services"]), 1)
        self.assertEqual(reponse["donnees"]["avertissements"][0],
                         m3.AVERTISSEMENT_DEMO)

    def test_criteres_verifies_avant_chargement(self):
        with patch.object(m3, "charger_seances") as charger:
            reponse = self.envoyer("bilan_formation", "chef_departement", {})
            self.assertIn("Dates attendues", reponse["message"])
            charger.assert_not_called()
        reponse = self.envoyer("bilan_formation", "chef_departement")
        self.assertIn("BUT1, BUT2 ou BUT3", reponse["message"])
        reponse = self.envoyer("service_enseignant", "chef_departement",
                               {**SEMAINE, "enseignant": 3})
        self.assertIn("invalide", reponse["message"])

    def test_echange_tcp_complet(self):
        cote_client, cote_serveur = socket.socketpair()
        client = ClientReseau()
        client._socket = cote_client
        client._fichier = cote_client.makefile("r", encoding="utf-8")
        fil = threading.Thread(target=gerer_client,
                               args=(cote_serveur, "test"), daemon=True)
        fil.start()
        sel, hache = hacher_mot_de_passe("fictif")
        compte = {"sel": sel, "hache": hache, "roles": ["chef_departement"]}
        with patch("dispatcher.chercher_compte", return_value=compte):
            client.connexion("test", "fictif")
        bilan = client.envoyer("bilan_formation", formation="BUT2", **SEMAINE)
        client.fermer()
        fil.join(2)
        self.assertEqual(bilan["formation"], "BUT2")
        self.assertGreater(len(bilan["modules"]), 0)


if __name__ == "__main__":
    unittest.main()

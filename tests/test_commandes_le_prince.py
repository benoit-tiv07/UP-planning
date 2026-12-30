import sys
from datetime import date
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "UP-planning-programmes"))
import dispatcher
from Le_Prince import commandes_le_prince as commandes


class TestCommandes(unittest.TestCase):
    def envoyer(self, commande, role=None, **params):
        session = {} if role is None else {
            "identifiant": "compte-fictif", "droits": dispatcher.droits_des_roles([role])}
        return dispatcher.traiter_requete(
            {"commande": commande, "params": params}, session)

    def test_refus_avant_chargement(self):
        with patch.object(commandes, "charger_promotions") as charger:
            for nom in ("seances_vacataire", "controles_a_venir", "liste_vacataires"):
                self.assertEqual(self.envoyer(nom)["message"], "Connexion requise")
                self.assertEqual(self.envoyer(nom, "administration")["message"],
                                 "Accès refusé")
            charger.assert_not_called()

    def test_liste_reservee_aux_bons_roles(self):
        for role in ("secretaire", "chef_departement"):
            self.assertEqual(len(self.envoyer("liste_vacataires", role)["donnees"]), 10)
        self.assertEqual(self.envoyer("liste_vacataires", "enseignant")["statut"],
                         "erreur")

    def test_criteres_avant_chargement(self):
        with patch.object(commandes, "charger_promotions") as charger:
            reponse = self.envoyer("seances_vacataire", "secretaire",
                                   vacataire="Tony BOUCHEAU", date_debut="2026-12-08", date_fin="2026-12-07")
            self.assertEqual(reponse["statut"], "erreur")
            reponse = self.envoyer("seances_vacataire", "secretaire",
                date_debut="2026-12-07", date_fin="2026-12-08", vacataire="Inconnu")
            self.assertEqual(reponse["statut"], "erreur")
            charger.assert_not_called()

    def test_chargement_et_absence_de_resultat(self):
        with patch.object(commandes, "charger_promotions", return_value=([], "")) as charger:
            reponse = self.envoyer("seances_vacataire", "secretaire",
                date_debut="2026-12-07", date_fin="2026-12-08", vacataire="Romain LEROY")
            self.assertEqual(reponse["donnees"]["lignes"], [])
            charger.assert_called_once_with(date(2026, 12, 7), date(2026, 12, 8))

    def test_avertissement_du_serveur(self):
        with patch.object(commandes, "charger_promotions", return_value=([], "Résultats partiels.")):
            reponse = self.envoyer("seances_vacataire", "secretaire",
                date_debut="2026-12-07", date_fin="2026-12-08", vacataire="Romain LEROY")
            self.assertEqual(reponse["donnees"]["message"], "Résultats partiels.")

    def test_annee_invalide(self):
        reponse = self.envoyer("controles_a_venir", "chef_departement",
            date_debut="2026-01-01", date_fin="2026-03-01")
        self.assertIn("01/09/2026", reponse["message"])

    def test_orthographe_ade(self):
        noms = self.envoyer("liste_vacataires", "secretaire")["donnees"]
        self.assertIn("Williams MIELON", noms)
        with patch.object(commandes, "charger_promotions", return_value=([], "")):
            reponse = self.envoyer("seances_vacataire", "secretaire",
                vacataire="Williams MIELON", date_debut="2027-01-04", date_fin="2027-01-04")
            self.assertEqual(reponse["donnees"]["message"], "")

    def test_roles_des_controles(self):
        with patch.object(commandes, "charger_promotions", return_value=([], "")), \
                patch.object(commandes, "ZoneInfo", return_value=None):
            for role in ("directeur_etudes", "chef_departement"):
                self.assertEqual(self.envoyer("controles_a_venir", role,
                    date_debut="2026-12-07", date_fin="2026-12-08")["statut"], "ok")
            self.assertEqual(self.envoyer("controles_a_venir", "secretaire")["message"],
                             "Accès refusé")


if __name__ == "__main__":
    unittest.main()

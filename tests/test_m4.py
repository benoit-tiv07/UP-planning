"""
Tests de la partie M4 : comptes en base (requetes_m4.py), hachage
(authentification.py) et commandes connexion/déconnexion (dispatcher.py).

La base est le faux MariaDB de faux_mariadb.py (voir ce fichier pour ses
limites).
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "UP-planning-programmes"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dispatcher  # noqa: E402
import requetes_m4  # noqa: E402
from authentification import verifier_mot_de_passe  # noqa: E402
from faux_mariadb import ConnexionSqlite  # noqa: E402

# Commandes factices pour tester les droits (M1, M2, M3 les définissent
# pour de vrai dans leurs fichiers).
for _nom in ("seances_vacataire", "service_enseignant"):
    if _nom not in dispatcher.COMMANDES:
        dispatcher.commande(_nom)(lambda params, session: [])


def base_avec_roles():
    """Faux base dont la table roles reprend les rôles du dispatcher."""
    connexion = ConnexionSqlite()
    for role in dispatcher.DROITS_PAR_ROLE:
        connexion.base.execute("INSERT INTO roles (nom) VALUES (?)", (role,))
    connexion.base.commit()
    return connexion


class TestComptes(unittest.TestCase):

    def setUp(self):
        self.base = base_avec_roles()

    def test_creer_et_chercher(self):
        requetes_m4.creer_compte("chef", "chef123",
                                 ["enseignant", "chef_departement"],
                                 self.base)
        compte = requetes_m4.chercher_compte("chef", self.base)
        self.assertEqual(compte["roles"], ["chef_departement", "enseignant"])
        self.assertNotIn("chef123", compte["hache"])
        self.assertTrue(verifier_mot_de_passe("chef123", compte["sel"],
                                              compte["hache"]))
        self.assertFalse(verifier_mot_de_passe("faux", compte["sel"],
                                               compte["hache"]))

    def test_compte_inexistant(self):
        self.assertIsNone(requetes_m4.chercher_compte("inconnu", self.base))

    def test_identifiant_en_double(self):
        requetes_m4.creer_compte("admin", "a", ["administration"], self.base)
        with self.assertRaises(ValueError):
            requetes_m4.creer_compte("admin", "b", ["secretaire"], self.base)
        self.assertEqual(self.base.compter("comptes"), 1)

    def test_role_inconnu_ne_cree_rien(self):
        with self.assertRaises(ValueError):
            requetes_m4.creer_compte("x", "mdp",
                                     ["secretaire", "inexistant"], self.base)
        self.assertIsNone(requetes_m4.chercher_compte("x", self.base))
        self.assertEqual(self.base.compter("compte_roles"), 0)

    def test_champs_obligatoires(self):
        for args in (("", "mdp", ["secretaire"]),
                     ("x", "", ["secretaire"]),
                     ("x", "mdp", [])):
            with self.subTest(args=args), self.assertRaises(ValueError):
                requetes_m4.creer_compte(*args, self.base)

    def test_roles_en_double_ignores(self):
        requetes_m4.creer_compte("x", "mdp", ["secretaire", "secretaire"],
                                 self.base)
        self.assertEqual(requetes_m4.chercher_compte("x", self.base)["roles"],
                         ["secretaire"])


class TestConnexion(unittest.TestCase):

    def setUp(self):
        # Isoler les droits M4 des traitements réels des autres membres.
        commandes = {nom: {"public": False, "fonction": lambda p, s: []}
                     for nom in ("seances_vacataire", "service_enseignant")}
        registre = mock.patch.dict(dispatcher.COMMANDES, commandes)
        registre.start()
        self.addCleanup(registre.stop)
        self.base = base_avec_roles()
        requetes_m4.creer_compte("secretaire", "secret123", ["secretaire"],
                                 self.base)
        patcher = mock.patch.object(
            dispatcher, "chercher_compte",
            lambda identifiant: requetes_m4.chercher_compte(identifiant,
                                                            self.base))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.session = {}

    def requete(self, commande, **params):
        return dispatcher.traiter_requete(
            {"commande": commande, "params": params}, self.session)

    def connecter(self):
        return self.requete("connexion", identifiant="secretaire",
                            mot_de_passe="secret123")

    def test_bonne_connexion(self):
        reponse = self.connecter()
        self.assertEqual(reponse["statut"], "ok")
        self.assertEqual(reponse["donnees"]["roles"], ["secretaire"])
        self.assertEqual(reponse["donnees"]["droits"],
                         ["liste_vacataires", "seances_vacataire"])
        self.assertNotIn("enseignant", self.session)

    def test_mauvais_mot_de_passe_et_identifiant_inconnu(self):
        faux_mdp = self.requete("connexion", identifiant="secretaire",
                                mot_de_passe="faux")
        inconnu = self.requete("connexion", identifiant="personne",
                               mot_de_passe="x")
        self.assertEqual(faux_mdp["statut"], "erreur")
        self.assertEqual(faux_mdp["message"], inconnu["message"])
        self.assertNotIn("identifiant", self.session)

    def test_compte_relie_a_un_enseignant(self):
        requetes_m4.creer_compte("prof", "fictif", ["enseignant"], self.base,
                                 enseignant="CAMARDA FLORENT")
        self.requete("connexion", identifiant="prof", mot_de_passe="fictif")
        self.assertEqual(self.session["enseignant"], "CAMARDA FLORENT")
        self.assertIn("liste_enseignements", self.session["droits"])
        # Un autre compte sur la même connexion ne garde pas ce nom
        self.connecter()
        self.assertNotIn("enseignant", self.session)

    def test_changer_mot_de_passe(self):
        requetes_m4.changer_mot_de_passe("secretaire", "nouveau", self.base)
        self.assertEqual(self.connecter()["statut"], "erreur")

    def test_connexion_requise(self):
        self.assertEqual(self.requete("seances_vacataire")["message"],
                         "Connexion requise")

    def test_acces_refuse_et_accorde(self):
        self.connecter()
        self.assertEqual(self.requete("service_enseignant")["message"],
                         "Accès refusé")
        self.assertEqual(self.requete("seances_vacataire")["statut"], "ok")

    def test_deconnexion(self):
        self.connecter()
        self.assertEqual(self.requete("deconnexion")["statut"], "ok")
        self.assertEqual(self.requete("seances_vacataire")["message"],
                         "Connexion requise")

    def test_base_indisponible(self):
        with mock.patch.object(dispatcher, "chercher_compte",
                               side_effect=OSError("base éteinte")):
            reponse = self.connecter()
        self.assertEqual(reponse["message"], "Base de données indisponible")


if __name__ == "__main__":
    unittest.main()

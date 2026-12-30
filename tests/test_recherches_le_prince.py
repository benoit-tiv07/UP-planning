from datetime import date, time, datetime
import unittest

from Le_Prince.traitements_le_prince import (
    VACATAIRES, rechercher_vacataire, verifier_periode, preparer_resultats,
    rechercher_controles,
)


def seance(jour=7, heure=10, **champs):
    resultat = {"date": date(2026, 12, jour), "debut": time(heure),
                "duree": 1.5, "enseignants": ["LEROY ROMAIN"],
                "type": "TP", "salle": "Salle test", "groupes": ["G-test"],
                "code": "R-test", "enseignement": "Enseignement fictif"}
    resultat.update(champs)
    return resultat


class TestVacataires(unittest.TestCase):
    def test_duree_ordre_et_groupes(self):
        entree = [seance(8), seance(7, 14), seance(7, 8, duree=2.25,
                                                       groupes=["A", "B"])]
        lignes = preparer_resultats(entree)
        self.assertEqual([ligne[:2] for ligne in lignes], [
            ["07/12/2026", "08h00"], ["07/12/2026", "14h00"],
            ["08/12/2026", "10h00"]])
        self.assertEqual(lignes[0][2], "2h15")
        self.assertEqual(lignes[0][5], "A, B")
        self.assertEqual(entree[0]["date"], date(2026, 12, 8))
        self.assertEqual(preparer_resultats([]), [])

    def test_enseignant_et_periode_inclusive(self):
        bonnes = [seance(6), seance(8)]
        autres = [seance(5), seance(9), seance(7, enseignants=[]),
                  seance(7, enseignants=["LEROY AUTRE"])]
        resultat = rechercher_vacataire(bonnes + autres, VACATAIRES[0],
                                        "2026-12-06", "2026-12-08")
        self.assertEqual(resultat, bonnes)

    def test_nom_accent_et_ordre(self):
        bonne = seance(enseignants=["LE BARS LOIC"])
        self.assertEqual(rechercher_vacataire(
            [bonne], "Loïc LE BARS", "2026-12-07", "2026-12-07"), [bonne])

    def test_nom_ade_mielon_sans_accepter_un_autre_prenom(self):
        bonne = seance(enseignants=["MIELON WILLIAMS"])
        autre = seance(enseignants=["MIELON WILLIAM"])
        self.assertEqual(rechercher_vacataire(
            [bonne, autre], "Williams MIELON", "2026-12-07", "2026-12-07"), [bonne])

    def test_une_seule_ligne_meme_si_le_nom_est_repete(self):
        cours = seance(enseignants=["Autre", "LEROY ROMAIN", "Romain Leroy"])
        resultat = rechercher_vacataire([cours], "Romain LEROY", "2026-12-07", "2026-12-07")
        self.assertEqual(resultat, [cours])

    def test_controle_sans_sous_type_confirme(self):
        lignes = preparer_resultats([seance(type="ctrl"), seance(type="TP")])
        self.assertEqual(lignes[0][3], "Contrôle")
        self.assertEqual(lignes[1][3], "TP")

    def test_aucun_resultat(self):
        self.assertEqual(rechercher_vacataire(
            [], VACATAIRES[0], "2026-12-07", "2026-12-07"), [])

    def test_statut_non_invente(self):
        with self.assertRaises(ValueError):
            rechercher_vacataire([], "Personne inconnue", "2026-12-07", "2026-12-07")

    def test_dates_invalides(self):
        for debut, fin in [("2026-12-08", "2026-12-07"),
                           ("20261207", "2026-12-08"), ("2026-12-07", "2026-W50-2"),
                           ("2026-02-30", "2026-12-07"), (None, "2026-12-07")]:
            with self.subTest(debut=debut), self.assertRaises(ValueError):
                verifier_periode(debut, fin)


class TestControles(unittest.TestCase):
    def test_controles_futurs_seulement(self):
        bon = seance(7, 11, type="ctrl TP")
        entrees = [seance(6, type="ctrl cours"),
                   seance(7, 9, type="ctrl"), seance(7, 10, type="ctrl"),
                   seance(7, 12, type="TP"), seance(9, type="ctrl"), bon]
        resultat = rechercher_controles(entrees, "2026-12-06", "2026-12-08",
                                         datetime(2026, 12, 7, 10))
        self.assertEqual(resultat, [bon])
        self.assertEqual(preparer_resultats(resultat)[0][3], "Contrôle de TP")

    def test_types_et_tri(self):
        entrees = [seance(8, type="ctrl cours"), seance(7, type="ctrl TP")]
        resultat = rechercher_controles(entrees, "2026-12-07", "2026-12-08",
                                         datetime(2026, 12, 6))
        self.assertEqual(len(resultat), 2)
        self.assertEqual(preparer_resultats(resultat)[0][0], "07/12/2026")
        self.assertEqual(preparer_resultats(resultat)[1][3], "Contrôle de cours")

    def test_periode_invalide_et_vide(self):
        with self.assertRaises(ValueError):
            rechercher_controles([], "2026-12-08", "2026-12-07", datetime.now())
        self.assertEqual(rechercher_controles(
            [], "2026-12-07", "2026-12-08", datetime(2026, 12, 6)), [])


if __name__ == "__main__":
    unittest.main()

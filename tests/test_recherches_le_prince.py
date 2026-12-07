"""Données fictives réservées aux tests des recherches Le Prince."""

from datetime import date, time
import unittest

from Le_Prince.traitements_le_prince import (
    VACATAIRES, rechercher_vacataire, verifier_periode,
)


def seance(jour=7, heure=10, **champs):
    resultat = {"date": date(2026, 12, jour), "debut": time(heure),
                "duree": 1.5, "enseignants": ["LEROY ROMAIN"],
                "type": "TP", "salle": "Salle test", "groupes": ["G-test"],
                "code": "R-test", "enseignement": "Enseignement fictif"}
    resultat.update(champs)
    return resultat


class TestVacataires(unittest.TestCase):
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

    def test_aucun_resultat(self):
        self.assertEqual(rechercher_vacataire(
            [], VACATAIRES[0], "2026-12-07", "2026-12-07"), [])

    def test_statut_non_invente(self):
        with self.assertRaises(ValueError):
            rechercher_vacataire([], "Personne inconnue", "2026-12-07", "2026-12-07")

    def test_dates_invalides(self):
        for debut, fin in [("2026-12-08", "2026-12-07"),
                           ("2026-02-30", "2026-12-07"), (None, "2026-12-07")]:
            with self.subTest(debut=debut), self.assertRaises(ValueError):
                verifier_periode(debut, fin)


if __name__ == "__main__":
    unittest.main()

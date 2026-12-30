from pathlib import Path
import unittest

from Le_Prince.extraction_ade import extraire_contenu, extraire_evenements


class TestExtractionAde(unittest.TestCase):
    def test_fichier_ade_du_depot(self):
        chemin = Path(__file__).resolve().parents[1] / "data" / "ADECal.ics"
        texte = chemin.read_text(encoding="utf-8")
        evenements = extraire_evenements(chemin)
        self.assertEqual(len(evenements), texte.count("BEGIN:VEVENT"))
        self.assertEqual(evenements, extraire_contenu(texte))

    def test_contenu_telecharge_sans_fichier(self):
        texte = ("\ufeffBEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:test\r\n"
                 "DESCRIPTION:A\\nB\r\nSUMMARY:Texte\r\n replié\r\n"
                 "END:VEVENT\r\nEND:VCALENDAR\r\n")
        resultat = extraire_contenu(texte)
        self.assertEqual(resultat[0]["SUMMARY"], "Textereplié")
        self.assertEqual(resultat[0]["DESCRIPTION"], r"A\nB")

    def test_contenu_invalide(self):
        for texte in ("", "<html>Erreur ADE</html>"):
            with self.subTest(texte=texte), self.assertRaises(ValueError):
                extraire_contenu(texte)

    def test_valeurs_brutes_et_lignes_repliees(self):
        texte = (
            "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:fictif\n"
            "DTSTART:20261102T130000Z\nSUMMARY:Texte\n replié\n"
            "DESCRIPTION:\\nGROUPE\\nNOM\\n(Updated :12:00)\n"
            "X-TEST;LANGUAGE=fr: valeur:conservée \n"
            "END:VEVENT\nEND:VCALENDAR\n"
        )
        evenement = extraire_contenu(texte)[0]
        self.assertEqual(evenement["SUMMARY"], "Textereplié")
        self.assertEqual(evenement["DTSTART"], "20261102T130000Z")
        self.assertEqual(evenement["DESCRIPTION"], r"\nGROUPE\nNOM\n(Updated :12:00)")
        self.assertEqual(evenement["X-TEST;LANGUAGE=fr"], " valeur:conservée ")
        self.assertNotIn("LOCATION", evenement)

    def test_ordre_et_doublons_conserves(self):
        evenement = "BEGIN:VEVENT\nUID:meme-uid-fictif\nEND:VEVENT\n"
        self.assertEqual(len(extraire_contenu(
            "BEGIN:VCALENDAR\n" + evenement * 2 + "END:VCALENDAR")), 2)

    def test_repli_tabulation_et_crlf(self):
        resultat = extraire_contenu(
            "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:A\r\n\tB\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n")
        self.assertEqual(resultat[0]["SUMMARY"], "AB")

    def test_structures_invalides_signalees(self):
        for contenu in ("invalide", "BEGIN:VEVENT\nUID:x",
                        "BEGIN:VEVENT\nUID:x\nUID:y\nEND:VEVENT",
                        "BEGIN:VEVENT\nBEGIN:VALARM\nEND:VALARM\nEND:VEVENT"):
            with self.subTest(contenu=contenu), self.assertRaises(ValueError):
                extraire_contenu("BEGIN:VCALENDAR\n" + contenu + "\nEND:VCALENDAR")


if __name__ == "__main__":
    unittest.main()

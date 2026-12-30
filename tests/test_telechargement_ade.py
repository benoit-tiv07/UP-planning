"""Tests du téléchargement ADE et de la chaîne de chargement.

Aucun accès à Internet : un petit serveur HTTP local joue le rôle d'UPplanning.
"""
import re
import socket
import threading
import time
from datetime import date
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from Yande import telechargement_ade as tele
from Yande import chargement_ade
from Yande.chargement_ade import (CODES_ENSEIGNANTS, charger_seances,
                                  charger_seances_enseignants,
                                  charger_seances_serveur,
                                  extracteur_par_defaut, periode_par_defaut)
from Yande.telechargement_ade import (ErreurTelechargement, construire_url,
                                      telecharger_ical,
                                      telecharger_ical_avec_cache,
                                      vider_cache, verifier_ical)


def _vevent(uid, titre="R304 Services d'annuaires TP",
            debut="20261102T130000Z", fin="20261102T160000Z"):
    return ("BEGIN:VEVENT\r\nDTSTAMP:20261104T090451Z\r\n"
            f"DTSTART:{debut}\r\nDTEND:{fin}\r\nSUMMARY:{titre}\r\n"
            "LOCATION:RT28 [I04]\r\n"
            "DESCRIPTION:\\n\\nRT2 TP1 FA S3\\nCOIRAULT PATRICK\\n\\n"
            "(Updated :08/07/2026 18:12)\r\n"
            f"UID:{uid}\r\nEND:VEVENT\r\n")


def _ics(*evenements):
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + "".join(evenements)
            + "END:VCALENDAR\r\n")


A, B, C = _vevent("A"), _vevent("B", debut="20261103T080000Z",
                                fin="20261103T110000Z"), _vevent("C")
# Réponses du faux UPplanning selon le paramètre "resources".
REPONSES = {"1": (200, _ics(A, B)), "2": (200, _ics(B, C)),
            "3": (404, "introuvable"), "4": (200, "<html>Erreur</html>"),
            "5": (200, _ics(A))}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        requete = urlparse(self.path)
        parametres = parse_qs(requete.query)
        self.server.requetes.append(parametres)
        code_ressource = parametres.get("resources", [""])[0]
        if code_ressource == "5":      # réponse volontairement lente
            time.sleep(1.0)
        statut, corps = REPONSES.get(code_ressource, (404, "inconnu"))
        donnees = corps.encode("utf-8")
        self.send_response(statut)
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def serveur():
    http = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    http.requetes = []
    fil = threading.Thread(target=http.serve_forever, daemon=True)
    fil.start()
    yield http
    http.shutdown()
    http.server_close()


@pytest.fixture
def url_locale(serveur):
    vider_cache()
    serveur.requetes.clear()
    return f"http://127.0.0.1:{serveur.server_address[1]}/cal.jsp"


DEBUT, FIN = date(2026, 11, 2), date(2026, 11, 6)


def _extraire_simple(texte):
    """Extraction minimale, indépendante du module de Le Prince."""
    evenements = []
    for bloc in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", texte, re.S):
        evenement = {}
        for ligne in bloc.strip().splitlines():
            nom, valeur = ligne.split(":", 1)
            evenement[nom] = valeur
        evenements.append(evenement)
    return evenements


# ---------- construire_url ----------

def test_url_conforme_au_sujet():
    url = construire_url(7113, date(2026, 1, 1), date(2026, 3, 20))
    assert url == (
        "https://upplanning.appli.univ-poitiers.fr/jsp/custom/modules/"
        "plannings/anonymous_cal.jsp?resources=7113&projectId=17"
        "&calType=ical&firstDate=2026-01-01&lastDate=2026-03-20")


def test_url_projet_personnalise():
    assert "projectId=16" in construire_url(1, DEBUT, FIN, projet=16)


@pytest.mark.parametrize("ressource", [0, -5, "4417", 4.5, None, True])
def test_url_ressource_invalide(ressource):
    with pytest.raises(ValueError):
        construire_url(ressource, DEBUT, FIN)


def test_url_periode_invalide():
    with pytest.raises(ValueError):
        construire_url(1, FIN, DEBUT)
    with pytest.raises(ValueError):
        construire_url(1, "2026-11-02", FIN)
    with pytest.raises(ValueError):
        construire_url(1, None, FIN)


def test_url_une_seule_journee():
    assert "firstDate=2026-11-02&lastDate=2026-11-02" in construire_url(
        1, DEBUT, DEBUT)


# ---------- verifier_ical ----------

def test_verifier_ical():
    texte = _ics(A)
    assert verifier_ical(texte) == texte
    with pytest.raises(ErreurTelechargement):
        verifier_ical("<html>Erreur</html>")
    with pytest.raises(ErreurTelechargement):
        verifier_ical("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\n")
    with pytest.raises(ErreurTelechargement):
        verifier_ical("")


# ---------- telecharger_ical ----------

def test_telechargement_reussi(url_locale, serveur):
    texte = telecharger_ical(1, DEBUT, FIN, url_base=url_locale)
    assert texte == REPONSES["1"][1]
    requete = serveur.requetes[0]
    assert requete["resources"] == ["1"]
    assert requete["projectId"] == ["17"]
    assert requete["calType"] == ["ical"]
    assert requete["firstDate"] == ["2026-11-02"]
    assert requete["lastDate"] == ["2026-11-06"]


def test_erreur_http(url_locale):
    with pytest.raises(ErreurTelechargement, match="404"):
        telecharger_ical(3, DEBUT, FIN, url_base=url_locale)


def test_reponse_qui_nest_pas_un_calendrier(url_locale):
    with pytest.raises(ErreurTelechargement, match="iCalendar"):
        telecharger_ical(4, DEBUT, FIN, url_base=url_locale)


def test_delai_depasse(url_locale):
    with pytest.raises(ErreurTelechargement, match="injoignable|lent"):
        telecharger_ical(5, DEBUT, FIN, delai=0.2, url_base=url_locale)


def test_serveur_injoignable():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with pytest.raises(ErreurTelechargement, match="injoignable"):
        telecharger_ical(1, DEBUT, FIN, delai=1,
                         url_base=f"http://127.0.0.1:{port}/cal.jsp")


def test_parametres_invalides_ne_contactent_pas_le_serveur(url_locale,
                                                           serveur):
    with pytest.raises(ValueError):
        telecharger_ical(-1, DEBUT, FIN, url_base=url_locale)
    assert serveur.requetes == []


# ---------- cache ----------

def test_cache_evite_un_second_telechargement(url_locale, serveur):
    heure = [100.0]
    appel = partial(telecharger_ical_avec_cache, 1, DEBUT, FIN,
                    url_base=url_locale, duree_cache=300,
                    horloge=lambda: heure[0])
    premier = appel()
    heure[0] += 299
    assert appel() == premier
    assert len(serveur.requetes) == 1
    heure[0] += 2                       # 301 s après : la mémoire est périmée
    appel()
    assert len(serveur.requetes) == 2


def test_cache_distingue_les_ressources_et_periodes(url_locale, serveur):
    telecharger_ical_avec_cache(1, DEBUT, FIN, url_base=url_locale)
    telecharger_ical_avec_cache(2, DEBUT, FIN, url_base=url_locale)
    telecharger_ical_avec_cache(1, DEBUT, date(2026, 11, 7),
                                url_base=url_locale)
    assert len(serveur.requetes) == 3


def test_cache_ne_garde_pas_les_erreurs(url_locale, serveur):
    for _ in range(2):
        with pytest.raises(ErreurTelechargement):
            telecharger_ical_avec_cache(3, DEBUT, FIN, url_base=url_locale)
    assert len(serveur.requetes) == 2


def test_cache_desactive_et_vidage(url_locale, serveur):
    telecharger_ical_avec_cache(1, DEBUT, FIN, url_base=url_locale,
                                duree_cache=0)
    telecharger_ical_avec_cache(1, DEBUT, FIN, url_base=url_locale,
                                duree_cache=0)
    assert len(serveur.requetes) == 2
    telecharger_ical_avec_cache(1, DEBUT, FIN, url_base=url_locale)
    assert len(serveur.requetes) == 2      # servi par la mémoire
    vider_cache()
    telecharger_ical_avec_cache(1, DEBUT, FIN, url_base=url_locale)
    assert len(serveur.requetes) == 3


# ---------- chaîne de chargement ----------

def _telecharger_local(url_locale):
    return lambda ressource, debut, fin, projet: telecharger_ical(
        ressource, debut, fin, projet, url_base=url_locale)


def test_chargement_fusionne_sans_doublon(url_locale):
    seances, rejets, erreurs = charger_seances(
        [1, 2], DEBUT, FIN, extraire=_extraire_simple,
        telecharger=_telecharger_local(url_locale))
    assert sorted(s["uid"] for s in seances) == ["A", "B", "C"]
    assert erreurs == []
    assert [r[1] for r in rejets] == []


def test_chargement_une_ressource_en_erreur_ne_bloque_pas_les_autres(
        url_locale):
    seances, _, erreurs = charger_seances(
        [1, 3, 4], DEBUT, FIN, extraire=_extraire_simple,
        telecharger=_telecharger_local(url_locale))
    assert sorted(s["uid"] for s in seances) == ["A", "B"]
    assert [e[0] for e in erreurs] == [3, 4]
    assert "404" in erreurs[0][1]


def test_chargement_tout_echoue(url_locale):
    seances, rejets, erreurs = charger_seances(
        [3], DEBUT, FIN, extraire=_extraire_simple,
        telecharger=_telecharger_local(url_locale))
    assert seances == [] and rejets == [] and len(erreurs) == 1


def test_chargement_aucune_ressource():
    assert charger_seances([], DEBUT, FIN, extraire=_extraire_simple,
                           telecharger=lambda *a: "") == ([], [], [])


def test_chargement_periode_invalide():
    with pytest.raises(ValueError):
        charger_seances([1], FIN, DEBUT, extraire=_extraire_simple)
    with pytest.raises(ValueError):
        charger_seances([1], None, FIN, extraire=_extraire_simple)


def test_chargement_resultats_nettoyes(url_locale):
    seances, _, _ = charger_seances(
        [1], DEBUT, FIN, extraire=_extraire_simple,
        telecharger=_telecharger_local(url_locale))
    a = next(s for s in seances if s["uid"] == "A")
    assert a["code"] == "R304" and a["type"] == "TP"
    assert a["groupes"] == ["RT2 TP1 FA S3"]
    assert a["enseignants"] == ["COIRAULT PATRICK"]


def test_evenement_hors_enseignement_est_rejete(url_locale):
    def telecharger(ressource, debut, fin, projet):
        return _ics(A, _vevent("EVAL", titre="Evaluation des enseignements S3"))
    seances, rejets, _ = charger_seances([1], DEBUT, FIN,
                                         extraire=_extraire_simple,
                                         telecharger=telecharger)
    assert [s["uid"] for s in seances] == ["A"]
    assert len(rejets) == 1


def test_rejet_present_dans_plusieurs_calendriers_signale_une_fois():
    def telecharger(ressource, debut, fin, projet):
        return _ics(A, _vevent("EVAL", titre="Evaluation des enseignements S3"))
    seances, rejets, _ = charger_seances([1, 2, 3], DEBUT, FIN,
                                         extraire=_extraire_simple,
                                         telecharger=telecharger)
    assert [s["uid"] for s in seances] == ["A"]
    assert len(rejets) == 1


def test_chargement_avec_extraction_de_le_prince(url_locale):
    try:
        extraire = extracteur_par_defaut()
    except ImportError:
        pytest.skip("Le_Prince/extraction_ade.py introuvable")
    seances, _, erreurs = charger_seances(
        [1, 2], DEBUT, FIN, extraire=extraire,
        telecharger=_telecharger_local(url_locale))
    assert sorted(s["uid"] for s in seances) == ["A", "B", "C"]
    assert erreurs == []


def test_chargement_calendrier_mal_forme(url_locale):
    def extraire(texte):
        raise ValueError("Calendrier iCalendar incomplet.")
    _, _, erreurs = charger_seances(
        [1], DEBUT, FIN, extraire=extraire,
        telecharger=_telecharger_local(url_locale))
    assert erreurs == [(1, "Calendrier iCalendar incomplet.")]


def test_codes_enseignants():
    assert len(CODES_ENSEIGNANTS) == 12
    assert CODES_ENSEIGNANTS["BT"] == 12146
    assert CODES_ENSEIGNANTS["FC"] == 1444
    assert len(set(CODES_ENSEIGNANTS.values())) == 12
    assert 4417 not in CODES_ENSEIGNANTS.values()   # ancien code, faux


def test_chargement_des_enseignants_et_des_promotions(url_locale):
    appels = []

    def telecharger(ressource, debut, fin, projet):
        appels.append(ressource)
        return _ics(A)
    seances, _, erreurs = charger_seances_enseignants(
        DEBUT, FIN, extraire=_extraire_simple, telecharger=telecharger)
    assert sorted(appels) == sorted(list(CODES_ENSEIGNANTS.values())
                                    + chargement_ade.CODES_PROMOTIONS)
    assert [s["uid"] for s in seances] == ["A"]      # 15 fois la même séance
    assert erreurs == []


def test_module_expose_les_constantes():
    assert tele.PROJET_PAR_DEFAUT == 17
    assert tele.URL_BASE.startswith("https://upplanning.")


# ---------- branchement serveur, période par défaut, parallélisme ----------

def test_periode_par_defaut():
    assert periode_par_defaut(date(2026, 12, 29)) == ("2026-09-01",
                                                      "2027-08-31")
    assert periode_par_defaut(date(2027, 3, 10)) == ("2026-09-01",
                                                     "2027-08-31")
    assert periode_par_defaut(date(2027, 8, 31)) == ("2026-09-01",
                                                     "2027-08-31")
    assert periode_par_defaut(date(2027, 9, 1)) == ("2027-09-01",
                                                    "2028-08-31")


def test_serveur_dates_invalides():
    for debut, fin in [("2026-13-01", "2026-12-31"), ("hier", "demain"),
                       (None, "2026-12-31"), ("02/11/2026", "06/11/2026")]:
        with pytest.raises(ValueError, match="AAAA-MM-JJ"):
            charger_seances_serveur(debut, fin)


def test_serveur_periode_inversee():
    with pytest.raises(ValueError, match="précéder"):
        charger_seances_serveur("2026-11-06", "2026-11-02")


def test_serveur_retourne_les_seances(monkeypatch):
    attendu = [{"uid": "A"}]
    monkeypatch.setattr(chargement_ade, "charger_seances_enseignants",
                        lambda debut, fin: (attendu, [], []))
    assert charger_seances_serveur("2026-11-02", "2026-11-06") == attendu


def test_serveur_erreur_partielle_tolérée(monkeypatch):
    monkeypatch.setattr(chargement_ade, "charger_seances_enseignants",
                        lambda d, f: ([{"uid": "A"}], [], [(1, "panne")]))
    assert charger_seances_serveur("2026-11-02", "2026-11-06") == [
        {"uid": "A"}]


def test_serveur_tout_est_indisponible(monkeypatch):
    monkeypatch.setattr(chargement_ade, "charger_seances_enseignants",
                        lambda d, f: ([], [], [(1, "UPplanning injoignable")]))
    with pytest.raises(ValueError, match="indisponibles.*injoignable"):
        charger_seances_serveur("2026-11-02", "2026-11-06")


def test_serveur_periode_sans_seance_n_est_pas_une_erreur(monkeypatch):
    monkeypatch.setattr(chargement_ade, "charger_seances_enseignants",
                        lambda d, f: ([], [], []))
    assert charger_seances_serveur("2026-11-02", "2026-11-06") == []


def test_telechargements_en_parallele():
    """12 ressources lentes (0,3 s) doivent prendre bien moins de 12 x 0,3 s."""
    def telecharger(ressource, debut, fin, projet):
        time.sleep(0.3)
        return _ics(A)
    debut = time.time()
    seances, _, erreurs = charger_seances(
        list(range(1, 13)), DEBUT, FIN, extraire=_extraire_simple,
        telecharger=telecharger)
    assert time.time() - debut < 1.5
    assert [s["uid"] for s in seances] == ["A"] and erreurs == []


def test_ordre_des_erreurs_conserve_avec_le_parallelisme(url_locale):
    _, _, erreurs = charger_seances(
        [3, 1, 4], DEBUT, FIN, extraire=_extraire_simple,
        telecharger=_telecharger_local(url_locale))
    assert [e[0] for e in erreurs] == [3, 4]


def test_promotions_ajoutees_aux_enseignants(monkeypatch):
    appels = []

    def telecharger(ressource, debut, fin, projet):
        appels.append(ressource)
        return _ics(A)
    monkeypatch.setattr(chargement_ade, "CODES_PROMOTIONS",
                        [9999, 12146])                  # 12146 = déjà BT
    charger_seances_enseignants(DEBUT, FIN, extraire=_extraire_simple,
                                telecharger=telecharger)
    assert sorted(appels) == sorted(list(CODES_ENSEIGNANTS.values()) + [9999])


# ---------- promotions, certificat HTTPS ----------

def test_promotions_de_le_prince():
    assert chargement_ade.CODES_PROMOTIONS == [3311, 3326, 18850]
    assert chargement_ade.PROJET_PROMOTIONS == 17


def test_charger_promotions_utilise_les_trois_calendriers(monkeypatch):
    recus = {}

    def faux(ressources, debut, fin, **options):
        recus.update(ressources=list(ressources), options=options)
        return [{"uid": "A"}], [], []
    monkeypatch.setattr(chargement_ade, "charger_seances", faux)
    seances, message = chargement_ade.charger_promotions(DEBUT, FIN)
    assert seances == [{"uid": "A"}] and message == ""
    assert recus["ressources"] == [3311, 3326, 18850]
    assert recus["options"] == {"projet": 17}


def test_charger_promotions_resultat_partiel(monkeypatch):
    monkeypatch.setattr(chargement_ade, "charger_seances",
                        lambda r, d, f, **o: ([{"uid": "A"}], [],
                                              [(3311, "panne")]))
    seances, message = chargement_ade.charger_promotions(DEBUT, FIN)
    assert len(seances) == 1
    assert message == "Résultats partiels. 1 calendrier(s) inaccessible(s)."


def test_charger_promotions_aucun_calendrier(monkeypatch):
    monkeypatch.setattr(chargement_ade, "charger_seances",
                        lambda r, d, f, **o: ([], [], [(c, "x") for c in r]))
    with pytest.raises(ValueError, match="Aucun calendrier"):
        chargement_ade.charger_promotions(DEBUT, FIN)


@pytest.mark.parametrize("debut, fin", [(date(2026, 8, 31), date(2026, 11, 6)),
                                        (date(2026, 11, 2), date(2027, 9, 1))])
def test_charger_promotions_hors_annee_universitaire(debut, fin):
    with pytest.raises(ValueError, match="01/09/2026 au 31/08/2027"):
        chargement_ade.charger_promotions(debut, fin)


def test_erreur_de_certificat_https(monkeypatch):
    import ssl
    import urllib.error

    def refuser(*arguments, **options):
        raise urllib.error.URLError(ssl.SSLCertVerificationError("x"))
    monkeypatch.setattr(tele.urllib.request, "urlopen", refuser)
    with pytest.raises(ErreurTelechargement, match="certificat"):
        telecharger_ical(1, DEBUT, FIN)

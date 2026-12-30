"""Tests des commandes serveur M2 (le dispatcher réel est remplacé par un faux)."""
import importlib
import json
import sys
import types
from datetime import date, time

import pytest

SEANCES = [
    {"uid": "1", "date": date(2026, 11, 3), "debut": time(9, 0),
     "duree": 3.0, "type": "TP", "salle": "RT28", "groupes": ["RT2 TP2 FI S3"],
     "enseignants": ["LAIZE ANNE SOPHIE"], "code": "R304",
     "enseignement": "Services d'annuaires", "formation": "BUT2"},
    {"uid": "2", "date": date(2026, 11, 2), "debut": time(14, 0),
     "duree": 3.0, "type": "TP", "salle": "RT28", "groupes": ["RT2 TP1 FA S3"],
     "enseignants": ["COIRAULT PATRICK"], "code": "R304",
     "enseignement": "Services d'annuaires", "formation": "BUT2"},
    {"uid": "3", "date": date(2026, 11, 2), "debut": time(8, 0),
     "duree": 2.0, "type": "TP auto", "salle": "RT05", "groupes": ["RT2 TP3 FI S3"],
     "enseignants": [], "code": "R305",
     "enseignement": "Transmissions", "formation": "BUT2"},
]


@pytest.fixture
def cmd(monkeypatch):
    """Importe commandes_yande avec un faux dispatcher et des séances fictives."""
    faux = types.ModuleType("dispatcher")
    faux.COMMANDES = {}

    class ErreurCommande(Exception):
        pass

    def commande(nom, public=False):
        def enregistrer(fonction):
            faux.COMMANDES[nom] = fonction
            return fonction
        return enregistrer
    faux.ErreurCommande, faux.commande = ErreurCommande, commande
    monkeypatch.setitem(sys.modules, "dispatcher", faux)
    monkeypatch.delitem(sys.modules, "Yande.commandes_yande", raising=False)
    module = importlib.import_module("Yande.commandes_yande")
    appels = []

    def charger(debut, fin):
        appels.append((debut, fin))
        return list(SEANCES)
    monkeypatch.setattr(module, "charger_seances_serveur", charger)
    module.appels = appels
    module.faux = faux
    return module


def test_commandes_enregistrees(cmd):
    assert set(cmd.faux.COMMANDES) == {"liste_enseignements",
                                       "sequence_enseignement"}


def test_liste_enseignements(cmd):
    assert cmd.liste_enseignements({}, {}) == [
        ["R304", "Services d'annuaires"], ["R305", "Transmissions"]]


def test_liste_utilise_l_annee_universitaire(cmd):
    cmd.liste_enseignements({}, {})
    debut, fin = cmd.appels[0]
    assert debut.endswith("-09-01") and fin.endswith("-08-31")


def test_sequence_filtre_et_trie(cmd):
    lignes = cmd.sequence_enseignement({"code": "R304"}, {})
    assert [l[0] for l in lignes] == ["02-11-2026", "03-11-2026"]
    assert lignes[0] == ["02-11-2026", "14h00", "3h00", "TP", "RT28",
                         "RT2 TP1 FA S3", "COIRAULT PATRICK"]


def test_sequence_seance_sans_enseignant(cmd):
    lignes = cmd.sequence_enseignement({"code": "R305"}, {})
    assert len(lignes) == 1 and lignes[0][6] == ""


def test_sequence_enseignement_inconnu_donne_une_liste_vide(cmd):
    assert cmd.sequence_enseignement({"code": "R999"}, {}) == []


def test_sequence_transmet_la_periode(cmd):
    cmd.sequence_enseignement({"code": "R304", "date_debut": "2026-11-02",
                               "date_fin": "2026-11-06"}, {})
    assert cmd.appels[-1] == ("2026-11-02", "2026-11-06")


@pytest.mark.parametrize("params", [{}, {"code": ""}, {"code": "  "},
                                    {"code": None}, {"code": 304}])
def test_sequence_code_obligatoire(cmd, params):
    with pytest.raises(cmd.ErreurCommande, match="Choisissez"):
        cmd.sequence_enseignement(params, {})
    assert cmd.appels == []


def test_sequence_periode_incomplete(cmd):
    with pytest.raises(cmd.ErreurCommande, match="deux dates"):
        cmd.sequence_enseignement({"code": "R304",
                                   "date_debut": "2026-11-02"}, {})


def test_sequence_dates_invalides(cmd):
    with pytest.raises(cmd.ErreurCommande, match="AAAA-MM-JJ"):
        cmd.sequence_enseignement({"code": "R304", "date_debut": "02/11/2026",
                                   "date_fin": "06/11/2026"}, {})


def test_sequence_periode_inversee(cmd):
    with pytest.raises(cmd.ErreurCommande, match="précéder"):
        cmd.sequence_enseignement({"code": "R304", "date_debut": "2026-11-06",
                                   "date_fin": "2026-11-02"}, {})


def test_donnees_ade_indisponibles(cmd, monkeypatch):
    def charger(debut, fin):
        raise ValueError("Données ADE indisponibles : UPplanning injoignable")
    monkeypatch.setattr(cmd, "charger_seances_serveur", charger)
    with pytest.raises(cmd.ErreurCommande, match="indisponibles"):
        cmd.sequence_enseignement({"code": "R304"}, {})
    with pytest.raises(cmd.ErreurCommande, match="indisponibles"):
        cmd.liste_enseignements({}, {})


def test_reponses_compatibles_json(cmd):
    json.dumps(cmd.liste_enseignements({}, {}))
    json.dumps(cmd.sequence_enseignement({"code": "R304"}, {}))

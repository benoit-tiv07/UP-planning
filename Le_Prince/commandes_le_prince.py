"""Commandes Le Prince importées par le serveur commun.

À l'intégration, remplacer charger_seances par la fonction de Yande :
deux dates ISO en entrée, liste de séances nettoyées en sortie.
Le téléchargement et le nettoyage restent exécutés côté serveur.
"""

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dispatcher import commande, ErreurCommande
from Le_Prince.traitements_le_prince import (
    VACATAIRES, verifier_periode, rechercher_vacataire,
    rechercher_controles, preparer_resultats,
)


def charger_seances(debut, fin):
    """Point de branchement du téléchargement et du nettoyage communs."""
    raise ErreurCommande("Données ADE indisponibles : module commun à brancher.")


def periode(params):
    """Valide les critères avant tout téléchargement."""
    debut, fin = params.get("date_debut"), params.get("date_fin")
    verifier_periode(debut, fin)
    return debut, fin


@commande("liste_vacataires")
def liste_vacataires(params, session):
    """Renvoie la liste officielle fournie par l'enseignant."""
    return VACATAIRES.copy()


@commande("seances_vacataire")
def seances_vacataire(params, session):
    """Recherche les séances ; les droits sont vérifiés par le dispatcher."""
    try:
        debut, fin = periode(params)
        vacataire = params.get("vacataire")
        if vacataire not in VACATAIRES:
            raise ValueError("Choisissez un vacataire de la liste officielle.")
        seances = charger_seances(debut, fin)
        return preparer_resultats(rechercher_vacataire(
            seances, vacataire, debut, fin))
    except ValueError as erreur:
        raise ErreurCommande(str(erreur)) from None


@commande("controles_a_venir")
def controles_a_venir(params, session):
    """Recherche les contrôles futurs à l'heure de Paris."""
    try:
        debut, fin = periode(params)
        seances = charger_seances(debut, fin)
        maintenant = datetime.now(ZoneInfo("Europe/Paris"))
        return preparer_resultats(rechercher_controles(
            seances, debut, fin, maintenant), controle=True)
    except ZoneInfoNotFoundError:
        raise ErreurCommande("Fuseau Europe/Paris indisponible sur le serveur.") from None
    except ValueError as erreur:
        raise ErreurCommande(str(erreur)) from None

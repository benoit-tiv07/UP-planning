from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dispatcher import COMMANDES, ErreurCommande
from Le_Prince import traitements_le_prince as traitements
from Yande.chargement_ade import charger_promotions


def liste_vacataires(params, session):
    return traitements.VACATAIRES.copy()


def rechercher(params, vacataire=None):
    debut = params.get("date_debut")
    fin = params.get("date_fin")
    try:
        premier, dernier = traitements.verifier_periode(debut, fin)
        seances, message = charger_promotions(premier, dernier)
        if vacataire is None:
            maintenant = datetime.now(ZoneInfo("Europe/Paris"))
            resultat = traitements.rechercher_controles(seances, debut, fin, maintenant)
        else:
            resultat = traitements.rechercher_vacataire(seances, vacataire, debut, fin)

        return {"lignes": traitements.preparer_resultats(resultat), "message": message}
    except ZoneInfoNotFoundError:
        raise ErreurCommande("Fuseau Europe/Paris indisponible sur le serveur.")
    except ValueError as erreur:
        raise ErreurCommande(str(erreur))


def seances_vacataire(params, session):
    nom = params.get("vacataire")
    if nom not in traitements.VACATAIRES:
        raise ErreurCommande("Choisissez un vacataire de la liste officielle.")
    return rechercher(params, nom)


def controles_a_venir(params, session):
    return rechercher(params)


COMMANDES["liste_vacataires"] = {"fonction": liste_vacataires, "public": False}
COMMANDES["seances_vacataire"] = {"fonction": seances_vacataire, "public": False}
COMMANDES["controles_a_venir"] = {"fonction": controles_a_venir, "public": False}

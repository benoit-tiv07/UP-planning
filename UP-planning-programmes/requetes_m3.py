"""Service d'un enseignant et bilans par formation (partie M3)."""

from datetime import date, datetime, timedelta
from pathlib import Path

from calculs_heures import (
    calculer_bilans_par_formation, calculer_service, calculer_total_general,
)
from dispatcher import commande, ErreurCommande
from Le_Prince.extraction_ade import extraire_evenements
from Le_Prince.traitements_le_prince import nom_comparable, verifier_periode
from Yande import chargement_ade
from Yande.nettoyage_ade import nettoyer_evenements

FORMATIONS = ["BUT1", "BUT2", "BUT3"]
FORMATION_INCONNUE = "Non précisée"
ROLES_TOUS_SERVICES = ["directeur_etudes", "chef_departement"]
CLE_PAR_TYPE = {
    "Cours": "hC",
    "TD": "hTD",
    "TP": "hTP",
    "ctrl cours": "hcC",
    "ctrl TP": "hcTP",
}
FICHIER_ADE = Path(__file__).resolve().parents[1] / "data" / "ADECal.ics"
PROJET_ADE = 17
DEBUT_ANNEE = date(2026, 9, 1)
FIN_ANNEE = date(2027, 8, 31)
RESSOURCES_ADE = {
    "BT": 12146, "LR": 10386, "PC": 1871, "AKD": 3610, "BF": 4567,
    "ASCL": 7617, "FC": 1444, "FL": 7728, "SC": 2065, "NV": 12714,
    "VV": 12492, "IB": 18368,
}
AVERTISSEMENT_DEMO = "Démonstration : données du fichier ADECal.ics."
AVERTISSEMENT_VACATAIRES = (
    "Seuls les calendriers des 12 enseignants connus sont chargés : "
    "des séances de vacataires peuvent manquer.")


def charger_seances(debut, fin):
    """Télécharge les séances des enseignants et signale ce qui manque."""
    debut, fin = verifier_periode(debut, fin)
    if debut < DEBUT_ANNEE or fin > FIN_ANNEE:
        raise ValueError("Choisissez des dates entre le 01/09/2026 "
                         "et le 31/08/2027.")
    seances, rejets, erreurs = chargement_ade.charger_seances(
        list(RESSOURCES_ADE.values()), debut, fin, projet=PROJET_ADE)
    if len(erreurs) == len(RESSOURCES_ADE):
        raise ErreurCommande(f"Aucun calendrier chargé. {erreurs[0][1]}")
    avertissements = [AVERTISSEMENT_VACATAIRES]
    if erreurs:
        numeros = [numero for numero, message in erreurs]
        noms = [nom for nom, numero in RESSOURCES_ADE.items()
                if numero in numeros]
        avertissements.append("Calendriers non chargés, heures manquantes : "
                              + ", ".join(noms) + ".")
    rejets_rt = [evenement for evenement, raison in rejets
                 if "\\nRT" in evenement.get("DESCRIPTION", "")]
    if rejets_rt:
        avertissements.append(f"{len(rejets_rt)} événement(s) RT au titre non "
                              "reconnu, non compté(s) (réunions, examens...).")
    return seances, avertissements


def charger_fichier(debut, fin):
    """Lit le fichier ADE local, pour la démonstration sans réseau."""
    seances, rejets = nettoyer_evenements(extraire_evenements(FICHIER_ADE))
    return seances, [AVERTISSEMENT_DEMO]


def convertir_en_heures(seance):
    """Range la durée d'une séance dans la bonne colonne (hC, hTD, hTP...)."""
    cle = CLE_PAR_TYPE[seance["type"]]
    return {
        "formation": seance["formation"] or FORMATION_INCONNUE,
        "code": seance["code"],
        "enseignement": seance["enseignement"],
        cle: seance["duree"],
        "hP": seance["duree"],
    }


def filtrer_seances(seances, debut, fin):
    """Garde les séances de la période, sans les TP en autonomie."""
    debut, fin = verifier_periode(debut, fin)
    resultat = []
    for seance in seances:
        if debut <= seance["date"] <= fin and seance["type"] != "TP auto":
            resultat.append(seance)
    return resultat


def repartir_par_enseignant(seances):
    """Renvoie {enseignant: ses séances} en comptant chaque séance une fois."""
    noms = {}
    resultat = {}
    deja_vues = set()
    for seance in seances:
        for nom in seance["enseignants"]:
            nom = noms.setdefault(" ".join(nom_comparable(nom)), nom)
            cle = (nom, seance["date"], seance["debut"], seance["duree"],
                   seance["type"], seance["code"])
            if cle not in deja_vues:
                deja_vues.add(cle)
                resultat.setdefault(nom, []).append(seance)
    return dict(sorted(resultat.items()))


def signaler_chevauchements(enseignant, seances):
    """Renvoie un message pour chaque séance commencée avant la fin d'une autre."""
    messages = []
    derniere_fin = datetime.min
    for seance in sorted(seances, key=lambda s: (s["date"], s["debut"])):
        debut = datetime.combine(seance["date"], seance["debut"])
        if debut < derniere_fin:
            messages.append(
                f"{enseignant} : {seance['code']} du {debut:%d/%m/%Y à %Hh%M} "
                "chevauche une autre séance (les deux sont comptées).")
        fin = debut + timedelta(hours=seance["duree"])
        derniere_fin = max(derniere_fin, fin)
    return messages


def signaler_sans_enseignant(seances):
    """Renvoie un message sur les séances non comptées, faute d'enseignant."""
    sans = [s for s in seances if not s["enseignants"]]
    if not sans:
        return []
    codes = ", ".join(sorted({s["code"] for s in sans}))
    heures = sum(s["duree"] for s in sans)
    return [f"{len(sans)} séance(s) sans enseignant dans ADE, "
            f"non comptée(s) : {heures} h ({codes})."]


def totaliser_modules(heures):
    """Additionne les heures de chaque module."""
    modules = []
    for code in sorted({h["code"] for h in heures}):
        lignes = [h for h in heures if h["code"] == code]
        module = calculer_service(lignes)
        module["code"] = code
        module["enseignement"] = lignes[0]["enseignement"]
        modules.append(module)
    return modules


def construire_service(enseignant, seances):
    """Construit le service d'un enseignant : modules, sous-totaux et total."""
    heures = [convertir_en_heures(s) for s in seances]
    bilans = calculer_bilans_par_formation(heures)
    formations = []
    for nom in sorted(bilans):
        lignes = [h for h in heures if h["formation"] == nom]
        formations.append({
            "formation": nom,
            "modules": totaliser_modules(lignes),
            "total": bilans[nom],
        })
    return {
        "enseignant": enseignant,
        "formations": formations,
        "total": calculer_total_general(bilans),
    }


def rechercher_services(seances, debut, fin, enseignant=None):
    """Calcule le service d'un enseignant, ou de tous si aucun n'est donné."""
    seances = filtrer_seances(seances, debut, fin)
    services = []
    avertissements = []
    if enseignant is None:
        avertissements = signaler_sans_enseignant(seances)
    for nom, liste in repartir_par_enseignant(seances).items():
        if (enseignant is None
                or nom_comparable(nom) == nom_comparable(enseignant)):
            services.append(construire_service(nom, liste))
            avertissements += signaler_chevauchements(nom, liste)
    return {"services": services, "avertissements": avertissements}


def rechercher_bilan(seances, debut, fin, formation):
    """Calcule les heures de chaque module d'une promotion."""
    if formation not in FORMATIONS:
        raise ValueError("Choisissez BUT1, BUT2 ou BUT3.")
    seances = filtrer_seances(seances, debut, fin)
    promotion = [s for s in seances if s["formation"] == formation]
    heures = []
    for liste in repartir_par_enseignant(promotion).values():
        for seance in liste:
            heures.append(convertir_en_heures(seance))

    avertissements = signaler_sans_enseignant(promotion)
    inconnues = [s for s in seances if s["formation"] is None]
    if inconnues:
        avertissements.append(f"{len(inconnues)} séance(s) sans formation "
                              "reconnue, absente(s) des bilans.")
    return {
        "formation": formation,
        "modules": totaliser_modules(heures),
        "total": calculer_service(heures),
        "avertissements": avertissements,
    }


def choisir_enseignant(params, session):
    """Renvoie l'enseignant demandé, ou celui du compte pour un enseignant."""
    for role in session.get("roles", []):
        if role in ROLES_TOUS_SERVICES:
            nom = params.get("enseignant") or None
            if nom is not None and not isinstance(nom, str):
                raise ErreurCommande("Nom d'enseignant invalide.")
            return nom
    if not session.get("enseignant"):
        raise ErreurCommande("Votre compte n'est relié à aucun enseignant.")
    return session["enseignant"]


def executer(params, recherche, critere):
    """Vérifie les dates, charge les séances et lance la recherche."""
    debut = params.get("date_debut")
    fin = params.get("date_fin")
    try:
        verifier_periode(debut, fin)
        seances, avertissements = charger_seances(debut, fin)
        resultat = recherche(seances, debut, fin, critere)
    except ValueError as erreur:
        raise ErreurCommande(str(erreur)) from None
    resultat["avertissements"] = avertissements + resultat["avertissements"]
    return resultat


@commande("service_enseignant")
def service_enseignant(params, session):
    """Commande du serveur : service d'un ou de tous les enseignants."""
    enseignant = choisir_enseignant(params, session)
    return executer(params, rechercher_services, enseignant)


@commande("bilan_formation")
def bilan_formation(params, session):
    """Commande du serveur : bilan d'une promotion."""
    return executer(params, rechercher_bilan, params.get("formation"))

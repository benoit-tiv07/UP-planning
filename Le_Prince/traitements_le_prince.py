from datetime import date
import unicodedata

VACATAIRES = [
    "Romain LEROY", "Tony BOUCHEAU", "Bertrand HOUMEAU", "Dylan SAVIN",
    "Maxime CHARTIER", "Olivier JODET", "Loïc LE BARS", "Mickaël BARON",
    "Williams MIELON", "Serge DEWAILLY",
]
TYPES_CONTROLES = ("ctrl", "ctrl cours", "ctrl tp", "contrôle", "controle")


def verifier_periode(debut, fin):
    try:
        premiere = date.fromisoformat(debut)
        derniere = date.fromisoformat(fin)
        if premiere.isoformat() != debut or derniere.isoformat() != fin:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("Dates attendues au format AAAA-MM-JJ.")
    if premiere > derniere:
        raise ValueError("La date de début doit précéder la date de fin.")
    return premiere, derniere


def nom_comparable(nom):
    texte = ""
    for caractere in unicodedata.normalize("NFD", nom.lower()):
        if not unicodedata.combining(caractere):
            texte = texte + caractere
    return sorted(texte.split())


def rechercher_vacataire(seances, vacataire, debut, fin):
    debut, fin = verifier_periode(debut, fin)
    if vacataire not in VACATAIRES:
        raise ValueError("Choisissez un vacataire de la liste officielle.")
    cible = nom_comparable(vacataire)
    resultat = []
    for seance in seances:
        if seance["date"] < debut or seance["date"] > fin:
            continue
        for nom in seance["enseignants"]:
            if nom_comparable(nom) == cible:
                resultat.append(seance)
                break
    return resultat


def horaire(seance):
    return seance["date"], seance["debut"]


def rechercher_controles(seances, debut, fin, maintenant):
    debut, fin = verifier_periode(debut, fin)
    instant = maintenant.date(), maintenant.time()
    resultat = []
    for seance in seances:
        if seance["type"].lower() not in TYPES_CONTROLES:
            continue
        if seance["date"] < debut or seance["date"] > fin:
            continue
        if horaire(seance) > instant:
            resultat.append(seance)
    return resultat


def preparer_resultats(seances):
    resultat = []
    for seance in sorted(seances, key=horaire):
        minutes = round(seance["duree"] * 60)
        if minutes < 1:
            raise ValueError("La durée d'une séance doit être positive.")
        type_seance = seance["type"]
        if type_seance.lower() == "ctrl tp":
            type_seance = "Contrôle de TP"
        elif type_seance.lower() == "ctrl cours":
            type_seance = "Contrôle de cours"
        elif type_seance.lower() in TYPES_CONTROLES:
            type_seance = "Contrôle"
        resultat.append([
            seance["date"].strftime("%d/%m/%Y"),
            seance["debut"].strftime("%Hh%M"),
            f"{minutes // 60}h{minutes % 60:02d}",
            type_seance, seance["salle"],
            ", ".join(seance["groupes"]),
            seance["code"] + " — " + seance["enseignement"],
        ])
    return resultat

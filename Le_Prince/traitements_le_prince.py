"""Recherches côté serveur dans les séances nettoyées par Yande."""

from datetime import date
import unicodedata

VACATAIRES = [
    "Romain LEROY", "Tony BOUCHEAU", "Bertrand HOUMEAU", "Dylan SAVIN",
    "Maxime CHARTIER", "Olivier JODET", "Loïc LE BARS", "Mickaël BARON",
    "William MIELON", "Serge DEWAILLY",
]


def verifier_periode(debut, fin):
    """Convertit deux dates ISO et refuse les périodes inversées."""
    try:
        debut, fin = date.fromisoformat(debut), date.fromisoformat(fin)
    except (TypeError, ValueError):
        raise ValueError("Dates attendues au format AAAA-MM-JJ.") from None
    if debut > fin:
        raise ValueError("La date de début doit précéder la date de fin.")
    return debut, fin


def nom_comparable(nom):
    """Accepte NOM Prénom et Prénom NOM, avec ou sans accents."""
    texte = unicodedata.normalize("NFD", nom.casefold())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return sorted(texte.split())


def rechercher_vacataire(seances, vacataire, debut, fin):
    """Sélectionne le vacataire officiel et la période, bornes incluses."""
    debut, fin = verifier_periode(debut, fin)
    if vacataire not in VACATAIRES:
        raise ValueError("Choisissez un vacataire de la liste officielle.")
    resultat = []
    for seance in seances:
        if debut <= seance["date"] <= fin and any(
                nom_comparable(nom) == nom_comparable(vacataire)
                for nom in seance["enseignants"]):
            resultat.append(seance)
    return resultat

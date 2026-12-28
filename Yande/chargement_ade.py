"""Chaîne ADE côté serveur : téléchargement, extraction, nettoyage.

    UPplanning --(telechargement_ade)--> texte .ics
               --(Le_Prince/extraction_ade)--> événements bruts
               --(nettoyage_ade)--> séances au format commun

Plusieurs ressources peuvent être chargées en une fois : leurs événements sont
fusionnés puis nettoyés ensemble, donc une même séance trouvée dans plusieurs
calendriers (par exemple un TP à trois enseignants) n'est conservée qu'une
fois (même uid).

Auteur : Ndèye Yandé Seck
Créé le : 2026-12-25
Dernière modification : 2026-12-25
"""
from Yande.nettoyage_ade import RAISON_DOUBLON, nettoyer_evenements
from Yande.telechargement_ade import (PROJET_PAR_DEFAUT, ErreurTelechargement,
                                      telecharger_ical_avec_cache)

# Codes ADE des enseignants, fournis par M. Tremblais (initiales -> code).
CODES_ENSEIGNANTS = {
    "BT": 4417, "LR": 3720, "PC": 2139, "AKD": 11312, "BF": 18995,
    "ASCL": 4430, "FC": 20699, "FL": 5219, "SC": 34111, "NV": 38532,
    "VV": 17893, "IB": 43676,
}


def extracteur_par_defaut():
    """Retourne la fonction d'extraction de Le Prince (extraire_contenu).

    Cherche d'abord Le_Prince.extraction_ade (lancement depuis la racine du
    dépôt), puis extraction_ade (fichier dans le dossier courant).

    :return: fonction texte iCalendar -> liste d'événements bruts
    :rtype: callable
    :raises ImportError: si aucun des deux modules n'est trouvé

    Exemple :
        >>> extracteur_par_defaut()          # doctest: +SKIP
    """
    try:
        from Le_Prince.extraction_ade import extraire_contenu
    except ImportError:
        try:
            from extraction_ade import extraire_contenu
        except ImportError:
            raise ImportError(
                "Module d'extraction introuvable : lance le programme depuis "
                "la racine du dépôt (Le_Prince/extraction_ade.py).") from None
    return extraire_contenu


def _sans_repetition(rejets):
    """Supprime les rejets répétés (même uid et même raison).

    Un événement hors enseignement présent dans plusieurs calendriers ne doit
    être signalé qu'une fois.

    :param rejets: liste de (événement, raison)
    :type rejets: list[tuple[dict, str]]
    :return: liste sans répétition, dans l'ordre d'apparition
    :rtype: list[tuple[dict, str]]

    Exemple :
        >>> e = {"UID": "1"}
        >>> _sans_repetition([(e, "x"), (e, "x"), (e, "y")])
        [({'UID': '1'}, 'x'), ({'UID': '1'}, 'y')]
    """
    vus, uniques = set(), []
    for evenement, raison in rejets:
        cle = (evenement.get("UID"), raison)
        if cle not in vus:
            vus.add(cle)
            uniques.append((evenement, raison))
    return uniques


def charger_seances(ressources, date_debut, date_fin, extraire=None,
                    telecharger=None, projet=PROJET_PAR_DEFAUT):
    """Télécharge, extrait et nettoie les séances de plusieurs ressources.

    Un échec sur une ressource n'empêche pas de traiter les autres : il est
    signalé dans la liste des erreurs.

    :param ressources: codes ADE à charger
    :type ressources: list[int]
    :param date_debut: première date de la période
    :type date_debut: datetime.date
    :param date_fin: dernière date de la période
    :type date_fin: datetime.date
    :param extraire: fonction texte -> événements bruts ; par défaut
        l'extraction de Le Prince
    :type extraire: callable | None
    :param telecharger: fonction (ressource, debut, fin, projet) -> texte ; par
        défaut le téléchargement avec mémoire de quelques minutes
    :type telecharger: callable | None
    :param projet: identifiant du projet ADE
    :type projet: int
    :return: (séances, rejets, erreurs) ; séances sans doublon d'uid, rejets =
        liste de (événement, raison) pour les événements inutilisables (les
        doublons entre calendriers ne sont pas signalés), erreurs = liste de
        (ressource, message) pour les ressources non chargées
    :rtype: tuple[list[dict], list[tuple], list[tuple]]
    :raises ValueError: si une date manque ou si la période est inversée
    :raises ImportError: si aucune fonction d'extraction n'est disponible

    Exemple :
        >>> charger_seances([], None, None)
        Traceback (most recent call last):
        ...
        ValueError: La période doit avoir une date de début et une date de fin.
    """
    if date_debut is None or date_fin is None:
        raise ValueError(
            "La période doit avoir une date de début et une date de fin.")
    if date_debut > date_fin:
        raise ValueError("La date de début est postérieure à la date de fin.")
    if extraire is None:
        extraire = extracteur_par_defaut()
    if telecharger is None:
        telecharger = telecharger_ical_avec_cache

    evenements, erreurs = [], []
    for ressource in ressources:
        try:
            texte = telecharger(ressource, date_debut, date_fin, projet)
            evenements.extend(extraire(texte))
        except (ErreurTelechargement, ValueError) as erreur:
            erreurs.append((ressource, str(erreur)))
    seances, rejets = nettoyer_evenements(evenements)
    # Une séance présente dans plusieurs calendriers est normale : ce n'est
    # pas un rejet à signaler.
    rejets = _sans_repetition(
        [r for r in rejets if r[1] != RAISON_DOUBLON])
    return seances, rejets, erreurs


def charger_seances_enseignants(date_debut, date_fin, **options):
    """Charge les séances des 12 enseignants dont le code est connu.

    :param date_debut: première date de la période
    :type date_debut: datetime.date
    :param date_fin: dernière date de la période
    :type date_fin: datetime.date
    :param options: arguments facultatifs de charger_seances (extraire,
        telecharger, projet)
    :return: (séances, rejets, erreurs), voir charger_seances
    :rtype: tuple

    Exemple :
        >>> len(CODES_ENSEIGNANTS)
        12
    """
    return charger_seances(list(CODES_ENSEIGNANTS.values()), date_debut,
                           date_fin, **options)

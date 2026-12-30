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
Dernière modification : 2026-12-30
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from Yande.nettoyage_ade import RAISON_DOUBLON, nettoyer_evenements
from Yande.telechargement_ade import (PROJET_PAR_DEFAUT, ErreurTelechargement,
                                      telecharger_ical_avec_cache)

# Numéros ADE (paramètre "resources" du téléchargement) des 12 enseignants,
# trouvés par Assaad dans requetes_m3.py. Attention : ce ne sont pas les
# « codes » donnés par M. Tremblais (4417, 3720...), qui désignent d'autres
# calendriers.
CODES_ENSEIGNANTS = {
    "BT": 12146, "LR": 10386, "PC": 1871, "AKD": 3610, "BF": 4567,
    "ASCL": 7617, "FC": 1444, "FL": 7728, "SC": 2065, "NV": 12714,
    "VV": 12492, "IB": 18368,
}

# Calendriers complets (vacataires compris) de BUT1, BUT2 et BUT3 R&T de
# Châtellerault, année 2026-2027.
CODES_PROMOTIONS = [3311, 3326, 18850]
PROJET_PROMOTIONS = 17

# Nombre maximal de téléchargements simultanés.
TELECHARGEMENTS_SIMULTANES = 8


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

    Les ressources sont téléchargées en parallèle (jusqu'à
    TELECHARGEMENTS_SIMULTANES à la fois), ce qui limite l'attente au délai
    d'un seul téléchargement. Un échec sur une ressource n'empêche pas de
    traiter les autres : il est signalé dans la liste des erreurs.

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

    def charger_une(ressource):
        try:
            texte = telecharger(ressource, date_debut, date_fin, projet)
            return ressource, extraire(texte), None
        except (ErreurTelechargement, ValueError) as erreur:
            return ressource, [], str(erreur)

    ressources = list(ressources)
    evenements, erreurs = [], []
    if ressources:
        taches = min(TELECHARGEMENTS_SIMULTANES, len(ressources))
        with ThreadPoolExecutor(max_workers=taches) as pool:
            for ressource, trouves, message in pool.map(charger_une,
                                                        ressources):
                if message is None:
                    evenements.extend(trouves)
                else:
                    erreurs.append((ressource, message))
    seances, rejets = nettoyer_evenements(evenements)
    # Une séance présente dans plusieurs calendriers est normale : ce n'est
    # pas un rejet à signaler.
    rejets = _sans_repetition(
        [r for r in rejets if r[1] != RAISON_DOUBLON])
    return seances, rejets, erreurs


def charger_promotions(debut, fin):
    """Charge les calendriers complets des promotions BUT1, BUT2 et BUT3.

    Contrairement aux calendriers des enseignants, ils contiennent aussi les
    séances des vacataires.

    :param debut: première date, dans l'année universitaire 2026-2027
    :type debut: datetime.date
    :param fin: dernière date
    :type fin: datetime.date
    :return: (séances, message) ; le message est vide, ou signale un résultat
        partiel quand certains calendriers n'ont pas pu être chargés
    :rtype: tuple[list[dict], str]
    :raises ValueError: si la période sort de l'année universitaire ou si
        aucun calendrier n'a pu être chargé

    Exemple :
        >>> charger_promotions(date(2025, 1, 1), date(2025, 2, 1))
        Traceback (most recent call last):
        ...
        ValueError: Choisissez une période du 01/09/2026 au 31/08/2027.
    """
    if debut < date(2026, 9, 1) or fin > date(2027, 8, 31):
        raise ValueError("Choisissez une période du 01/09/2026 au 31/08/2027.")
    seances, _, erreurs = charger_seances(CODES_PROMOTIONS, debut, fin,
                                          projet=PROJET_PROMOTIONS)
    if len(erreurs) == len(CODES_PROMOTIONS):
        raise ValueError("Aucun calendrier chargé. Réessayez plus tard.")
    message = ""
    if erreurs:
        message = (f"Résultats partiels. {len(erreurs)} calendrier(s) "
                   "inaccessible(s).")
    return seances, message


def charger_seances_enseignants(date_debut, date_fin, **options):
    """Charge les séances des 12 enseignants et des 3 promotions.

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
    ressources = list(CODES_ENSEIGNANTS.values()) + [
        c for c in CODES_PROMOTIONS if c not in CODES_ENSEIGNANTS.values()]
    return charger_seances(ressources, date_debut, date_fin, **options)


def periode_par_defaut(aujourdhui=None):
    """Retourne l'année universitaire en cours (1er septembre au 31 août).

    :param aujourdhui: date de référence ; par défaut la date du jour
    :type aujourdhui: datetime.date | None
    :return: (date de début, date de fin) au format AAAA-MM-JJ
    :rtype: tuple[str, str]

    Exemple :
        >>> periode_par_defaut(date(2026, 12, 29))
        ('2026-09-01', '2027-08-31')
        >>> periode_par_defaut(date(2027, 3, 10))
        ('2026-09-01', '2027-08-31')
    """
    aujourdhui = aujourdhui or date.today()
    annee = aujourdhui.year if aujourdhui.month >= 9 else aujourdhui.year - 1
    return f"{annee}-09-01", f"{annee + 1}-08-31"


def charger_seances_serveur(date_debut, date_fin):
    """Point de branchement pour les commandes du serveur.

    Prend deux dates ISO (comme envoyées par les clients) et retourne la liste
    des séances nettoyées des enseignants connus sur cette période. C'est la
    fonction qui remplace ``charger_seances`` dans Le_Prince/commandes_le_prince.py.

    Si certains calendriers ne peuvent pas être téléchargés, les séances des
    autres sont retournées ; si aucun ne peut l'être, une erreur est levée.

    :param date_debut: première date, AAAA-MM-JJ
    :type date_debut: str
    :param date_fin: dernière date, AAAA-MM-JJ
    :type date_fin: str
    :return: séances nettoyées (format commun, voir format_seance.rst)
    :rtype: list[dict]
    :raises ValueError: si une date est invalide, si la période est inversée
        ou si les données ADE sont indisponibles (message affichable au client)

    Exemple :
        >>> charger_seances_serveur("2026-13-01", "2026-12-31")
        Traceback (most recent call last):
        ...
        ValueError: Dates attendues au format AAAA-MM-JJ.
    """
    try:
        debut = date.fromisoformat(date_debut)
        fin = date.fromisoformat(date_fin)
    except (TypeError, ValueError):
        raise ValueError("Dates attendues au format AAAA-MM-JJ.") from None
    if debut > fin:
        raise ValueError("La date de début doit précéder la date de fin.")
    seances, _, erreurs = charger_seances_enseignants(debut, fin)
    if not seances and erreurs:
        raise ValueError("Données ADE indisponibles : " + erreurs[0][1])
    return seances

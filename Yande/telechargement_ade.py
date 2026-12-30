"""Téléchargement automatique des calendriers iCalendar d'UPplanning.

Le serveur de l'application appelle ce module pour obtenir, au moment de la
requête d'un client, le calendrier d'une ressource (enseignant, groupe,
enseignement...) sur une période. Le texte renvoyé est ensuite transmis à
l'extraction (Le_Prince/extraction_ade.py) puis au nettoyage
(Yande/nettoyage_ade.py).

Seule la bibliothèque standard de Python est utilisée.

Adresse interrogée (exemple du sujet) :
    https://upplanning.appli.univ-poitiers.fr/jsp/custom/modules/plannings/
    anonymous_cal.jsp?resources=7113&projectId=17&calType=ical
    &firstDate=2026-01-01&lastDate=2026-03-20

Le sujet donne http et le projet 16 ; l'année 2026-2027 est le projet 17 et
le téléchargement en http échoue souvent, d'où https.

Auteur : Ndèye Yandé Seck
Créé le : 2026-12-25
Dernière modification : 2026-12-30
"""
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

URL_BASE = ("https://upplanning.appli.univ-poitiers.fr/jsp/custom/modules/"
            "plannings/anonymous_cal.jsp")
PROJET_PAR_DEFAUT = 17      # année 2026-2027 (16 = année précédente)
DELAI_SECONDES = 15
DUREE_CACHE_SECONDES = 300
TAILLE_MAX_OCTETS = 10 * 1024 * 1024

_cache = {}
_verrou = threading.Lock()


class ErreurTelechargement(Exception):
    """Le calendrier n'a pas pu être obtenu.

    Causes : UPplanning injoignable ou trop lent, réponse HTTP en erreur,
    contenu qui n'est pas un calendrier iCalendar. Le message est écrit pour
    pouvoir être affiché tel quel à l'utilisateur.
    """


def _est_une_date(valeur):
    """Retourne True pour un objet date (et non datetime).

    :param valeur: objet à tester
    :type valeur: object
    :return: True si c'est un datetime.date
    :rtype: bool

    Exemple :
        >>> _est_une_date(date(2026, 11, 2)), _est_une_date("2026-11-02")
        (True, False)
    """
    return isinstance(valeur, date) and not isinstance(valeur, datetime)


def construire_url(ressource, date_debut, date_fin, projet=PROJET_PAR_DEFAUT,
                   url_base=URL_BASE):
    """Construit l'adresse de téléchargement d'un calendrier.

    :param ressource: code ADE de la ressource (entier strictement positif)
    :type ressource: int
    :param date_debut: première date de la période
    :type date_debut: datetime.date
    :param date_fin: dernière date de la période (>= date_debut)
    :type date_fin: datetime.date
    :param projet: identifiant du projet ADE (année universitaire)
    :type projet: int
    :param url_base: adresse du service (modifiable pour les tests)
    :type url_base: str
    :return: adresse complète
    :rtype: str
    :raises ValueError: si la ressource n'est pas un entier positif, si une
        date n'est pas une date ou si le début est après la fin

    Exemple :
        >>> construire_url(7113, date(2026, 1, 1), date(2026, 3, 20),
        ...                url_base="http://h/cal.jsp")
        'http://h/cal.jsp?resources=7113&projectId=17&calType=ical&firstDate=2026-01-01&lastDate=2026-03-20'
    """
    if isinstance(ressource, bool) or not isinstance(ressource, int) \
            or ressource <= 0:
        raise ValueError("La ressource doit être un entier positif "
                         "(code ADE).")
    if not (_est_une_date(date_debut) and _est_une_date(date_fin)):
        raise ValueError("Les bornes de la période doivent être des dates.")
    if date_debut > date_fin:
        raise ValueError("La date de début est postérieure à la date de fin.")
    parametres = [("resources", ressource), ("projectId", projet),
                  ("calType", "ical"), ("firstDate", date_debut.isoformat()),
                  ("lastDate", date_fin.isoformat())]
    return url_base + "?" + urllib.parse.urlencode(parametres)


def verifier_ical(texte):
    """Vérifie que le texte reçu ressemble à un calendrier complet.

    :param texte: contenu reçu d'UPplanning
    :type texte: str
    :return: le texte, inchangé
    :rtype: str
    :raises ErreurTelechargement: si le début ou la fin du calendrier manque
        (page d'erreur HTML, réponse coupée...)

    Exemple :
        >>> verifier_ical("BEGIN:VCALENDAR\\nEND:VCALENDAR\\n")[:15]
        'BEGIN:VCALENDAR'
        >>> try:
        ...     verifier_ical("<html>Erreur</html>")
        ... except ErreurTelechargement as erreur:
        ...     print(erreur)
        La réponse d'UPplanning n'est pas un calendrier iCalendar.
    """
    contenu = texte.strip()
    if not contenu.startswith("BEGIN:VCALENDAR"):
        raise ErreurTelechargement(
            "La réponse d'UPplanning n'est pas un calendrier iCalendar.")
    if not contenu.endswith("END:VCALENDAR"):
        raise ErreurTelechargement(
            "Le calendrier reçu d'UPplanning est incomplet.")
    return texte


def telecharger_ical(ressource, date_debut, date_fin,
                     projet=PROJET_PAR_DEFAUT, delai=DELAI_SECONDES,
                     url_base=URL_BASE):
    """Télécharge le calendrier iCalendar d'une ressource sur une période.

    :param ressource: code ADE de la ressource
    :type ressource: int
    :param date_debut: première date de la période
    :type date_debut: datetime.date
    :param date_fin: dernière date de la période
    :type date_fin: datetime.date
    :param projet: identifiant du projet ADE
    :type projet: int
    :param delai: temps maximal d'attente, en secondes
    :type delai: float
    :param url_base: adresse du service (modifiable pour les tests)
    :type url_base: str
    :return: contenu du fichier .ics (texte)
    :rtype: str
    :raises ValueError: si les paramètres sont invalides (voir construire_url)
    :raises ErreurTelechargement: si UPplanning est injoignable, trop lent,
        répond par une erreur HTTP ou renvoie autre chose qu'un calendrier

    Exemple :
        >>> telecharger_ical(4417, date(2026, 11, 2), date(2026, 11, 6))  # doctest: +SKIP
    """
    url = construire_url(ressource, date_debut, date_fin, projet, url_base)
    requete = urllib.request.Request(
        url, headers={"User-Agent": "UPplanning-SAE/1.0"})
    try:
        with urllib.request.urlopen(requete, timeout=delai) as reponse:
            octets = reponse.read(TAILLE_MAX_OCTETS + 1)
    except urllib.error.HTTPError as erreur:
        raise ErreurTelechargement(
            f"UPplanning a répondu avec l'erreur HTTP {erreur.code}."
        ) from None
    except urllib.error.URLError as erreur:
        if isinstance(erreur.reason, ssl.SSLError):
            raise ErreurTelechargement(
                "Connexion HTTPS refusée : certificat d'UPplanning non "
                "reconnu par cet ordinateur.") from None
        raise ErreurTelechargement(
            "UPplanning est injoignable ou trop lent à répondre.") from None
    except OSError:
        raise ErreurTelechargement(
            "UPplanning est injoignable ou trop lent à répondre.") from None
    if len(octets) > TAILLE_MAX_OCTETS:
        raise ErreurTelechargement("La réponse d'UPplanning est trop "
                                   "volumineuse.")
    try:
        texte = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ErreurTelechargement(
            "La réponse d'UPplanning est illisible (encodage inattendu)."
        ) from None
    return verifier_ical(texte)


def telecharger_ical_avec_cache(ressource, date_debut, date_fin,
                                projet=PROJET_PAR_DEFAUT,
                                delai=DELAI_SECONDES, url_base=URL_BASE,
                                duree_cache=DUREE_CACHE_SECONDES,
                                horloge=time.monotonic):
    """Comme telecharger_ical, avec une mémoire de quelques minutes.

    Évite de retélécharger le même calendrier à chaque requête d'un client,
    tout en restant à jour (les données ADE peuvent changer). Utilisable par
    plusieurs clients en même temps.

    :param duree_cache: durée de conservation, en secondes (0 = désactivé)
    :type duree_cache: float
    :param horloge: fonction donnant l'heure en secondes (modifiable pour les
        tests)
    :type horloge: callable
    :return: contenu du fichier .ics
    :rtype: str
    :raises ValueError: voir telecharger_ical
    :raises ErreurTelechargement: voir telecharger_ical

    Exemple :
        >>> vider_cache()
    """
    cle = construire_url(ressource, date_debut, date_fin, projet, url_base)
    with _verrou:
        entree = _cache.get(cle)
        if entree is not None and horloge() - entree[0] < duree_cache:
            return entree[1]
    texte = telecharger_ical(ressource, date_debut, date_fin, projet, delai,
                             url_base)
    with _verrou:
        _cache[cle] = (horloge(), texte)
    return texte


def vider_cache():
    """Vide la mémoire des calendriers téléchargés.

    Exemple :
        >>> vider_cache()
    """
    with _verrou:
        _cache.clear()

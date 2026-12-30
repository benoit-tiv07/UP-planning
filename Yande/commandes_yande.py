"""Commandes M2 importées par le serveur commun (séquence d'enseignement).

Pour brancher ces commandes, dans UP-planning-programmes/serveur.py :

    import Yande.commandes_yande   # M2 : sequence_enseignement

et dans dispatcher.py (DROITS_PAR_ROLE), ajouter "liste_enseignements" aux
rôles "enseignant" et "chef_departement" (``sequence_enseignement`` y figure
déjà). Le dispatcher vérifie la session et les droits avant d'appeler ces
fonctions.

Les données viennent de Yande.chargement_ade.charger_seances_serveur
(téléchargement, extraction et nettoyage faits côté serveur).

Auteur : Ndèye Yandé Seck
Créé le : 2026-12-29
Dernière modification : 2026-12-29
"""
from datetime import date

from dispatcher import ErreurCommande, commande
from Yande.chargement_ade import charger_seances_serveur, periode_par_defaut
from Yande.traitements_m2 import lister_enseignements, preparer_sequence


def _periode(params):
    """Lit la période des paramètres, ou prend l'année universitaire en cours.

    :param params: paramètres envoyés par le client ("date_debut" et
        "date_fin" au format AAAA-MM-JJ, à donner ensemble ou pas du tout)
    :type params: dict
    :return: (date de début, date de fin) au format AAAA-MM-JJ
    :rtype: tuple[str, str]
    :raises ErreurCommande: si une seule date est donnée, si un format est
        invalide ou si la période est inversée

    Exemple :
        >>> _periode({"date_debut": "2026-11-02", "date_fin": "2026-11-06"})  # doctest: +SKIP
        ('2026-11-02', '2026-11-06')
    """
    debut, fin = params.get("date_debut"), params.get("date_fin")
    if not debut and not fin:
        return periode_par_defaut()
    if not debut or not fin:
        raise ErreurCommande("Donnez les deux dates de la période, ou aucune.")
    try:
        premiere, derniere = date.fromisoformat(debut), date.fromisoformat(fin)
    except (TypeError, ValueError):
        raise ErreurCommande("Dates attendues au format AAAA-MM-JJ.") from None
    if premiere > derniere:
        raise ErreurCommande("La date de début doit précéder la date de fin.")
    return debut, fin


@commande("liste_enseignements")
def liste_enseignements(params, session):
    """Renvoie les enseignements de l'année universitaire en cours.

    :param params: non utilisé
    :type params: dict
    :param session: informations de l'utilisateur connecté
    :type session: dict
    :return: liste de couples [code, nom], triée par code
    :rtype: list[list[str]]
    :raises ErreurCommande: si les données ADE sont indisponibles

    Exemple :
        >>> liste_enseignements({}, {})          # doctest: +SKIP
    """
    debut, fin = periode_par_defaut()
    try:
        seances = charger_seances_serveur(debut, fin)
    except ValueError as erreur:
        raise ErreurCommande(str(erreur)) from None
    return [list(couple) for couple in lister_enseignements(seances)]


@commande("sequence_enseignement")
def sequence_enseignement(params, session):
    """Renvoie les séances d'un enseignement, en ordre chronologique.

    :param params: dictionnaire avec "code" (obligatoire, par exemple "R304")
        et, facultatifs, "date_debut" et "date_fin" (AAAA-MM-JJ) ; sans dates,
        toute l'année universitaire est utilisée
    :type params: dict
    :param session: informations de l'utilisateur connecté
    :type session: dict
    :return: lignes de 7 textes : date, début, durée, type, salle, groupes,
        enseignants ; liste vide si l'enseignement n'a aucune séance
    :rtype: list[list[str]]
    :raises ErreurCommande: si le code manque, si la période est invalide ou
        si les données ADE sont indisponibles

    Exemple :
        >>> sequence_enseignement({"code": "R304"}, {})   # doctest: +SKIP
    """
    code = params.get("code")
    if not isinstance(code, str) or not code.strip():
        raise ErreurCommande("Choisissez un enseignement.")
    debut, fin = _periode(params)
    try:
        seances = charger_seances_serveur(debut, fin)
        return preparer_sequence(seances, code=code.strip())
    except ValueError as erreur:
        raise ErreurCommande(str(erreur)) from None

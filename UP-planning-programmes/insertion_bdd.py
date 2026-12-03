"""
Insertion des séances ADE dans la base MariaDB (partie M4).

Schéma : docs/schema_upplanning.sql (tables enseignants, enseignements,
formations, groupes, seances, seance_enseignants, seance_groupes).

Chaîne complète :
    ADECal.ics -> extraire_evenements (Le_Prince/extraction_ade.py)
               -> nettoyer_evenements (Yande/nettoyage_ade.py)
               -> inserer_seances (ce module)

Une séance est un dictionnaire produit par nettoyage_ade.py : uid, date
(datetime.date), debut (datetime.time), duree (heures), type, salle,
groupes (liste), enseignants (liste), code, enseignement, formation.

Lancement (la base doit exister ; configuration dans base_donnees.py) :
    python3 UP-planning-programmes/insertion_bdd.py data/ADECal.ics

Dépendance : PyMySQL (voir base_donnees.py).

Auteur : Benoît (M4)
Créé le : 2026-12-03
Dernière modification : 2026-12-03
"""

import re
import sys
from pathlib import Path

from base_donnees import connecter, premier as _premier

def formation_du_groupe(nom_groupe):
    """
    Déduit la formation d'un groupe ("RT2 TP1 FA S3" -> "BUT2").

    Même règle que deduire_formation de nettoyage_ade.py.

    :param nom_groupe: nom du groupe
    :type nom_groupe: str
    :return: "BUT1", "BUT2", "BUT3" ou None
    :rtype: str | None

    Exemple :
        >>> formation_du_groupe("RT2 TP1 FA S3"), formation_du_groupe("X")
        ('BUT2', None)
    """
    m = re.match(r"^RT([123])\b", nom_groupe)
    return f"BUT{m.group(1)}" if m else None


def obtenir_ou_creer_formation(curseur, code):
    """
    Retourne l'id de la formation, en la créant si elle n'existe pas.

    :param curseur: curseur de la base
    :param code: "BUT1", "BUT2", "BUT3" ou None
    :type code: str | None
    :return: id_formation, ou None si code est None
    :rtype: int | None
    """
    if not code:
        return None
    id_formation = _premier(
        curseur, "SELECT id_formation FROM formations WHERE code = %s",
        (code,))
    if id_formation is None:
        curseur.execute("INSERT INTO formations (code) VALUES (%s)", (code,))
        id_formation = curseur.lastrowid
    return id_formation


def obtenir_ou_creer_enseignement(curseur, code, nom):
    """
    Retourne l'id de l'enseignement (ressource ou SAÉ) via son code unique.

    Si le code existe déjà, son nom n'est pas modifié.

    :param curseur: curseur de la base
    :param code: code normalisé ("R304", "SAE301", "SAE-ROM303")
    :type code: str
    :param nom: intitulé de l'enseignement
    :type nom: str
    :return: id_enseignement
    :rtype: int
    """
    id_enseignement = _premier(
        curseur, "SELECT id_enseignement FROM enseignements WHERE code = %s",
        (code,))
    if id_enseignement is None:
        curseur.execute(
            "INSERT INTO enseignements (code, nom) VALUES (%s, %s)",
            (code, nom))
        id_enseignement = curseur.lastrowid
    return id_enseignement


def obtenir_ou_creer_groupe(curseur, nom):
    """
    Retourne l'id du groupe, en le créant (avec sa formation) si besoin.

    :param curseur: curseur de la base
    :param nom: nom du groupe tel qu'écrit dans ADE
    :type nom: str
    :return: id_groupe
    :rtype: int
    """
    id_formation = obtenir_ou_creer_formation(curseur, formation_du_groupe(nom))
    id_groupe = _premier(
        curseur, "SELECT id_groupe FROM groupes WHERE nom = %s", (nom,))
    if id_groupe is None:
        curseur.execute(
            "INSERT INTO groupes (nom, id_formation) VALUES (%s, %s)",
            (nom, id_formation))
        id_groupe = curseur.lastrowid
    elif id_formation is not None:
        curseur.execute(
            "UPDATE groupes SET id_formation = %s "
            "WHERE id_groupe = %s AND id_formation IS NULL",
            (id_formation, id_groupe))
    return id_groupe


def obtenir_ou_creer_enseignant(curseur, nom_complet):
    """
    Retourne l'id de l'enseignant, en le créant si besoin.

    L'enseignant est identifié par son nom complet tel qu'écrit dans ADE
    ("NOM PRENOM", colonne nom_complet, unique). Les espaces en trop sont
    supprimés avant la recherche.

    :param curseur: curseur de la base
    :param nom_complet: nom tel qu'écrit dans ADE
    :type nom_complet: str
    :return: id_enseignant
    :rtype: int
    :raises ValueError: si le nom est vide

    Exemple :
        >>> obtenir_ou_creer_enseignant(curseur, "COIRAULT PATRICK")  # doctest: +SKIP
        1
    """
    nom = " ".join(nom_complet.split())
    if not nom:
        raise ValueError("Nom d'enseignant vide.")
    id_enseignant = _premier(
        curseur, "SELECT id_enseignant FROM enseignants "
        "WHERE nom_complet = %s", (nom,))
    if id_enseignant is None:
        curseur.execute(
            "INSERT INTO enseignants (nom_complet) VALUES (%s)", (nom,))
        id_enseignant = curseur.lastrowid
    return id_enseignant


def enregistrer_seance(curseur, seance):
    """
    Insère une séance, ou la met à jour si son UID existe déjà.

    Les groupes et enseignants liés sont remplacés par ceux de la séance
    (ADE peut changer le groupe ou l'enseignant d'un même événement).

    :param curseur: curseur de la base
    :param seance: séance nettoyée (voir l'en-tête du module)
    :type seance: dict
    :return: True si la séance est nouvelle, False si elle est mise à jour
    :rtype: bool
    :raises KeyError: si une clé obligatoire manque
    """
    id_formation = obtenir_ou_creer_formation(curseur, seance.get("formation"))
    id_enseignement = obtenir_ou_creer_enseignement(
        curseur, seance["code"], seance["enseignement"])
    valeurs = (seance["date"].isoformat(),
               seance["debut"].strftime("%H:%M:%S"),
               round(seance["duree"], 2), seance["type"],
               seance["salle"], id_formation, id_enseignement)

    id_seance = _premier(
        curseur, "SELECT id_seance FROM seances WHERE uid = %s",
        (seance["uid"],))
    nouvelle = id_seance is None
    if nouvelle:
        curseur.execute(
            "INSERT INTO seances (uid, date_seance, heure_debut, duree, "
            "type_seance, salle, id_formation, id_enseignement) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (seance["uid"],) + valeurs)
        id_seance = curseur.lastrowid
    else:
        curseur.execute(
            "UPDATE seances SET date_seance = %s, heure_debut = %s, "
            "duree = %s, type_seance = %s, salle = %s, id_formation = %s, "
            "id_enseignement = %s WHERE id_seance = %s",
            valeurs + (id_seance,))

    ids_groupes = dict.fromkeys(
        obtenir_ou_creer_groupe(curseur, nom)
        for nom in seance.get("groupes", []))
    ids_enseignants = dict.fromkeys(
        obtenir_ou_creer_enseignant(curseur, nom)
        for nom in seance.get("enseignants", []))

    curseur.execute("DELETE FROM seance_groupes WHERE id_seance = %s",
                    (id_seance,))
    curseur.execute("DELETE FROM seance_enseignants WHERE id_seance = %s",
                    (id_seance,))
    for id_groupe in ids_groupes:
        curseur.execute(
            "INSERT INTO seance_groupes (id_seance, id_groupe) "
            "VALUES (%s, %s)", (id_seance, id_groupe))
    for id_enseignant in ids_enseignants:
        curseur.execute(
            "INSERT INTO seance_enseignants (id_seance, id_enseignant) "
            "VALUES (%s, %s)", (id_seance, id_enseignant))
    return nouvelle


def inserer_seances(seances, connexion):
    """
    Insère une liste de séances en une seule transaction.

    Si une séance pose problème, rien n'est enregistré (rollback) : la
    base ne contient jamais un import à moitié fait. Réimporter le même
    fichier met à jour les séances sans créer de doublons.

    :param seances: séances nettoyées
    :type seances: list[dict]
    :param connexion: connexion à la base (voir connecter())
    :return: {"inserees": nb de nouvelles séances,
              "mises_a_jour": nb de séances déjà présentes}
    :rtype: dict
    :raises KeyError: si une séance a une clé obligatoire manquante
    :raises ValueError: si un nom d'enseignant est vide

    Exemple :
        >>> inserer_seances([], connexion)      # doctest: +SKIP
        {'inserees': 0, 'mises_a_jour': 0}
    """
    bilan = {"inserees": 0, "mises_a_jour": 0}
    try:
        with connexion.cursor() as curseur:
            for seance in seances:
                if enregistrer_seance(curseur, seance):
                    bilan["inserees"] += 1
                else:
                    bilan["mises_a_jour"] += 1
        connexion.commit()
    except Exception:
        connexion.rollback()
        raise
    return bilan


def importer_ics(chemin, connexion):
    """
    Lit un fichier .ics ADE, nettoie les événements et les insère.

    Les dossiers Le_Prince et Yande sont ajoutés au chemin de recherche
    Python pour retrouver extraction_ade.py et nettoyage_ade.py.

    :param chemin: chemin du fichier .ics
    :type chemin: str
    :param connexion: connexion à la base
    :return: (bilan de inserer_seances, liste des rejets (événement, raison))
    :rtype: tuple[dict, list[tuple[dict, str]]]
    :raises OSError: si le fichier est introuvable
    :raises ValueError: si le fichier .ics est mal formé
    """
    racine = Path(__file__).resolve().parents[1]
    for dossier in ("Le_Prince", "Yande"):
        sys.path.insert(0, str(racine / dossier))
    from extraction_ade import extraire_evenements
    from nettoyage_ade import nettoyer_evenements

    seances, rejets = nettoyer_evenements(extraire_evenements(chemin))
    return inserer_seances(seances, connexion), rejets


def main():
    """Point d'entrée : importe le fichier .ics donné en argument."""
    racine = Path(__file__).resolve().parents[1]
    chemin = sys.argv[1] if len(sys.argv) > 1 else str(racine / "data" / "ADECal.ics")
    try:
        connexion = connecter()
    except Exception as erreur:
        print(f"Connexion à la base impossible : {erreur}")
        return 1
    try:
        bilan, rejets = importer_ics(chemin, connexion)
    except (OSError, ValueError, KeyError) as erreur:
        print(f"Import impossible : {erreur}")
        return 1
    finally:
        connexion.close()
    print(f"{bilan['inserees']} séances insérées, "
          f"{bilan['mises_a_jour']} mises à jour, {len(rejets)} rejetées.")
    for evenement, raison in rejets:
        print(f"  rejet : {evenement.get('SUMMARY', '?')} -> {raison}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

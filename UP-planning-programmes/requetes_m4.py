"""
Comptes utilisateurs et rôles dans la base MariaDB (partie M4).

Tables (docs/schema_comptes_m4.sql) :
    comptes       (id_compte, identifiant UNIQUE, sel, hache)
    roles         (id_role, nom UNIQUE)
    compte_roles  (id_compte, id_role)   un compte peut avoir plusieurs rôles
    compte_enseignant (id_compte, nom_ade)  nom de l'enseignant dans ADE

Les droits d'un rôle (liste des commandes autorisées) restent définis dans
dispatcher.py (DROITS_PAR_ROLE) : la base ne stocke que les rôles.

Création des comptes de test (après avoir exécuté schema_comptes_m4.sql) :
    python3 UP-planning-programmes/requetes_m4.py

Chaque fonction accepte une connexion déjà ouverte (tests, import groupé) ;
sans connexion, elle en ouvre une, puis la ferme. Le serveur utilise un thread
par client : une connexion par appel évite de partager une connexion entre
threads.

Auteur : Benoît (M4)
Créé le : 2026-12-03
Dernière modification : 2026-12-03
"""

from contextlib import contextmanager
from getpass import getpass

from authentification import hacher_mot_de_passe
from base_donnees import connecter, premier

# Aucun mot de passe ici : le dépôt est public, ils sont saisis au clavier.
COMPTES_TEST = [
    ("chef", ["chef_departement", "enseignant"], None),
    ("secretaire", ["secretaire"], None),
    ("admin", ["administration"], None),
    ("prof", ["enseignant"], "CAMARDA FLORENT"),
]


@contextmanager
def _session(connexion):
    """
    Fournit une connexion : celle donnée, ou une nouvelle fermée à la fin.

    :param connexion: connexion ouverte, ou None
    """
    if connexion is not None:
        yield connexion
        return
    propre = connecter()
    try:
        yield propre
    finally:
        propre.close()


def chercher_compte(identifiant, connexion=None):
    """
    Recherche un compte par son identifiant.

    :param identifiant: identifiant saisi par l'utilisateur
    :type identifiant: str
    :param connexion: connexion à la base, ou None pour en ouvrir une
    :return: {"roles": [...], "sel": str, "hache": str,
        "enseignant": str | None}, ou None si le compte n'existe pas
    :rtype: dict | None
    :raises pymysql.err.OperationalError: si la base est injoignable

    Exemple :
        >>> chercher_compte("chef")     # doctest: +SKIP
        {'roles': ['enseignant'], 'sel': '...', 'hache': '...', 'enseignant': '...'}
    """
    with _session(connexion) as base, base.cursor() as curseur:
        curseur.execute(
            "SELECT id_compte, sel, hache FROM comptes "
            "WHERE identifiant = %s", (identifiant,))
        ligne = curseur.fetchone()
        if ligne is None:
            return None
        id_compte, sel, hache = ligne
        curseur.execute(
            "SELECT roles.nom FROM compte_roles "
            "JOIN roles ON roles.id_role = compte_roles.id_role "
            "WHERE compte_roles.id_compte = %s ORDER BY roles.nom",
            (id_compte,))
        roles = [r[0] for r in curseur.fetchall()]
        enseignant = premier(
            curseur, "SELECT nom_ade FROM compte_enseignant "
            "WHERE id_compte = %s", (id_compte,))
    return {"roles": roles, "sel": sel, "hache": hache,
            "enseignant": enseignant}


def creer_compte(identifiant, mot_de_passe, roles, connexion=None,
                 enseignant=None):
    """
    Crée un compte avec un mot de passe haché et un ou plusieurs rôles.

    Tout est enregistré dans une seule transaction : si un rôle est
    inconnu, aucun compte n'est créé.

    :param identifiant: identifiant unique (espaces autour ignorés)
    :type identifiant: str
    :param mot_de_passe: mot de passe en clair, jamais stocké tel quel
    :type mot_de_passe: str
    :param roles: noms de rôles, qui doivent exister dans la table roles
    :type roles: list[str]
    :param connexion: connexion à la base, ou None pour en ouvrir une
    :param enseignant: nom écrit comme dans ADE ("CAMARDA FLORENT"), ou None
    :type enseignant: str | None
    :raises ValueError: identifiant ou mot de passe vide, aucun rôle, rôle
        inconnu, ou identifiant déjà utilisé

    Exemple :
        >>> creer_compte("marie", "mdp", ["enseignant"])    # doctest: +SKIP
    """
    identifiant = identifiant.strip()
    if not identifiant or not mot_de_passe:
        raise ValueError("Identifiant et mot de passe obligatoires.")
    roles = list(dict.fromkeys(roles))      # sans doublon, ordre conservé
    if not roles:
        raise ValueError("Au moins un rôle est obligatoire.")

    sel, hache = hacher_mot_de_passe(mot_de_passe)
    with _session(connexion) as base:
        try:
            with base.cursor() as curseur:
                if premier(curseur, "SELECT id_compte FROM comptes "
                           "WHERE identifiant = %s", (identifiant,)):
                    raise ValueError("Identifiant déjà utilisé.")
                ids_roles = []
                for role in roles:
                    id_role = premier(
                        curseur, "SELECT id_role FROM roles WHERE nom = %s",
                        (role,))
                    if id_role is None:
                        raise ValueError(f"Rôle inconnu : {role}")
                    ids_roles.append(id_role)
                curseur.execute(
                    "INSERT INTO comptes (identifiant, sel, hache) "
                    "VALUES (%s, %s, %s)", (identifiant, sel, hache))
                id_compte = curseur.lastrowid
                for id_role in ids_roles:
                    curseur.execute(
                        "INSERT INTO compte_roles (id_compte, id_role) "
                        "VALUES (%s, %s)", (id_compte, id_role))
                if enseignant:
                    curseur.execute(
                        "INSERT INTO compte_enseignant (id_compte, nom_ade) "
                        "VALUES (%s, %s)", (id_compte, enseignant))
            base.commit()
        except Exception as erreur:
            base.rollback()
            # Deux créations simultanées : la contrainte UNIQUE de la base
            # tranche (IntegrityError existe dans PyMySQL comme dans sqlite3).
            if type(erreur).__name__ == "IntegrityError":
                raise ValueError("Identifiant déjà utilisé.") from None
            raise


def changer_mot_de_passe(identifiant, mot_de_passe, connexion=None):
    """
    Remplace le mot de passe d'un compte existant.

    :param identifiant: identifiant du compte
    :type identifiant: str
    :param mot_de_passe: nouveau mot de passe en clair, jamais stocké tel quel
    :type mot_de_passe: str
    :param connexion: connexion à la base, ou None pour en ouvrir une
    :raises ValueError: si le mot de passe est vide

    Exemple :
        >>> changer_mot_de_passe("chef", "nouveau")     # doctest: +SKIP
    """
    if not mot_de_passe:
        raise ValueError("Mot de passe obligatoire.")
    sel, hache = hacher_mot_de_passe(mot_de_passe)
    with _session(connexion) as base:
        with base.cursor() as curseur:
            curseur.execute(
                "UPDATE comptes SET sel = %s, hache = %s "
                "WHERE identifiant = %s", (sel, hache, identifiant))
        base.commit()


def main():
    """Crée les comptes de test, ou change leur mot de passe s'ils existent."""
    for identifiant, roles, enseignant in COMPTES_TEST:
        mot_de_passe = getpass(f"Mot de passe pour {identifiant} "
                               "(vide = ne rien changer) : ")
        if not mot_de_passe:
            continue
        if chercher_compte(identifiant) is None:
            creer_compte(identifiant, mot_de_passe, roles,
                         enseignant=enseignant)
            print(f"Compte créé : {identifiant}")
        else:
            changer_mot_de_passe(identifiant, mot_de_passe)
            print(f"Mot de passe changé : {identifiant}")


if __name__ == "__main__":
    main()

"""
Accès à la base MariaDB d'UPplanning (partie M4).

Module commun à insertion_bdd.py (import des séances) et requetes_m4.py
(comptes et rôles) : un seul endroit où la configuration de connexion est
décrite.

Dépendance : PyMySQL (pip install pymysql, ou paquet Debian python3-pymysql).

Auteur : Benoît (M4)
Créé le : 2026-12-03
Dernière modification : 2026-12-03
"""

import os


def connecter():
    """
    Ouvre la connexion à la base MariaDB.

    La configuration vient de variables d'environnement (le mot de passe
    ne doit jamais être écrit dans le code ni dans GitHub) :
    UPPLANNING_DB_HOST (localhost), UPPLANNING_DB_USER (upplanning),
    UPPLANNING_DB_PASSWORD (vide), UPPLANNING_DB_NAME (upplanning).

    :return: connexion PyMySQL, à fermer par l'appelant
    :raises ImportError: si PyMySQL n'est pas installé
    :raises pymysql.err.OperationalError: si la base est injoignable

    Exemple :
        >>> connexion = connecter()     # doctest: +SKIP
    """
    import pymysql
    return pymysql.connect(
        host=os.environ.get("UPPLANNING_DB_HOST", "localhost"),
        user=os.environ.get("UPPLANNING_DB_USER", "upplanning"),
        password=os.environ.get("UPPLANNING_DB_PASSWORD", ""),
        database=os.environ.get("UPPLANNING_DB_NAME", "upplanning"),
        charset="utf8mb4")


def premier(curseur, sql, valeurs):
    """
    Exécute un SELECT et retourne la première colonne de la première ligne.

    :param curseur: curseur de la base
    :param sql: requête avec des marqueurs %s
    :type sql: str
    :param valeurs: valeurs des marqueurs
    :type valeurs: tuple
    :return: la valeur trouvée, ou None s'il n'y a aucune ligne

    Exemple :
        >>> premier(curseur, "SELECT id_groupe FROM groupes WHERE nom = %s",
        ...         ("RT1",))               # doctest: +SKIP
    """
    curseur.execute(sql, valeurs)
    ligne = curseur.fetchone()
    return ligne[0] if ligne else None

"""
Faux MariaDB pour les tests : SQLite en mémoire avec les mêmes tables et
colonnes que docs/schema_upplanning.sql et docs/schema_comptes_m4.sql.

Un petit adaptateur remplace le marqueur %s (PyMySQL) par ? (SQLite). Cela
teste la logique des requêtes, pas les particularités de MariaDB : un essai
sur la vraie base reste nécessaire.
"""

import sqlite3

SCHEMA = """
CREATE TABLE enseignants (id_enseignant INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_complet TEXT UNIQUE NOT NULL);
CREATE TABLE enseignements (id_enseignement INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE, nom TEXT NOT NULL);
CREATE TABLE formations (id_formation INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT UNIQUE NOT NULL);
CREATE TABLE groupes (id_groupe INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT UNIQUE NOT NULL, id_formation INTEGER);
CREATE TABLE seances (id_seance INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT UNIQUE NOT NULL, date_seance TEXT NOT NULL,
    heure_debut TEXT NOT NULL, duree REAL NOT NULL,
    type_seance TEXT NOT NULL, salle TEXT, id_formation INTEGER,
    id_enseignement INTEGER);
CREATE TABLE seance_enseignants (id_seance INTEGER NOT NULL,
    id_enseignant INTEGER NOT NULL, PRIMARY KEY (id_seance, id_enseignant));
CREATE TABLE seance_groupes (id_seance INTEGER NOT NULL,
    id_groupe INTEGER NOT NULL, PRIMARY KEY (id_seance, id_groupe));
CREATE TABLE comptes (id_compte INTEGER PRIMARY KEY AUTOINCREMENT,
    identifiant TEXT UNIQUE NOT NULL, sel TEXT NOT NULL, hache TEXT NOT NULL);
CREATE TABLE compte_enseignant (id_compte INTEGER PRIMARY KEY,
    nom_ade TEXT NOT NULL);
CREATE TABLE roles (id_role INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT UNIQUE NOT NULL);
CREATE TABLE compte_roles (id_compte INTEGER NOT NULL,
    id_role INTEGER NOT NULL, PRIMARY KEY (id_compte, id_role));
"""


class CurseurSqlite:
    """Adapte un curseur SQLite à l'interface utilisée avec PyMySQL."""

    def __init__(self, curseur):
        self._curseur = curseur

    def execute(self, sql, valeurs=()):
        self._curseur.execute(sql.replace("%s", "?"), valeurs)

    def fetchone(self):
        return self._curseur.fetchone()

    def fetchall(self):
        return self._curseur.fetchall()

    @property
    def lastrowid(self):
        return self._curseur.lastrowid

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ConnexionSqlite:
    """Adapte une connexion SQLite à l'interface utilisée avec PyMySQL."""

    def __init__(self):
        self.base = sqlite3.connect(":memory:")
        self.base.executescript(SCHEMA)

    def cursor(self):
        return CurseurSqlite(self.base.cursor())

    def commit(self):
        self.base.commit()

    def rollback(self):
        self.base.rollback()

    def close(self):
        pass

    def compter(self, table):
        return self.base.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

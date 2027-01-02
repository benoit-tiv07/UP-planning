"""
Registre des commandes du serveur UPplanning.

Protocole : un message JSON par ligne (terminé par '\\n').

Requête :
    {"commande": "seances_vacataire", "params": {"vacataire": "DUPONT", ...}}

Réponse :
    {"statut": "ok", "donnees": ...}
    {"statut": "erreur", "message": "..."}

Pour ajouter une commande (Le Prince, M2, M3), dans votre fichier :

    from dispatcher import commande, ErreurCommande

    @commande("seances_vacataire")
    def seances_vacataire(params, session):
        if "vacataire" not in params:
            raise ErreurCommande("Paramètre 'vacataire' manquant")
        return [...]   # liste, dict... sérialisable en JSON

Puis ajouter l'import de votre fichier à la fin de serveur.py.
"""

# Le hachage des mots de passe est dans authentification.py ; les comptes
# et leurs rôles sont lus dans la base MariaDB (requetes_m4.py).
from authentification import hacher_mot_de_passe, verifier_mot_de_passe  # noqa: F401
from requetes_m4 import chercher_compte

# ---------------------------------------------------------------------------
# Registre des commandes
# ---------------------------------------------------------------------------

COMMANDES = {}


class ErreurCommande(Exception):
    """Erreur "normale" renvoyée au client avec son message."""


def commande(nom, public=False):
    """
    Décorateur qui enregistre une fonction comme commande du serveur.

    :param nom: nom de la commande utilisé dans la requête JSON
    :param public: True si aucune connexion n'est nécessaire
    """
    def enregistrer(fonction):
        COMMANDES[nom] = {"fonction": fonction, "public": public}
        return fonction
    return enregistrer


# ---------------------------------------------------------------------------
# Rôles et droits (le droit d'une commande = son nom)
# ---------------------------------------------------------------------------

# >>> POUR Le Prince, M2, M3 : si vous créez une NOUVELLE commande, ajoutez son nom
# >>> dans les rôles autorisés ci-dessous (sinon elle sera "Accès refusé").
# >>> Exemple : pour autoriser la secrétaire à utiliser "ma_commande",
# >>> écrire  "secretaire": {"seances_vacataire", "ma_commande"},
# >>> Le chef de département a accès à toutes les commandes : ne pas l'oublier.
# >>> Les noms de rôles doivent être les mêmes que dans la table `roles`
# >>> (docs/schema_comptes_m4.sql).
DROITS_PAR_ROLE = {
    "secretaire": {"seances_vacataire", "liste_vacataires"},
    "directeur_etudes": {"service_enseignant", "bilan_formation",
                         "controles_a_venir"},
    "enseignant": {"liste_enseignements", "sequence_enseignement",
                   "service_enseignant"},
    "responsable_apprentissage": {"enseignements_apprentis"},
    "chef_departement": {"seances_vacataire", "liste_vacataires", "controles_a_venir",
                         "liste_enseignements", "sequence_enseignement",
                         "service_enseignant", "bilan_formation", "enseignements_apprentis"},
    "administration": {"gestion_comptes"},
}


def droits_des_roles(roles):
    """Retourne l'ensemble des droits cumulés d'une liste de rôles."""
    droits = set()
    for role in roles:
        droits |= DROITS_PAR_ROLE.get(role, set())
    return droits


# ---------------------------------------------------------------------------
# MODÈLE DE COMMANDE (à copier dans VOTRE fichier requetes_mX.py, pas ici)
#
# from dispatcher import commande, ErreurCommande
#
# @commande("seances_vacataire")          # nom envoyé par le client
# def seances_vacataire(params, session):
#     # params  = dict envoyé par le client, ex. {"vacataire": "DUPONT",
#     #           "date_debut": "2026-01-01", "date_fin": "2026-03-20"}
#     # session = infos de l'utilisateur connecté (identifiant, roles, droits)
#     if "vacataire" not in params:
#         raise ErreurCommande("Paramètre 'vacataire' manquant")
#
#     # 1. appeler votre requête SQL / votre traitement Python ici
#     # 2. retourner le résultat (liste, dict... convertible en JSON)
#     return [{"date": "2026-01-12", "debut": "13h00", "duree": "3h00"}]
#
# Le serveur vérifie tout seul que l'utilisateur est connecté et a le droit
# (voir DROITS_PAR_ROLE) AVANT d'appeler votre fonction : inutile de le refaire.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Commandes de base
# ---------------------------------------------------------------------------

@commande("ping", public=True)
def ping(params, session):
    """Test de la communication."""
    return "pong"


@commande("connexion", public=True)
def connexion(params, session):
    """
    Authentifie l'utilisateur et remplit la session de la connexion.

    Paramètres : identifiant, mot_de_passe
    Retourne : identifiant, roles, droits (pour la navigation du client)
    """
    identifiant = params.get("identifiant", "")
    mot_de_passe = params.get("mot_de_passe", "")

    try:
        compte = chercher_compte(identifiant)
    except Exception as erreur:     # base injoignable, table absente...
        print(f"[ERREUR] lecture du compte : {erreur!r}")
        raise ErreurCommande("Base de données indisponible") from None

    # Même message dans les deux cas pour ne pas révéler les identifiants
    if compte is None or not verifier_mot_de_passe(
            mot_de_passe, compte["sel"], compte["hache"]):
        raise ErreurCommande("Identifiant ou mot de passe incorrect")

    session.clear()     # rien ne reste d'un compte précédent
    session["identifiant"] = identifiant
    session["roles"] = compte["roles"]
    session["droits"] = droits_des_roles(compte["roles"])
    if compte.get("enseignant"):
        session["enseignant"] = compte["enseignant"]

    return {"identifiant": identifiant,
            "roles": compte["roles"],
            "droits": sorted(session["droits"])}


@commande("deconnexion")
def deconnexion(params, session):
    """Vide la session de la connexion."""
    session.clear()
    return "déconnecté"


# ---------------------------------------------------------------------------
# Traitement d'une requête
# ---------------------------------------------------------------------------

def traiter_requete(requete, session):
    """
    Vérifie la requête et les droits, exécute la commande.

    :param requete: dict déjà décodé depuis le JSON
    :param session: dict propre à la connexion du client
    :return: dict de réponse
    """
    if not isinstance(requete, dict) or "commande" not in requete:
        return {"statut": "erreur", "message": "Requête invalide"}

    nom = requete["commande"]
    params = requete.get("params", {})
    if nom not in COMMANDES:
        return {"statut": "erreur", "message": f"Commande inconnue : {nom}"}
    if not isinstance(params, dict):
        return {"statut": "erreur", "message": "'params' doit être un objet"}

    infos = COMMANDES[nom]

    if not infos["public"]:
        if "identifiant" not in session:
            return {"statut": "erreur", "message": "Connexion requise"}
        # Cette vérification est faite côté serveur, jamais seulement côté client
        if nom != "deconnexion" and nom not in session["droits"]:
            return {"statut": "erreur", "message": "Accès refusé"}

    try:
        donnees = infos["fonction"](params, session)
        return {"statut": "ok", "donnees": donnees}
    except ErreurCommande as erreur:
        return {"statut": "erreur", "message": str(erreur)}
    except Exception as erreur:  # bug interne : ne pas faire tomber le serveur
        print(f"[ERREUR] commande {nom} : {erreur!r}")
        return {"statut": "erreur", "message": "Erreur interne du serveur"}

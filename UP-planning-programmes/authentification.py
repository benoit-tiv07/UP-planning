"""
Hachage et vérification des mots de passe (partie M4).

Les mots de passe ne sont jamais stockés en clair : on enregistre un sel
aléatoire et le hachage PBKDF2-SHA256 du mot de passe salé.

Auteur : Benoît (M4)
Créé le : 2026-12-01
Dernière modification : 2026-12-01
"""

import hashlib
import hmac
import os

ITERATIONS = 200_000


def hacher_mot_de_passe(mot_de_passe, sel=None):
    """
    Hache un mot de passe avec PBKDF2-SHA256.

    :param mot_de_passe: mot de passe en clair
    :type mot_de_passe: str
    :param sel: sel en hexadécimal ; si None, un nouveau sel aléatoire
        de 16 octets est généré
    :type sel: str | None
    :return: (sel, hachage), tous deux en hexadécimal
    :rtype: tuple[str, str]
    :raises ValueError: si le sel fourni n'est pas de l'hexadécimal

    Exemple :
        >>> sel, hache = hacher_mot_de_passe("secret")
        >>> hacher_mot_de_passe("secret", sel) == (sel, hache)
        True
    """
    if sel is None:
        sel = os.urandom(16)
    else:
        sel = bytes.fromhex(sel)
    hache = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"),
                                sel, ITERATIONS)
    return sel.hex(), hache.hex()


def verifier_mot_de_passe(mot_de_passe, sel, hache_attendu):
    """
    Vérifie un mot de passe contre le hachage stocké.

    :param mot_de_passe: mot de passe saisi
    :type mot_de_passe: str
    :param sel: sel stocké avec le compte (hexadécimal)
    :type sel: str
    :param hache_attendu: hachage stocké avec le compte (hexadécimal)
    :type hache_attendu: str
    :return: True si le mot de passe est correct
    :rtype: bool

    Exemple :
        >>> sel, hache = hacher_mot_de_passe("secret")
        >>> verifier_mot_de_passe("secret", sel, hache)
        True
        >>> verifier_mot_de_passe("faux", sel, hache)
        False
    """
    _, hache = hacher_mot_de_passe(mot_de_passe, sel)
    return hmac.compare_digest(hache, hache_attendu)

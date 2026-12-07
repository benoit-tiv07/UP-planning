def extraire_evenements(chemin):
    """Lit un fichier local ; conservé pour les modules existants du groupe."""
    with open(chemin, encoding="utf-8-sig") as fichier:
        return extraire_contenu(fichier.read())


def extraire_contenu(texte):
    """Extrait les événements du texte ADE téléchargé, sans les nettoyer."""
    # Reconstituer les propriétés réparties sur plusieurs lignes.
    lignes = []
    for ligne in texte.lstrip("\ufeff").splitlines():
        if ligne.startswith((" ", "\t")):
            if not lignes:
                raise ValueError("Ligne repliée sans ligne précédente.")
            lignes[-1] += ligne[1:]
        else:
            lignes.append(ligne)
    if not lignes or lignes[0] != "BEGIN:VCALENDAR" or lignes[-1] != "END:VCALENDAR":
        raise ValueError("Calendrier iCalendar incomplet.")
    evenements = []
    evenement = None
    for ligne in lignes[1:-1]:
        if ligne == "BEGIN:VEVENT" and evenement is None:
            evenement = {}
        elif ligne == "END:VEVENT" and evenement is not None:
            evenements.append(evenement)
            evenement = None
        elif ligne.startswith(("BEGIN:", "END:")):
            raise ValueError("Structure d'événement non prise en charge.")
        elif evenement is not None:
            if ":" not in ligne:
                raise ValueError("Propriété sans séparateur dans un événement.")
            nom, valeur = ligne.split(":", 1)
            if nom in evenement:
                raise ValueError(f"Propriété répétée non prise en charge : {nom}")
            evenement[nom] = valeur
        elif ligne and ":" not in ligne:
            raise ValueError("Propriété invalide dans l'en-tête du calendrier.")
    if evenement is not None:
        raise ValueError("Événement non terminé.")
    return evenements

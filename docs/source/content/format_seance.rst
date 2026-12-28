Format commun des séances et chaîne ADE
=======================================

Cette page décrit les données échangées entre les modules du serveur
(téléchargement, extraction, nettoyage, recherches et calculs de chacun) et
celles envoyées aux clients. Elle est écrite par Yandé et doit être validée par
le groupe.

Chaîne de traitement
--------------------

.. code-block:: text

   Client PyQt -> serveur -> télécharger_ical (Yande/telechargement_ade.py)
                          -> extraire_contenu (Le_Prince/extraction_ade.py)
                          -> nettoyer_evenements (Yande/nettoyage_ade.py)
                          -> recherche ou calcul du membre -> réponse JSON

Chaque étape reçoit le résultat de la précédente :

==========================  =========================  ==============================
Étape                       Entrée                     Sortie
==========================  =========================  ==============================
``telecharger_ical``        code ADE, dates            texte du fichier .ics
``extraire_contenu``        texte .ics                 événements bruts (``dict``)
``nettoyer_evenements``     événements bruts           séances, rejets
``charger_seances``         codes ADE, dates           séances, rejets, erreurs
==========================  =========================  ==============================

``charger_seances`` enchaîne les quatre étapes pour une ou plusieurs ressources.
Une séance présente dans plusieurs calendriers n'est gardée qu'une fois (même
``uid``). Si une ressource ne peut pas être téléchargée, les autres sont quand
même traitées et l'erreur est renvoyée dans la liste ``erreurs``.

Le serveur garde en mémoire un calendrier téléchargé pendant 5 minutes, pour
ne pas interroger UPplanning à chaque requête tout en restant à jour.

Une séance
----------

Une séance est un dictionnaire Python :

==================  ============================  ===================================
Clé                 Type                          Contenu
==================  ============================  ===================================
``uid``             ``str``                       identifiant ADE, unique par séance
``date``            ``datetime.date``             jour de la séance (heure de Paris)
``debut``           ``datetime.time``             heure de début (heure de Paris)
``duree``           ``float``                     durée en heures (``1.5`` = 1h30)
``type``            ``str``                       voir ci-dessous
``salle``           ``str``                       salle sans le bâtiment, peut être vide
``groupes``         ``list[str]``                 un ou plusieurs groupes
``enseignants``     ``list[str]``                 zéro, un ou plusieurs noms
``code``            ``str``                       code de l'enseignement
``enseignement``    ``str``                       nom de l'enseignement
``formation``       ``str`` ou ``None``           ``BUT1``, ``BUT2``, ``BUT3``
==================  ============================  ===================================

Types de séance
~~~~~~~~~~~~~~~

========================  ====================================================
Type                      Signification
========================  ====================================================
``Cours``                 cours magistral (« CM » dans ADE)
``TD``                    travaux dirigés
``TP``                    travaux pratiques encadrés
``TP auto``               TP en autonomie (« TP autonomie »), en général sans
                          enseignant
``ctrl cours``            contrôle de cours
``ctrl TP``               contrôle de TP
========================  ====================================================

ADE n'écrit que « ctrl » pour un contrôle : le type est déduit des groupes
(un groupe ``TPx`` donne ``ctrl TP``, sinon ``ctrl cours``). Cette règle est à
confirmer avec l'enseignant.

Règles
~~~~~~

* Les enseignants ne sont identifiés que par leur nom, tel qu'il est écrit dans
  ADE (en majuscules, par exemple ``COIRAULT PATRICK``). Le fichier .ics ne
  contient aucun code d'enseignant.
* Un groupe est identifié par son nom complet (``RT2 TP1 FA S3``). Une séance
  peut concerner plusieurs groupes. ``FA`` désigne la formation en alternance
  et ``FI`` la formation initiale (à confirmer).
* ``code`` est normalisé, sans espace : ``R304``, ``SAE301``, ``R-ROM316``,
  ``SAE-ROM303``.
* ``formation`` est déduite du premier groupe (``RT2`` donne ``BUT2``) ; elle
  vaut ``None`` si le groupe n'est pas reconnu.
* Les événements qui ne sont pas des enseignements (par exemple « Evaluation
  des enseignements S3 ») sont écartés et renvoyés dans ``rejets``.

Comptage des heures (proposition à valider)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* Service d'un enseignant : la durée complète de la séance est attribuée à
  chaque enseignant présent. Une séance commune à plusieurs groupes compte une
  seule fois pour un même enseignant.
* Heures d'une formation : chaque séance est comptée une seule fois, grâce à
  son ``uid``.
* Une séance sans enseignant ne compte dans le service de personne.

Format JSON
-----------

Les messages entre client et serveur sont en JSON. ``seance_vers_json`` et
``seance_depuis_json`` (``Yande/traitements_m2.py``) convertissent la date en
texte ``AAAA-MM-JJ`` et l'heure de début en ``HH:MM`` ; les autres clés sont
inchangées.

.. code-block:: json

   {
     "uid": "ADE60323032362d323032372d31303835382d302d30",
     "date": "2026-11-02",
     "debut": "14:00",
     "duree": 3.0,
     "type": "TP",
     "salle": "RT28",
     "groupes": ["RT2 TP1 FA S3"],
     "enseignants": ["COIRAULT PATRICK"],
     "code": "R304",
     "enseignement": "Services d'annuaires",
     "formation": "BUT2"
   }

Erreurs
-------

``ErreurTelechargement`` est levée quand UPplanning est injoignable, trop lent,
répond par une erreur HTTP ou renvoie autre chose qu'un calendrier. Son message
peut être affiché tel quel à l'utilisateur.

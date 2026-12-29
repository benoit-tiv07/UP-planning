
Documentation du code Python
============================

Module M3 : Services enseignants et bilans par formation
---------------------------------------------------------

Ce module permet de calculer les heures d'enseignement des enseignants,
de regrouper les heures par formation et de calculer les totaux généraux.

Calcul des heures équivalent TD
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. autofunction:: calculs_heures.calculer_hetd

Calcul du service enseignant
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. autofunction:: calculs_heures.calculer_service

Bilans par formation
^^^^^^^^^^^^^^^^^^^^

.. autofunction:: calculs_heures.calculer_bilans_par_formation

Total général
^^^^^^^^^^^^^

.. autofunction:: calculs_heures.calculer_total_general

Commandes du serveur et recherches
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: requetes_m3
   :members:

Écrans des services et des bilans
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. automodule:: vue_heures
   :members:

.. automodule:: vue_services
   :members:

.. automodule:: vue_bilans
   :members:

.. automodule:: fenetre_m3
   :members:

Captures de l'application
^^^^^^^^^^^^^^^^^^^^^^^^^

.. figure:: ../_static/bilan_but2.png
   :width: 100%

   Bilan de la promotion BUT2

.. figure:: ../_static/service_enseignant.png
   :width: 100%

   Service des enseignants

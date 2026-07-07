"""
logic.py — Alias de compatibilité (V2 → V3).

En V3, les règles métier ont déménagé dans app/services/rules.py, à côté du
moteur de planification (app/services/planner.py). Ce fichier ré-exporte les
mêmes noms pour que le code existant (routers, tests V2) continue de fonctionner
sans modification. Pour du nouveau code, importez directement services.rules.
"""

from .services.rules import (  # noqa: F401  (ré-exports volontaires)
    RegleSerieViolee,
    bloc_en_cours,
    demarrer_bloc,
    mettre_en_pause,
    livrer_bloc,
    marquer_test,
    calculer_streak,
    streak_routine,
    heures_bloc,
    signal_trop_lent,
    lundi_de,
    heures_semaine,
    signal_consommation,
)

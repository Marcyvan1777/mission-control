"""
Test du CALCUL DE STREAK (jours consécutifs).

Point crucial de la méthode : le jour en cours non coché ne casse pas la série.
"""

from datetime import date, timedelta

from app.logic import calculer_streak


AUJ = date(2026, 3, 15)


def jours(n_offsets):
    """Fabrique un ensemble de dates à partir d'offsets (0 = aujourd'hui)."""
    return {AUJ - timedelta(days=d) for d in n_offsets}


def test_streak_vide_est_zero():
    assert calculer_streak(set(), AUJ) == 0


def test_jour_en_cours_non_coche_ne_casse_pas():
    # Coché hier et avant-hier, mais pas aujourd'hui -> la série vaut 2.
    dates = jours([1, 2])
    assert calculer_streak(dates, AUJ) == 2


def test_serie_incluant_aujourdhui():
    # Coché aujourd'hui, hier, avant-hier -> série de 3.
    dates = jours([0, 1, 2])
    assert calculer_streak(dates, AUJ) == 3


def test_trou_casse_la_serie():
    # Coché aujourd'hui et il y a 2 jours, mais trou hier -> série de 1.
    dates = jours([0, 2, 3])
    assert calculer_streak(dates, AUJ) == 1


def test_ancienne_serie_sans_recent_est_zero():
    # Dernière coche il y a 5 jours -> plus aucune série active.
    dates = jours([5, 6, 7])
    assert calculer_streak(dates, AUJ) == 0

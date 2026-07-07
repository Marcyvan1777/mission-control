"""
Test du SIGNAL "TROP LENT" : heures loguées > 2 × budget max sans livraison.
Et test du SIGNAL "CONSOMMATION" via l'agrégat de sessions.
"""

from datetime import date, timedelta

from sqlmodel import Session

from app.models import Bloc, SessionTravail, StatutBloc
from app import logic


def test_pas_alerte_sous_le_seuil(session: Session):
    bloc = session.get(Bloc, 1)  # budget max 60
    alerte = logic.signal_trop_lent(bloc, heures=100)  # 100 < 120
    assert alerte is None


def test_alerte_au_dessus_du_double(session: Session):
    bloc = session.get(Bloc, 1)  # budget max 60 -> seuil 120
    alerte = logic.signal_trop_lent(bloc, heures=130)
    assert alerte is not None
    assert alerte["type"] == "trop_lent"
    assert "remede" in alerte


def test_bloc_livre_pas_dalerte(session: Session):
    bloc = session.get(Bloc, 1)
    bloc.statut = StatutBloc.livre
    assert logic.signal_trop_lent(bloc, heures=999) is None


def test_bloc_sans_budget_pas_dalerte(session: Session):
    bloc = session.get(Bloc, 16)  # Communication, budget None
    assert logic.signal_trop_lent(bloc, heures=999) is None


def test_signal_consommation_actif_si_deux_semaines_vides(session: Session):
    # Aucune session loguée -> signal actif.
    signal = logic.signal_consommation(session, aujourd_hui=date(2026, 3, 15))
    assert signal is not None
    assert signal["type"] == "consommation"


def test_signal_consommation_inactif_avec_heures(session: Session):
    ref = date(2026, 3, 15)
    session.add(SessionTravail(bloc_id=1, date=ref, duree_h=2))
    session.commit()
    assert logic.signal_consommation(session, aujourd_hui=ref) is None

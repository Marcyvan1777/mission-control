"""
Test des TESTS DE VÉRITÉ : création automatique J+2 / J+7 à la livraison,
et reprogrammation J+7 en cas d'échec.
"""

from datetime import date, timedelta

from sqlmodel import Session, select

from app.models import Bloc, TestVerite, TypeTest, StatutTest
from app import logic


def test_livraison_cree_deux_tests(session: Session):
    bloc = session.get(Bloc, 1)
    reference = date(2026, 1, 1)
    logic.livrer_bloc(session, bloc, aujourd_hui=reference)

    tests = session.exec(select(TestVerite).where(TestVerite.bloc_id == 1)).all()
    assert len(tests) == 2

    oral = next(t for t in tests if t.type == TypeTest.oral_3min)
    reco = next(t for t in tests if t.type == TypeTest.reconstruction)
    assert oral.date_echeance == reference + timedelta(days=2)
    assert reco.date_echeance == reference + timedelta(days=7)


def test_echec_reprogramme_une_reprise_a_j7(session: Session):
    bloc = session.get(Bloc, 1)
    reference = date(2026, 1, 1)
    logic.livrer_bloc(session, bloc, aujourd_hui=reference)

    oral = session.exec(
        select(TestVerite).where(TestVerite.type == TypeTest.oral_3min)
    ).first()

    jour_echec = date(2026, 1, 3)
    nouveau = logic.marquer_test(session, oral, reussi=False, aujourd_hui=jour_echec)

    assert oral.statut == StatutTest.echoue
    assert nouveau is not None
    assert nouveau.type == TypeTest.reconstruction
    assert nouveau.date_echeance == jour_echec + timedelta(days=7)
    assert nouveau.origine == "reprise après échec"


def test_reussite_ne_cree_rien(session: Session):
    bloc = session.get(Bloc, 1)
    logic.livrer_bloc(session, bloc, aujourd_hui=date(2026, 1, 1))
    oral = session.exec(
        select(TestVerite).where(TestVerite.type == TypeTest.oral_3min)
    ).first()

    nouveau = logic.marquer_test(session, oral, reussi=True)
    assert oral.statut == StatutTest.reussi
    assert nouveau is None

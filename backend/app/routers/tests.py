"""
routers/tests.py — Endpoints REST de la ressource /tests (tests de vérité).

Liste les tests en attente et l'historique, et permet de marquer un test réussi
ou échoué. Un échec reprogramme automatiquement une reprise à J+7 (voir logic.py).
"""

from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import TestVerite, Bloc, StatutTest
from ..schemas import TestLu
from .. import logic

router = APIRouter(prefix="/tests", tags=["tests"])


def _to_lu(session: Session, t: TestVerite) -> TestLu:
    bloc = session.get(Bloc, t.bloc_id)
    return TestLu(
        id=t.id, bloc_id=t.bloc_id,
        bloc_nom=bloc.nom if bloc else "?",
        type=t.type.value, date_echeance=t.date_echeance,
        statut=t.statut.value, origine=t.origine,
        # "échu" = échéance passée ET toujours en attente : à mettre en évidence.
        echu=(t.statut == StatutTest.en_attente and t.date_echeance < date.today()),
    )


@router.get("", response_model=List[TestLu])
def lister_tests(session: Session = Depends(get_session)):
    """
    Renvoie tous les tests. Les tests en attente sont triés par échéance
    croissante (les plus urgents d'abord) ; l'historique suit.
    """
    tests = session.exec(select(TestVerite)).all()
    en_attente = sorted(
        [t for t in tests if t.statut == StatutTest.en_attente],
        key=lambda t: t.date_echeance,
    )
    historique = sorted(
        [t for t in tests if t.statut != StatutTest.en_attente],
        key=lambda t: t.date_echeance, reverse=True,
    )
    return [_to_lu(session, t) for t in en_attente + historique]


@router.post("/{test_id}/reussi", response_model=TestLu)
def reussi(test_id: int, session: Session = Depends(get_session)):
    t = session.get(TestVerite, test_id)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test introuvable")
    logic.marquer_test(session, t, reussi=True)
    return _to_lu(session, t)


@router.post("/{test_id}/echoue", response_model=TestLu)
def echoue(test_id: int, session: Session = Depends(get_session)):
    """Échec = information, pas faute. Reprogramme automatiquement une reprise à J+7."""
    t = session.get(TestVerite, test_id)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Test introuvable")
    logic.marquer_test(session, t, reussi=False)
    return _to_lu(session, t)

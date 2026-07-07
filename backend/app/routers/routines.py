"""
routers/routines.py — Endpoints REST de la ressource /routines.

Les deux routines quotidiennes (katas, SQL) avec leur streak. Cocher une routine
= créer un RoutineCheck daté d'aujourd'hui ; décocher = le supprimer.
"""

from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import Routine, RoutineCheck, CleRoutine
from ..schemas import RoutineLue
from .. import logic

router = APIRouter(prefix="/routines", tags=["routines"])


def _routine_par_cle(session: Session, cle: str) -> Routine:
    r = session.exec(select(Routine).where(Routine.cle == cle)).first()
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Routine introuvable")
    return r


def _to_lu(session: Session, r: Routine) -> RoutineLue:
    checks = session.exec(
        select(RoutineCheck).where(RoutineCheck.routine_id == r.id)
    ).all()
    dates = {c.date for c in checks}
    return RoutineLue(
        id=r.id, cle=r.cle.value, nom=r.nom,
        objectif_normal=r.objectif_normal, objectif_reduit=r.objectif_reduit,
        streak=logic.calculer_streak(dates),
        fait_aujourdhui=date.today() in dates,
    )


@router.get("", response_model=List[RoutineLue])
def lister_routines(session: Session = Depends(get_session)):
    """Liste les routines avec leur streak et l'état du jour."""
    routines = session.exec(select(Routine)).all()
    return [_to_lu(session, r) for r in routines]


@router.post("/{cle}/check", response_model=RoutineLue)
def cocher(cle: CleRoutine, session: Session = Depends(get_session)):
    """Coche la routine pour aujourd'hui (sans doublon si déjà cochée)."""
    r = _routine_par_cle(session, cle)
    existe = session.exec(
        select(RoutineCheck).where(
            RoutineCheck.routine_id == r.id,
            RoutineCheck.date == date.today(),
        )
    ).first()
    if existe is None:
        session.add(RoutineCheck(routine_id=r.id, date=date.today()))
        session.commit()
    return _to_lu(session, r)


@router.delete("/{cle}/check", response_model=RoutineLue)
def decocher(cle: CleRoutine, session: Session = Depends(get_session)):
    """Retire la coche du jour (en cas d'erreur)."""
    r = _routine_par_cle(session, cle)
    check = session.exec(
        select(RoutineCheck).where(
            RoutineCheck.routine_id == r.id,
            RoutineCheck.date == date.today(),
        )
    ).first()
    if check is not None:
        session.delete(check)
        session.commit()
    return _to_lu(session, r)

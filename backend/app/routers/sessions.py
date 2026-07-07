"""
routers/sessions.py — Endpoints REST de la ressource /sessions (heures loguées).

Permet d'enregistrer une session de travail, de corriger une erreur de saisie
(PATCH), de supprimer une session loguée par erreur (DELETE) et de récupérer les
sessions, éventuellement filtrées sur la semaine en cours.
"""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import SessionTravail, Bloc
from ..schemas import SessionCreer, SessionModifier, SessionLue
from .. import logic

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=List[SessionLue])
def lister_sessions(
    semaine_courante: bool = False,
    session: Session = Depends(get_session),
):
    """
    Liste les sessions (les plus récentes d'abord).
    Avec `?semaine_courante=true`, ne renvoie que les sessions depuis lundi.
    """
    requete = select(SessionTravail)
    if semaine_courante:
        lundi = logic.lundi_de(date.today())
        requete = requete.where(SessionTravail.date >= lundi)
    sessions = session.exec(requete.order_by(SessionTravail.date.desc())).all()
    return sessions


@router.post("", response_model=SessionLue, status_code=status.HTTP_201_CREATED)
def creer_session(data: SessionCreer, session: Session = Depends(get_session)):
    """Enregistre une nouvelle session de travail sur un bloc."""
    if session.get(Bloc, data.bloc_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    st = SessionTravail(
        bloc_id=data.bloc_id,
        date=data.date or date.today(),
        duree_h=data.duree_h,
        note_production=data.note_production,
    )
    session.add(st)
    session.commit()
    session.refresh(st)
    return st


@router.patch("/{session_id}", response_model=SessionLue)
def modifier_session(session_id: int, data: SessionModifier, session: Session = Depends(get_session)):
    """Corrige une session loguée (durée, date, note ou bloc)."""
    st = session.get(SessionTravail, session_id)
    if st is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session introuvable")
    for champ, valeur in data.model_dump(exclude_unset=True).items():
        setattr(st, champ, valeur)
    session.add(st)
    session.commit()
    session.refresh(st)
    return st


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_session(session_id: int, session: Session = Depends(get_session)):
    """Supprime une session enregistrée par erreur."""
    st = session.get(SessionTravail, session_id)
    if st is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session introuvable")
    session.delete(st)
    session.commit()

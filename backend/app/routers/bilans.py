"""
routers/bilans.py — Endpoints REST de la ressource /bilans (bilan du dimanche).

Enregistre un bilan hebdomadaire (avec une photo des heures loguées cette
semaine) et renvoie l'historique. Le signal "consommation" (0 h deux semaines de
suite) est exposé via un petit endpoint dédié, consommé par le frontend.
"""

from datetime import date
from typing import List

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..database import get_session
from ..models import Bilan
from ..schemas import BilanCreer, BilanLu
from .. import logic

router = APIRouter(prefix="/bilans", tags=["bilans"])


@router.get("", response_model=List[BilanLu])
def lister_bilans(session: Session = Depends(get_session)):
    """Historique des bilans, du plus récent au plus ancien."""
    return session.exec(select(Bilan).order_by(Bilan.date.desc())).all()


@router.post("", response_model=BilanLu, status_code=201)
def creer_bilan(data: BilanCreer, session: Session = Depends(get_session)):
    """Enregistre le bilan de la semaine (heures calculées automatiquement)."""
    jour = data.date or date.today()
    lundi = logic.lundi_de(jour)
    bilan = Bilan(
        date=jour,
        produit=data.produit,
        creneaux_profonds=data.creneaux_profonds,
        heures_semaine=logic.heures_semaine(session, lundi),
    )
    session.add(bilan)
    session.commit()
    session.refresh(bilan)
    return bilan


@router.get("/signal-consommation")
def signal_consommation(session: Session = Depends(get_session)):
    """Renvoie l'alerte "consommation" si applicable, sinon {"actif": false}."""
    signal = logic.signal_consommation(session)
    return signal or {"actif": False}

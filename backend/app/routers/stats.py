"""
routers/stats.py — Données pour les visualisations de l'onglet Bilan.

- /stats/heatmap : une valeur d'heures par jour sur les 12 derniers mois
  (pour la heatmap façon "contributions GitHub").
- /stats/hebdo : total d'heures sur les 8 dernières semaines (graphique barres).
- /stats/par-bloc : répartition des heures loguées par bloc (petit graphique).

Ces calculs restent volontairement simples : on agrège les sessions en Python
plutôt qu'en SQL avancé, pour que le code reste lisible à des fins pédagogiques.
"""

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..database import get_session
from ..models import SessionTravail, Bloc
from .. import logic

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/heatmap")
def heatmap(session: Session = Depends(get_session)):
    """Heures loguées par jour sur ~53 semaines glissantes."""
    fin = date.today()
    debut = fin - timedelta(days=364)

    par_jour: dict[str, float] = defaultdict(float)
    sessions = session.exec(
        select(SessionTravail).where(SessionTravail.date >= debut)
    ).all()
    for s in sessions:
        par_jour[s.date.isoformat()] += s.duree_h

    return {
        "debut": debut.isoformat(),
        "fin": fin.isoformat(),
        "jours": [{"date": d, "heures": h} for d, h in sorted(par_jour.items())],
    }


@router.get("/hebdo")
def hebdo(session: Session = Depends(get_session)):
    """Total d'heures des 8 dernières semaines (de la plus ancienne à la plus récente)."""
    lundi_actuel = logic.lundi_de(date.today())
    semaines = []
    for i in range(7, -1, -1):  # 7 semaines en arrière -> semaine en cours
        lundi = lundi_actuel - timedelta(weeks=i)
        semaines.append({
            "semaine_du": lundi.isoformat(),
            "heures": logic.heures_semaine(session, lundi),
        })
    return semaines


@router.get("/par-bloc")
def par_bloc(session: Session = Depends(get_session)):
    """Répartition des heures loguées par bloc (blocs sans heures exclus)."""
    blocs = session.exec(select(Bloc).order_by(Bloc.ordre)).all()
    resultat = []
    for b in blocs:
        h = logic.heures_bloc(session, b.id)
        if h > 0:
            resultat.append({"bloc": b.nom, "heures": h})
    return resultat

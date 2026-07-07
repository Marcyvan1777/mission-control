"""
routers/parametres.py — Paramètres globaux, mode examens et export/import JSON.

- GET/PATCH /parametres : lire et modifier la config (date de départ, mode examens).
- Le mode examens enregistre la période de pause (début/fin) pour l'historique.
- GET /parametres/export : télécharge TOUTES les données en JSON (sauvegarde).
- POST /parametres/import : réinjecte un JSON exporté (remplace les données).
"""

from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import (
    Parametres, Bloc, SessionTravail, Routine, RoutineCheck,
    TestVerite, Bilan, Jalon,
    Etape, Ressource, EtapeRessource, PlanJour, TachePlan,
)
from ..schemas import ParametresLu, ParametresModifier
from ..seed import seed_if_empty

router = APIRouter(prefix="/parametres", tags=["parametres"])

# Tables prises en compte par l'export/import (nom logique -> classe modèle).
# L'ordre importe pour l'import : les tables « enfants » (avec clés étrangères)
# sont vidées avant leurs parentes, et réinsérées après elles.
TABLES_EXPORT = {
    "blocs": Bloc,
    "sessions": SessionTravail,
    "routines": Routine,
    "routine_checks": RoutineCheck,
    "tests": TestVerite,
    "bilans": Bilan,
    "jalons": Jalon,
    "parametres": Parametres,
    # V3
    "etapes": Etape,
    "ressources": Ressource,
    "etapes_ressources": EtapeRessource,
    "plans": PlanJour,
    "taches_plan": TachePlan,
}


def _parametres(session: Session) -> Parametres:
    """Récupère la ligne unique de paramètres (le "singleton")."""
    p = session.exec(select(Parametres)).first()
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paramètres non initialisés")
    return p


@router.get("", response_model=ParametresLu)
def obtenir(session: Session = Depends(get_session)):
    return _parametres(session)


@router.patch("", response_model=ParametresLu)
def modifier(data: ParametresModifier, session: Session = Depends(get_session)):
    """Modifie la date de départ et/ou bascule le mode examens."""
    p = _parametres(session)

    if data.date_depart is not None:
        p.date_depart = data.date_depart
    if data.minutes_semaine is not None:
        p.minutes_semaine = data.minutes_semaine
    if data.minutes_weekend is not None:
        p.minutes_weekend = data.minutes_weekend

    if data.mode_examens is not None and data.mode_examens != p.mode_examens:
        # Bascule du mode examens : on enregistre la période de pause.
        if data.mode_examens:
            p.mode_examens = True
            p.examens_debut = date.today()
            p.examens_fin = None
        else:
            p.mode_examens = False
            p.examens_fin = date.today()

    session.add(p)
    session.commit()
    session.refresh(p)
    return p


@router.get("/export")
def exporter(session: Session = Depends(get_session)):
    """Renvoie un objet JSON contenant toutes les tables (pour sauvegarde)."""
    dump = {}
    for nom, modele in TABLES_EXPORT.items():
        lignes = session.exec(select(modele)).all()
        # mode="json" : les dates/enums deviennent des chaînes sérialisables.
        dump[nom] = [ligne.model_dump(mode="json") for ligne in lignes]
    return dump


@router.post("/import")
def importer(donnees: dict, session: Session = Depends(get_session)):
    """
    Réinjecte un export JSON. Remplace intégralement les données existantes
    (on vide chaque table puis on réinsère). À utiliser pour restaurer.
    """
    # 1) On vide les tables (ordre sans importance ici, SQLite gère).
    for modele in TABLES_EXPORT.values():
        for ligne in session.exec(select(modele)).all():
            session.delete(ligne)
    session.commit()

    # 2) On réinsère à partir du JSON fourni.
    for nom, modele in TABLES_EXPORT.items():
        for ligne in donnees.get(nom, []):
            session.add(modele(**ligne))
    session.commit()
    return {"importe": True}


@router.post("/reinitialiser")
def reinitialiser(session: Session = Depends(get_session)):
    """
    Remise à zéro complète : vide toutes les tables puis rejoue le seed initial
    (16 blocs, curriculum, bibliothèque, jalons). Irréversible — exportez avant !
    """
    for modele in TABLES_EXPORT.values():
        for ligne in session.exec(select(modele)).all():
            session.delete(ligne)
    session.commit()
    seed_if_empty(session)
    return {"reinitialise": True}

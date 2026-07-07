"""
routers/plan.py — Endpoints REST de la ressource /plan (le plan du jour).

- GET  /plan/aujourdhui : le plan du jour (généré à la première ouverture) ;
- POST /plan/generer    : (re)génère le plan, avec un budget de minutes optionnel
                          (« aujourd'hui j'ai X minutes ») ;
- POST /plan/cloturer   : la validation du soir (fait / partiel / non fait) ;
- GET  /plan/historique : les plans passés avec leur taux de suivi.

Toute la décision est déléguée au moteur (services/planner.py) : ce router ne
fait que traduire HTTP <-> moteur et enrichir les tâches de leurs ressources.
"""

from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import (
    PlanJour, TachePlan, TypeTache,
    Etape, EtapeRessource, Ressource, Routine,
)
from ..curriculum import KATAS_RESSOURCES
from ..schemas import (
    PlanLu, TacheLue, RessourceLue,
    GenererRequete, ClotureRequete, PlanHistoriqueLu,
)
from ..services import planner

router = APIRouter(prefix="/plan", tags=["plan"])


def _ressources_par_noms(session: Session, noms: list[str]) -> list[RessourceLue]:
    """Résout une liste de noms de ressources en objets de la bibliothèque."""
    ressources = []
    for nom in noms:
        r = session.exec(select(Ressource).where(Ressource.nom == nom)).first()
        if r is not None:
            ressources.append(RessourceLue(**r.model_dump()))
    return ressources


def _ressources_de_tache(session: Session, tache: TachePlan) -> list[RessourceLue]:
    """
    Les ressources exactes à utiliser pour une tâche.

    - étape / communication : via la table de liaison EtapeRessource ;
    - routine (katas)        : via la correspondance KATAS_RESSOURCES (les katas
      ne sont pas des étapes, mais on veut quand même dire OÙ s'entraîner).
    """
    if tache.type == TypeTache.routine and tache.ref_id:
        routine = session.get(Routine, tache.ref_id)
        if routine is not None:
            noms = KATAS_RESSOURCES.get(routine.cle.value, [])
            return _ressources_par_noms(session, noms)
        return []

    if tache.type not in (TypeTache.etape, TypeTache.communication) or not tache.ref_id:
        return []
    liens = session.exec(
        select(EtapeRessource).where(EtapeRessource.etape_id == tache.ref_id)
    ).all()
    ressources = []
    for lien in liens:
        r = session.get(Ressource, lien.ressource_id)
        if r is not None:
            ressources.append(RessourceLue(**r.model_dump()))
    return ressources


def _cle_routine(session: Session, tache: TachePlan) -> str | None:
    """Pour une tâche de routine, la clé de la routine (katas / sql), sinon None."""
    if tache.type != TypeTache.routine or not tache.ref_id:
        return None
    routine = session.get(Routine, tache.ref_id)
    return routine.cle.value if routine is not None else None


def _plan_lu(session: Session, plan: PlanJour) -> PlanLu:
    """Assemble la réponse complète : le plan + ses tâches + leurs ressources."""
    taches = [
        TacheLue(
            **t.model_dump(exclude={"plan_id"}),
            ref_cle=_cle_routine(session, t),
            ressources=_ressources_de_tache(session, t),
        )
        for t in planner.taches_du_plan(session, plan.id)
    ]
    return PlanLu(**plan.model_dump(exclude={"genere_le"}), taches=taches)


@router.get("/aujourdhui", response_model=PlanLu)
def aujourdhui(session: Session = Depends(get_session)):
    """
    Le plan du jour. S'il n'existe pas encore (première ouverture de la journée),
    le moteur le génère ; s'il existe, on le renvoie tel quel (clôturé ou non).
    """
    plan = planner.obtenir_plan(session, date.today())
    if plan is None:
        plan = planner.generer_plan(session, jour=date.today())
    return _plan_lu(session, plan)


@router.post("/generer", response_model=PlanLu)
def generer(data: GenererRequete, session: Session = Depends(get_session)):
    """
    (Re)génère le plan du jour, éventuellement avec un budget ponctuel de
    minutes. Refusé si la journée est déjà clôturée : on ne réécrit pas le passé.
    """
    existant = planner.obtenir_plan(session, date.today())
    if existant is not None and existant.cloture:
        raise HTTPException(status.HTTP_409_CONFLICT, "La journée est déjà clôturée.")
    plan = planner.generer_plan(
        session, jour=date.today(), minutes_override=data.minutes_override,
    )
    return _plan_lu(session, plan)


@router.post("/cloturer", response_model=PlanLu)
def cloturer(data: ClotureRequete, session: Session = Depends(get_session)):
    """
    Clôture la journée : enregistre les validations (fait / partiel / non fait,
    minutes réelles, note), applique leurs effets (streaks, minutes des étapes,
    sessions loguées, tests réussis) et calcule le taux de suivi.
    """
    plan = planner.obtenir_plan(session, date.today())
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun plan généré pour aujourd'hui.")
    try:
        plan = planner.cloturer_plan(
            session, plan,
            [v.model_dump() for v in data.validations],
        )
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    return _plan_lu(session, plan)


@router.get("/historique", response_model=List[PlanHistoriqueLu])
def historique(limite: int = 60, session: Session = Depends(get_session)):
    """Les plans passés (le plus récent d'abord), pour le suivi dans le temps."""
    plans = session.exec(
        select(PlanJour).order_by(PlanJour.date.desc()).limit(limite)
    ).all()
    return plans

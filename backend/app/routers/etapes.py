"""
routers/etapes.py — Les étapes du curriculum d'un bloc.

- GET    /blocs/{bloc_id}/etapes : les étapes ordonnées avec état et ressources ;
- POST   /blocs/{bloc_id}/etapes : ajouter une étape personnalisée ;
- PATCH  /etapes/{id}            : ajuster (durée, titre) ou marquer terminée
                                   manuellement (le moteur passera à la suivante) ;
- DELETE /etapes/{id}            : supprimer une étape.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import Bloc, Etape, EtapeRessource, Ressource, StatutEtape
from ..schemas import EtapeLue, EtapeCreer, EtapeModifier, RessourceLue
from ..services import planner

router = APIRouter(tags=["etapes"])


def _etape_lue(session: Session, e: Etape) -> EtapeLue:
    """Ajoute les champs calculés (minutes restantes) et les ressources liées."""
    liens = session.exec(
        select(EtapeRessource).where(EtapeRessource.etape_id == e.id)
    ).all()
    ressources = []
    for lien in liens:
        r = session.get(Ressource, lien.ressource_id)
        if r is not None:
            ressources.append(RessourceLue(**r.model_dump()))
    return EtapeLue(
        **e.model_dump(),
        minutes_restantes=planner.minutes_restantes(e),
        ressources=ressources,
    )


@router.get("/blocs/{bloc_id}/etapes", response_model=List[EtapeLue])
def lister(bloc_id: int, session: Session = Depends(get_session)):
    if session.get(Bloc, bloc_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    etapes = session.exec(
        select(Etape).where(Etape.bloc_id == bloc_id).order_by(Etape.ordre)
    ).all()
    return [_etape_lue(session, e) for e in etapes]


@router.post("/blocs/{bloc_id}/etapes", response_model=EtapeLue,
             status_code=status.HTTP_201_CREATED)
def creer(bloc_id: int, data: EtapeCreer, session: Session = Depends(get_session)):
    """Ajoute une étape personnalisée à la fin du curriculum du bloc."""
    if session.get(Bloc, bloc_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    existantes = session.exec(select(Etape).where(Etape.bloc_id == bloc_id)).all()
    etape = Etape(
        bloc_id=bloc_id,
        ordre=max((e.ordre for e in existantes), default=0) + 1,
        titre=data.titre,
        duree_estimee_h=data.duree_estimee_h,
    )
    session.add(etape)
    session.commit()
    session.refresh(etape)
    return _etape_lue(session, etape)


@router.patch("/etapes/{etape_id}", response_model=EtapeLue)
def modifier(etape_id: int, data: EtapeModifier, session: Session = Depends(get_session)):
    """Ajuste une étape ; `statut: "terminee"` = la clore manuellement."""
    etape = session.get(Etape, etape_id)
    if etape is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Étape introuvable")
    champs = data.model_dump(exclude_unset=True)
    if "statut" in champs:
        champs["statut"] = StatutEtape(champs["statut"])
    for champ, valeur in champs.items():
        setattr(etape, champ, valeur)
    session.add(etape)
    session.commit()
    session.refresh(etape)
    # Changer le titre, la durée ou clore une étape modifie ce que le plan doit
    # proposer : on resynchronise le plan du jour non clôturé.
    planner.resynchroniser_plan(session)
    return _etape_lue(session, etape)


@router.delete("/etapes/{etape_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer(etape_id: int, session: Session = Depends(get_session)):
    etape = session.get(Etape, etape_id)
    if etape is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Étape introuvable")
    # On nettoie aussi les liaisons vers les ressources.
    for lien in session.exec(
        select(EtapeRessource).where(EtapeRessource.etape_id == etape_id)
    ).all():
        session.delete(lien)
    session.delete(etape)
    session.commit()

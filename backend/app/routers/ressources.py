"""
routers/ressources.py — La Bibliothèque de ressources.

Table consultable de toutes les ressources (livres, vidéos, cours, plateformes,
documentations), avec filtres par compétence et par type, recherche par nom,
badge « ressource principale » et case « favori ».
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import Ressource, TypeRessource
from ..schemas import RessourceLue, RessourceCreer, RessourceModifier

router = APIRouter(prefix="/ressources", tags=["ressources"])


@router.get("", response_model=List[RessourceLue])
def lister(
    competence: Optional[str] = None,
    type: Optional[TypeRessource] = None,
    recherche: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """Liste filtrable : ?competence=SQL&type=cours&recherche=mode."""
    requete = select(Ressource)
    if competence:
        requete = requete.where(Ressource.competence == competence)
    if type:
        requete = requete.where(Ressource.type == type)
    ressources = session.exec(requete.order_by(Ressource.competence, Ressource.nom)).all()

    if recherche:
        terme = recherche.lower()
        ressources = [r for r in ressources if terme in r.nom.lower()]
    return ressources


@router.post("", response_model=RessourceLue, status_code=status.HTTP_201_CREATED)
def creer(data: RessourceCreer, session: Session = Depends(get_session)):
    """Ajoute une ressource personnelle à la bibliothèque."""
    r = Ressource(**data.model_dump())
    session.add(r)
    session.commit()
    session.refresh(r)
    return r


@router.patch("/{ressource_id}", response_model=RessourceLue)
def modifier(ressource_id: int, data: RessourceModifier, session: Session = Depends(get_session)):
    """Modifie une ressource (typiquement : cocher/décocher « favori »)."""
    r = session.get(Ressource, ressource_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ressource introuvable")
    for champ, valeur in data.model_dump(exclude_unset=True).items():
        setattr(r, champ, valeur)
    session.add(r)
    session.commit()
    session.refresh(r)
    return r


@router.delete("/{ressource_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer(ressource_id: int, session: Session = Depends(get_session)):
    r = session.get(Ressource, ressource_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ressource introuvable")
    session.delete(r)
    session.commit()

"""
routers/blocs.py — Endpoints REST de la ressource /blocs.

Un "router" regroupe les routes liées à une ressource. FastAPI transforme chaque
fonction décorée (@router.get, @router.post...) en endpoint HTTP. Les fonctions
reçoivent une session de base via `Depends(get_session)` et délèguent les règles
métier au module logic.py.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import Bloc, StatutBloc
from ..schemas import BlocLu, BlocCreer, BlocModifier
from .. import logic
from ..services import planner

router = APIRouter(prefix="/blocs", tags=["blocs"])


def _to_lu(session: Session, bloc: Bloc) -> BlocLu:
    """Transforme un Bloc en BlocLu en ajoutant les champs calculés."""
    heures = logic.heures_bloc(session, bloc.id)
    return BlocLu(
        **bloc.model_dump(),
        heures_cumulees=heures,
        alerte_depassement=logic.signal_trop_lent(bloc, heures),
    )


@router.get("", response_model=List[BlocLu])
def lister_blocs(session: Session = Depends(get_session)):
    """Liste tous les blocs, triés par ordre pédagogique."""
    blocs = session.exec(select(Bloc).order_by(Bloc.ordre)).all()
    return [_to_lu(session, b) for b in blocs]


@router.get("/{bloc_id}", response_model=BlocLu)
def obtenir_bloc(bloc_id: int, session: Session = Depends(get_session)):
    bloc = session.get(Bloc, bloc_id)
    if bloc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    return _to_lu(session, bloc)


@router.post("", response_model=BlocLu, status_code=status.HTTP_201_CREATED)
def creer_bloc(data: BlocCreer, session: Session = Depends(get_session)):
    """Crée un bloc personnalisé (ajouté par l'utilisateur, donc supprimable)."""
    dernier = session.exec(select(Bloc).order_by(Bloc.ordre.desc())).first()
    ordre = (dernier.ordre + 1) if dernier else 1
    bloc = Bloc(**data.model_dump(), personnalise=True, ordre=ordre)
    session.add(bloc)
    session.commit()
    session.refresh(bloc)
    return _to_lu(session, bloc)


@router.patch("/{bloc_id}", response_model=BlocLu)
def modifier_bloc(bloc_id: int, data: BlocModifier, session: Session = Depends(get_session)):
    """Ajuste le budget, les notes ou d'autres champs d'un bloc."""
    bloc = session.get(Bloc, bloc_id)
    if bloc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    # exclude_unset : on ne modifie que les champs réellement envoyés par le client.
    for champ, valeur in data.model_dump(exclude_unset=True).items():
        setattr(bloc, champ, valeur)
    session.add(bloc)
    session.commit()
    session.refresh(bloc)
    return _to_lu(session, bloc)


@router.delete("/{bloc_id}", status_code=status.HTTP_204_NO_CONTENT)
def supprimer_bloc(bloc_id: int, session: Session = Depends(get_session)):
    """Supprime un bloc. On n'autorise que les blocs personnalisés."""
    bloc = session.get(Bloc, bloc_id)
    if bloc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    if not bloc.personnalise:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Les 16 blocs du programme ne peuvent pas être supprimés.",
        )
    session.delete(bloc)
    session.commit()


# --------------------------------------------------------------------------- #
# Actions : démarrer / pause / livrer — elles appliquent les règles métier.
# --------------------------------------------------------------------------- #
@router.post("/{bloc_id}/demarrer", response_model=BlocLu)
def demarrer(bloc_id: int, session: Session = Depends(get_session)):
    """Applique la RÈGLE DE LA SÉRIE : refuse si un autre bloc est déjà en cours."""
    bloc = session.get(Bloc, bloc_id)
    if bloc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    if bloc.statut == StatutBloc.en_continu:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un bloc « en continu » ne se démarre pas.")
    try:
        logic.demarrer_bloc(session, bloc)
    except logic.RegleSerieViolee as e:
        # 409 Conflict : la requête est valide mais entre en conflit avec l'état actuel.
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    # Le bloc dominant vient de changer : on recalcule le plan du jour pour qu'il
    # propose tout de suite la première étape de ce bloc (au lieu de rester figé).
    planner.resynchroniser_plan(session)
    return _to_lu(session, bloc)


@router.post("/{bloc_id}/pause", response_model=BlocLu)
def pause(bloc_id: int, session: Session = Depends(get_session)):
    bloc = session.get(Bloc, bloc_id)
    if bloc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    logic.mettre_en_pause(session, bloc)
    # Plus de bloc dominant (ou un autre) : le plan du jour doit le refléter.
    planner.resynchroniser_plan(session)
    return _to_lu(session, bloc)


@router.post("/{bloc_id}/livrer", response_model=BlocLu)
def livrer(bloc_id: int, session: Session = Depends(get_session)):
    """Marque le livrable comme publié et programme les tests de vérité J+2 / J+7."""
    bloc = session.get(Bloc, bloc_id)
    if bloc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bloc introuvable")
    logic.livrer_bloc(session, bloc)
    # Bloc livré : il n'est plus dominant, et des tests de vérité sont programmés.
    # On resynchronise le plan du jour en conséquence.
    planner.resynchroniser_plan(session)
    return _to_lu(session, bloc)

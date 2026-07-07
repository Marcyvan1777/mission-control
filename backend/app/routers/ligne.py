"""
routers/ligne.py — La Ligne : la frise ferroviaire de 12 mois.

Renvoie les 5 gares-jalons et la position de la locomotive, calculée à partir de
la date de départ enregistrée dans les paramètres. La position est exprimée en
"mois écoulés" (float) et en pourcentage de la frise (0 à 100), ce qui permet au
frontend de placer la locomotive sur le rail sans refaire le calcul.
"""

from datetime import date

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..database import get_session
from ..models import Jalon, Parametres

router = APIRouter(prefix="/ligne", tags=["ligne"])

DUREE_MOIS = 12  # longueur totale de la frise


@router.get("")
def obtenir_ligne(session: Session = Depends(get_session)):
    params = session.exec(select(Parametres)).first()
    depart = params.date_depart if params else date.today()

    # Nombre de mois écoulés depuis le départ (approximation à 30,44 jours/mois).
    jours_ecoules = (date.today() - depart).days
    mois_ecoules = max(0.0, jours_ecoules / 30.44)
    mois_borne = min(mois_ecoules, DUREE_MOIS)

    jalons = session.exec(select(Jalon).order_by(Jalon.mois)).all()

    return {
        "date_depart": depart.isoformat(),
        "duree_mois": DUREE_MOIS,
        "locomotive": {
            "mois_ecoules": round(mois_ecoules, 2),
            "pourcentage": round(100 * mois_borne / DUREE_MOIS, 2),
        },
        "gares": [
            {
                "code": j.code,
                "mois": j.mois,
                "pourcentage": round(100 * j.mois / DUREE_MOIS, 2),
                "titre": j.titre,
                "details": j.details,
                "atteinte": mois_ecoules >= j.mois,  # la locomotive a-t-elle dépassé la gare ?
            }
            for j in jalons
        ],
    }

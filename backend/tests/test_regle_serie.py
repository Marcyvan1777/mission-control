"""
Test de la RÈGLE DE LA SÉRIE : un seul bloc dominant à la fois.
"""

import pytest
from sqlmodel import Session, select

from app.models import Bloc, StatutBloc
from app import logic


def _premier_et_second(session: Session):
    blocs = session.exec(select(Bloc).where(Bloc.statut == StatutBloc.en_file)).all()
    return blocs[0], blocs[1]


def test_demarrer_un_bloc_le_met_en_cours(session: Session):
    b1, _ = _premier_et_second(session)
    logic.demarrer_bloc(session, b1)
    assert b1.statut == StatutBloc.en_cours
    assert b1.date_demarrage is not None


def test_impossible_de_demarrer_un_second_bloc(session: Session):
    b1, b2 = _premier_et_second(session)
    logic.demarrer_bloc(session, b1)
    # Démarrer un deuxième bloc doit lever l'exception de la règle de la série.
    with pytest.raises(logic.RegleSerieViolee):
        logic.demarrer_bloc(session, b2)


def test_pause_libere_la_place(session: Session):
    b1, b2 = _premier_et_second(session)
    logic.demarrer_bloc(session, b1)
    logic.mettre_en_pause(session, b1)
    # Après la pause, on peut démarrer un autre bloc sans erreur.
    logic.demarrer_bloc(session, b2)
    assert b2.statut == StatutBloc.en_cours


def test_api_renvoie_409_sur_second_demarrage(client):
    r1 = client.post("/blocs/1/demarrer")
    assert r1.status_code == 200
    r2 = client.post("/blocs/2/demarrer")
    assert r2.status_code == 409  # Conflict

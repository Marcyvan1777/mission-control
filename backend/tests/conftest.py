"""
conftest.py — Configuration partagée des tests pytest.

Fournit deux "fixtures" (objets préparés automatiquement pour chaque test) :
- `session` : une base SQLite EN MÉMOIRE (rapide, jetée après chaque test), déjà
  remplie par le seed. On teste ainsi la logique métier sans toucher au vrai fichier.
- `client` : un client HTTP de test qui parle à l'API sans lancer de vrai serveur.
"""

import pytest
from sqlmodel import SQLModel, Session, create_engine
from sqlmodel.pool import StaticPool
from fastapi.testclient import TestClient

from app.database import get_session
from app.seed import seed_if_empty
from app.main import app


@pytest.fixture(name="session")
def session_fixture():
    # Base en mémoire ; StaticPool garde la même connexion pendant tout le test.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed_if_empty(session)
        yield session


@pytest.fixture(name="client")
def client_fixture(session: Session):
    # On remplace la dépendance get_session pour que l'API utilise notre base test.
    def get_session_override():
        yield session

    app.dependency_overrides[get_session] = get_session_override
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()

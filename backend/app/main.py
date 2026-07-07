"""
main.py — Point d'entrée de l'application FastAPI.

Rôle de ce fichier (la "colonne vertébrale") :
1. créer l'application FastAPI ;
2. créer la base et injecter les données initiales au démarrage ;
3. brancher tous les routers (chaque ressource de l'API) ;
4. servir le frontend React construit (dossier frontend/dist) s'il existe.

La documentation interactive de l'API est disponible sur /docs (Swagger).
"""

import os
from contextlib import asynccontextmanager

# Charge les variables d'un fichier .env (ex : MISTRAL_API_KEY) DÈS l'import, donc
# avant que le moteur ou le coach ne lisent os.environ. find_dotenv remonte les
# dossiers parents : le .env peut donc être à la racine du projet ou dans backend/.
from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv(usecwd=True))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlmodel import Session

from .database import engine, create_db_and_tables
from .seed import seed_if_empty
from .routers import (
    blocs, sessions, routines, tests, bilans, parametres, ligne, stats,
    plan, coach, ressources, etapes,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Code exécuté au démarrage : création des tables + seed de la base."""
    create_db_and_tables()
    with Session(engine) as session:
        seed_if_empty(session)
    yield  # l'application tourne ici ; rien de spécial à faire à l'arrêt.


app = FastAPI(
    title="Mission Control",
    description=(
        "Pilotage quotidien du plan d'apprentissage Data Science / AI Engineering : "
        "plan du jour généré par un moteur de règles déterministe, coach LLM optionnel."
    ),
    version="3.0.0",
    lifespan=lifespan,
)

# CORS : autorise le frontend de développement (Vite sur le port 5173) à appeler
# l'API pendant le développement. En production (front servi par FastAPI), même
# origine, donc pas de souci.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Branchement des routers. Chacun apporte son préfixe (/blocs, /sessions, ...).
for module in (
    plan, coach, ressources, etapes,          # V3
    blocs, sessions, routines, tests, bilans, parametres, ligne, stats,
):
    app.include_router(module.router)


@app.get("/api/sante", tags=["meta"])
def sante():
    """Petit point de contrôle pour vérifier que l'API répond."""
    return {"statut": "ok"}


# --------------------------------------------------------------------------- #
# Service du frontend construit (production / Docker).
# Si frontend/dist existe (après `npm run build`), on le sert à la racine.
# Sinon, on affiche un message expliquant comment lancer le front en dev.
# --------------------------------------------------------------------------- #
DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend", "dist")

if os.path.isdir(DIST):
    # assets/ = fichiers JS/CSS générés par Vite.
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(os.path.join(DIST, "index.html"))

    @app.get("/{chemin:path}", include_in_schema=False)
    def spa(chemin: str):
        """
        Renvoie index.html pour toute route inconnue : c'est React (côté client)
        qui gère la navigation entre onglets. On ne capture pas les routes d'API.
        """
        fichier = os.path.join(DIST, chemin)
        if os.path.isfile(fichier):
            return FileResponse(fichier)
        return FileResponse(os.path.join(DIST, "index.html"))
else:
    @app.get("/", include_in_schema=False)
    def pas_de_front():
        return {
            "message": "Frontend non construit. En dev : lancez Vite (npm run dev) "
                       "dans le dossier frontend/. Sinon : npm run build.",
            "docs": "/docs",
        }

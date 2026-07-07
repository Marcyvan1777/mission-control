# Dockerfile — Construit l'image de Mission Control V2.
#
# On procède en deux étapes ("multi-stage build") :
#   1) une image Node construit le frontend React (npm run build -> frontend/dist) ;
#   2) une image Python installe le backend et récupère le dist construit, puis
#      lance FastAPI qui sert à la fois l'API et le frontend.
# Résultat : une seule image, un seul port (8000), tout-en-un.

# --------- Étape 1 : build du frontend ---------
FROM node:22-alpine AS frontend
WORKDIR /app/frontend
# On copie d'abord les manifestes pour profiter du cache Docker sur npm install.
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
RUN npm run build            # génère /app/frontend/dist

# --------- Étape 2 : backend + assets ---------
FROM python:3.12-slim
WORKDIR /app

# Dépendances Python.
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Code backend et frontend construit.
COPY backend/ ./backend/
COPY --from=frontend /app/frontend/dist ./frontend/dist

# La base sera stockée dans /app/data (montez un volume pour la conserver).
ENV MC_DB_PATH=/app/data/mission_control.db
RUN mkdir -p /app/data

WORKDIR /app/backend
EXPOSE 8000
# uvicorn sert l'application ; --host 0.0.0.0 la rend joignable hors du conteneur.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

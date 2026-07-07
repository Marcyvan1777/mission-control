"""
database.py — Connexion à la base SQLite et gestion des sessions.

Cette couche est la plus basse de l'application : elle sait ouvrir un fichier
SQLite, créer les tables et fournir une "session" (une conversation temporaire
avec la base) à chaque requête HTTP. Rien d'autre ici ne connaît les détails
métier : on isole volontairement la plomberie technique.
"""

import os
from sqlmodel import SQLModel, Session, create_engine

# Emplacement du fichier de base. On le place à la racine de /backend pour qu'il
# soit facile à retrouver, sauvegarder ou supprimer. La variable d'environnement
# MC_DB_PATH permet de le surcharger (utile pour Docker ou les tests).
DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "mission_control.db")
DB_PATH = os.environ.get("MC_DB_PATH", DEFAULT_DB_PATH)
DATABASE_URL = f"sqlite:///{DB_PATH}"

# `check_same_thread=False` : FastAPI peut utiliser plusieurs threads, on autorise
# donc SQLite à être touché depuis des threads différents (chaque requête a de
# toute façon sa propre session, il n'y a pas de partage dangereux).
engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


def create_db_and_tables() -> None:
    """Crée le fichier et toutes les tables décrites dans models.py si absentes."""
    # L'import est fait ici (et pas en haut) pour éviter les imports circulaires :
    # models.py importe parfois des éléments qui dépendent de ce module.
    from . import models  # noqa: F401  (import nécessaire pour enregistrer les tables)

    SQLModel.metadata.create_all(engine)
    _migrer_colonnes_manquantes()


def _migrer_colonnes_manquantes() -> None:
    """
    Mini-migration automatique pour SQLite.

    `create_all` crée les tables manquantes mais N'AJOUTE JAMAIS de colonnes aux
    tables déjà existantes. Quand une nouvelle version du code ajoute un champ à
    un modèle (ex : Parametres.minutes_semaine en V3), une base créée avec une
    version précédente planterait au démarrage (« no such column »).

    On compare donc, table par table, les colonnes du fichier SQLite (via
    PRAGMA table_info) avec celles des modèles, et on ajoute les manquantes par
    ALTER TABLE ... ADD COLUMN, en reprenant la valeur par défaut du modèle pour
    remplir les lignes existantes. Les données déjà présentes sont préservées.
    """
    with engine.connect() as conn:
        for table in SQLModel.metadata.tables.values():
            infos = conn.exec_driver_sql(
                f"PRAGMA table_info('{table.name}')"
            ).fetchall()
            if not infos:
                continue  # table absente : create_all vient de la créer, rien à faire
            existantes = {ligne[1] for ligne in infos}  # ligne[1] = nom de colonne

            for col in table.columns:
                if col.name in existantes:
                    continue
                type_sql = col.type.compile(engine.dialect)
                ordre = f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {type_sql}'
                # Valeur par défaut scalaire du modèle (ex : 90) -> remplit
                # aussi les lignes existantes.
                if col.default is not None and getattr(col.default, "is_scalar", False):
                    valeur = col.default.arg
                    if isinstance(valeur, bool):
                        valeur = int(valeur)  # SQLite stocke les booléens en 0/1
                    if isinstance(valeur, str):
                        valeur = "'" + valeur.replace("'", "''") + "'"
                    ordre += f" DEFAULT {valeur}"
                conn.exec_driver_sql(ordre)
        conn.commit()


def get_session():
    """
    Dépendance FastAPI : ouvre une session, la fournit au router, puis la ferme.

    Le mot-clé `yield` fait de cette fonction un générateur : le code avant le
    yield s'exécute avant la requête, le code après (implicite ici, via le
    gestionnaire de contexte `with`) s'exécute une fois la réponse renvoyée.
    """
    with Session(engine) as session:
        yield session

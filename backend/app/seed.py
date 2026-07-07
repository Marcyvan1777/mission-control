"""
seed.py — Remplissage initial de la base.

Au tout premier démarrage (base vide), on insère :
- les 16 blocs de compétences avec leur budget et leur livrable ;
- les 2 routines quotidiennes ;
- les 5 jalons de La Ligne ;
- la ligne unique de paramètres (date de départ = aujourd'hui).

La fonction est "idempotente" : si les données existent déjà, elle ne fait rien.
On peut donc relancer l'application sans dupliquer les blocs.
"""

from datetime import date

from sqlmodel import Session, select

from .models import (
    Bloc,
    StatutBloc,
    Routine,
    CleRoutine,
    Jalon,
    Parametres,
    Etape,
    Ressource,
    TypeRessource,
    EtapeRessource,
)
from .curriculum import RESSOURCES, CURRICULUM

# Chaque tuple = (nom, budget_min, budget_max, livrable, ressource, statut)
BLOCS_INITIAUX = [
    ("Python cœur", 40, 60, "50 problèmes LeetCode Easy résolus", "CS50P + LeetCode", StatutBloc.en_file),
    ("Pandas / NumPy", 25, 35, "Notebook de nettoyage complet publié", "Python for Data Analysis", StatutBloc.en_file),
    ("SQL", 30, 40, "Liste SQL 50 terminée", "Mode Tutorial + DataLemur", StatutBloc.en_file),
    ("Git + Linux", 15, 20, "Repos propres + 1 PR open source", "learngitbranching + Missing Semester", StatutBloc.en_file),
    ("Stats et probabilités", 35, 50, "3 concepts expliqués et simulés en NumPy", "StatQuest + Practical Statistics", StatutBloc.en_file),
    ("Maths du ML", 20, 30, "Similarité cosinus codée à la main", "3Blue1Brown", StatutBloc.en_file),
    ("ML classique", 60, 80, "2 compétitions Kaggle + 1 algo from scratch", "Géron + Andrew Ng + Kaggle", StatutBloc.en_file),
    ("Deep learning", 50, 70, "1 modèle fine-tuné publié sur Hugging Face", "fast.ai ou Ng + Karpathy", StatutBloc.en_file),
    ("LLM théorie", 20, 30, "Attention expliquée au tableau sans notes", "Karpathy + Illustrated Transformer", StatutBloc.en_file),
    ("RAG et agents", 60, 80, "RAG pur Python + agent LangGraph sur GitHub", "DeepLearning.AI + AI Engineering (Chip Huyen)", StatutBloc.en_file),
    ("FastAPI", 20, 25, "API /predict avec tests pytest", "Documentation officielle", StatutBloc.en_file),
    ("Docker", 12, 15, "API dockerisée", "TechWorld with Nana", StatutBloc.en_file),
    ("AWS MLA-C01", 60, 80, "Certification obtenue", "Maarek + Tutorials Dojo", StatutBloc.en_file),
    ("MLOps", 15, 20, "Expériences tracées avec MLflow", "Made With ML", StatutBloc.en_file),
    ("Data engineering socle", 20, 25, "ETL personnel API vers base vers dashboard", "DE Zoomcamp modules 1, 2, 5", StatutBloc.en_file),
    # Le bloc 16 a un statut spécial "en continu" et pas de budget horaire.
    ("Communication", None, None, "1 README + 1 article par gros projet", "Storytelling with Data", StatutBloc.en_continu),
]

ROUTINES_INITIALES = [
    (CleRoutine.katas, "Katas Python", "1 kata par jour", "15 min katas seulement"),
    (CleRoutine.sql, "Katas SQL", "1 exercice SQL par jour", "15 min SQL seulement"),
]

# (code, mois, titre, détails de ce qui doit être vrai à cette gare)
JALONS_INITIAUX = [
    ("M1", 1, "Fondations posées",
     "Katas installés, Git partout, SQLBolt et Mode terminés, premier notebook pandas publié"),
    ("M3", 3, "Premières preuves",
     "50 LeetCode Easy, SQL 50 en cours, 2 compétitions Kaggle, stats N2 validées à l'oral"),
    ("M6", 6, "Cœur ML livré",
     "Bloc ML livré, RAG pur Python sur GitHub, FastAPI maîtrisé, AWS réservée ou passée"),
    ("M9", 9, "Ingénierie IA",
     "Agent LangGraph livré, projet complet dockerisé, premier article de blog publié"),
    ("M12", 12, "Autonomie complète",
     "Capable de livrer un RAG exposé en API, seul, en 4 heures, sur machine vierge, avec 3 projets défendables"),
]


def seed_if_empty(session: Session) -> None:
    """Insère les données initiales uniquement si les tables sont vides."""

    # --- Blocs ---
    if not session.exec(select(Bloc)).first():
        for ordre, (nom, bmin, bmax, livrable, ressource, statut) in enumerate(BLOCS_INITIAUX, start=1):
            session.add(Bloc(
                nom=nom, budget_min=bmin, budget_max=bmax,
                livrable=livrable, ressource=ressource,
                statut=statut, ordre=ordre,
            ))

    # --- Routines ---
    if not session.exec(select(Routine)).first():
        for cle, nom, obj_normal, obj_reduit in ROUTINES_INITIALES:
            session.add(Routine(
                cle=cle, nom=nom,
                objectif_normal=obj_normal, objectif_reduit=obj_reduit,
            ))

    # --- Jalons ---
    if not session.exec(select(Jalon)).first():
        for code, mois, titre, details in JALONS_INITIAUX:
            session.add(Jalon(code=code, mois=mois, titre=titre, details=details))

    # --- Paramètres (singleton) ---
    if not session.exec(select(Parametres)).first():
        session.add(Parametres(date_depart=date.today(), mode_examens=False))

    # On valide d'abord les blocs (pour disposer de leurs id) avant d'y rattacher
    # étapes et ressources.
    session.commit()

    # --- Bibliothèque de ressources ---
    if not session.exec(select(Ressource)).first():
        for nom, type_, competence, lien, principale, gratuit in RESSOURCES:
            session.add(Ressource(
                nom=nom, type=TypeRessource(type_), competence=competence,
                lien=lien, principale=principale, gratuit=gratuit,
            ))
        session.commit()

    # --- Curriculum : étapes de chaque bloc + liens vers les ressources ---
    if not session.exec(select(Etape)).first():
        # On indexe blocs et ressources par nom pour retrouver leurs id rapidement.
        blocs = {b.nom: b for b in session.exec(select(Bloc)).all()}
        ressources = {r.nom: r for r in session.exec(select(Ressource)).all()}

        for nom_bloc, etapes in CURRICULUM.items():
            bloc = blocs.get(nom_bloc)
            if bloc is None:
                continue
            for ordre, (titre, duree_h, noms_ressources) in enumerate(etapes, start=1):
                etape = Etape(
                    bloc_id=bloc.id, ordre=ordre, titre=titre,
                    duree_estimee_h=duree_h,
                )
                session.add(etape)
                session.commit()  # nécessaire pour obtenir etape.id avant de lier
                for nom_r in noms_ressources:
                    r = ressources.get(nom_r)
                    if r is not None:
                        session.add(EtapeRessource(etape_id=etape.id, ressource_id=r.id))
        session.commit()

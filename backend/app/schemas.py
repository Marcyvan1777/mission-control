"""
schemas.py — Les schémas Pydantic d'entrée et de sortie de l'API.

Pourquoi séparer les schémas des modèles (models.py) ?
- Les modèles décrivent ce qui est STOCKÉ en base (avec id, dates internes...).
- Les schémas décrivent ce que le client PEUT ENVOYER (création/modification)
  et ce que l'API RENVOIE (parfois enrichi, ex: heures cumulées, alertes).
Cette séparation évite qu'un client puisse écrire des champs interdits (comme
l'id ou un statut arbitraire) et permet d'ajouter des champs calculés en sortie.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from .models import StatutBloc


# --------------------------------------------------------------------------- #
# Blocs
# --------------------------------------------------------------------------- #
class BlocLu(BaseModel):
    """Bloc renvoyé au client, enrichi de champs calculés."""
    id: int
    nom: str
    budget_min: Optional[float]
    budget_max: Optional[float]
    livrable: str
    ressource: str
    statut: StatutBloc
    ordre: int
    notes_md: str
    personnalise: bool
    date_demarrage: Optional[date]
    date_livraison: Optional[date]
    heures_cumulees: float = 0.0            # calculé : somme des sessions
    alerte_depassement: Optional[dict] = None  # calculé : signal "trop lent" éventuel


class BlocCreer(BaseModel):
    """Champs autorisés pour créer un bloc personnalisé."""
    nom: str
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    livrable: str = ""
    ressource: str = ""


class BlocModifier(BaseModel):
    """Champs modifiables d'un bloc (tous optionnels : on n'envoie que le nécessaire)."""
    nom: Optional[str] = None
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    livrable: Optional[str] = None
    ressource: Optional[str] = None
    notes_md: Optional[str] = None


# --------------------------------------------------------------------------- #
# Sessions de travail
# --------------------------------------------------------------------------- #
class SessionCreer(BaseModel):
    bloc_id: int
    date: Optional[date] = None            # défaut : aujourd'hui (géré côté router)
    duree_h: float = Field(gt=0, description="Durée en heures, par pas de 0,5")
    note_production: str = ""


class SessionModifier(BaseModel):
    bloc_id: Optional[int] = None
    date: Optional[date] = None
    duree_h: Optional[float] = Field(default=None, gt=0)
    note_production: Optional[str] = None


class SessionLue(BaseModel):
    id: int
    bloc_id: int
    date: date
    duree_h: float
    note_production: str


# --------------------------------------------------------------------------- #
# Routines
# --------------------------------------------------------------------------- #
class RoutineLue(BaseModel):
    id: int
    cle: str
    nom: str
    objectif_normal: str
    objectif_reduit: str
    streak: int                            # calculé
    fait_aujourdhui: bool                  # calculé


# --------------------------------------------------------------------------- #
# Tests de vérité
# --------------------------------------------------------------------------- #
class TestLu(BaseModel):
    id: int
    bloc_id: int
    bloc_nom: str                          # confort d'affichage
    type: str
    date_echeance: date
    statut: str
    origine: str
    echu: bool                             # calculé : échéance dépassée et encore en attente


# --------------------------------------------------------------------------- #
# Bilans
# --------------------------------------------------------------------------- #
class BilanCreer(BaseModel):
    date: Optional[date] = None
    produit: str = ""
    creneaux_profonds: str = ""


class BilanLu(BaseModel):
    id: int
    date: date
    produit: str
    creneaux_profonds: str
    heures_semaine: float


# --------------------------------------------------------------------------- #
# Paramètres
# --------------------------------------------------------------------------- #
class ParametresModifier(BaseModel):
    date_depart: Optional[date] = None
    mode_examens: Optional[bool] = None
    minutes_semaine: Optional[int] = Field(default=None, ge=0, le=24 * 60)
    minutes_weekend: Optional[int] = Field(default=None, ge=0, le=24 * 60)


class ParametresLu(BaseModel):
    id: int
    date_depart: date
    mode_examens: bool
    examens_debut: Optional[date]
    examens_fin: Optional[date]
    minutes_semaine: int
    minutes_weekend: int


# --------------------------------------------------------------------------- #
# V3 — Bibliothèque de ressources
# --------------------------------------------------------------------------- #
class RessourceLue(BaseModel):
    id: int
    nom: str
    type: str
    competence: str
    lien: str
    principale: bool
    gratuit: bool
    favori: bool


class RessourceCreer(BaseModel):
    nom: str
    type: str = "documentation"
    competence: str = ""
    lien: str = ""
    principale: bool = False
    gratuit: bool = True


class RessourceModifier(BaseModel):
    nom: Optional[str] = None
    type: Optional[str] = None
    competence: Optional[str] = None
    lien: Optional[str] = None
    principale: Optional[bool] = None
    gratuit: Optional[bool] = None
    favori: Optional[bool] = None


# --------------------------------------------------------------------------- #
# V3 — Étapes du curriculum
# --------------------------------------------------------------------------- #
class EtapeLue(BaseModel):
    id: int
    bloc_id: int
    ordre: int
    titre: str
    duree_estimee_h: float
    minutes_faites: int
    minutes_restantes: int                 # calculé par le moteur
    statut: str
    ressources: list[RessourceLue] = []


class EtapeCreer(BaseModel):
    titre: str
    duree_estimee_h: float = Field(gt=0)


class EtapeModifier(BaseModel):
    titre: Optional[str] = None
    duree_estimee_h: Optional[float] = Field(default=None, gt=0)
    statut: Optional[str] = None           # ex: marquer "terminee" manuellement


# --------------------------------------------------------------------------- #
# V3 — Plan du jour
# --------------------------------------------------------------------------- #
class TacheLue(BaseModel):
    id: int
    ordre: int
    type: str
    titre: str
    duree_min: int
    ref_id: Optional[int]
    ref_cle: Optional[str] = None          # pour une routine : sa clé (katas / sql)
    statut_validation: str
    minutes_reelles: int
    note: str
    ressources: list[RessourceLue] = []    # les ressources exactes à utiliser


class PlanLu(BaseModel):
    id: int
    date: date
    type_jour: str
    minutes_disponibles: int
    cloture: bool
    taux_suivi: Optional[float]
    taches: list[TacheLue]


class GenererRequete(BaseModel):
    """Corps de POST /plan/generer : budget ponctuel « aujourd'hui j'ai X minutes »."""
    minutes_override: Optional[int] = Field(default=None, ge=0, le=24 * 60)


class ValidationTache(BaseModel):
    """Validation du soir pour UNE tâche du plan."""
    tache_id: int
    statut: str                            # fait / partiel / non_fait
    minutes_reelles: int = Field(default=0, ge=0)
    note: str = ""


class ClotureRequete(BaseModel):
    validations: list[ValidationTache] = []


class PlanHistoriqueLu(BaseModel):
    """Résumé d'un plan passé (pour l'historique et le taux de suivi)."""
    id: int
    date: date
    type_jour: str
    minutes_disponibles: int
    cloture: bool
    taux_suivi: Optional[float]


# --------------------------------------------------------------------------- #
# V3 — Coach (couche LLM optionnelle)
# --------------------------------------------------------------------------- #
class AjusterRequete(BaseModel):
    """« Ajuster ma journée » en langage naturel (ex : « je n'ai que 45 minutes »)."""
    texte: str


class ExerciceLu(BaseModel):
    """Exercice de kata du jour (généré par l'IA, ou repli vers les plateformes)."""
    competence: str
    actif: bool                            # True si l'IA a réellement rédigé l'exercice
    exercice: str
    existe: bool = True                    # False = aucun exercice fixé pour ce jour
    plateformes: list[RessourceLue] = []   # où s'entraîner (toujours fourni)


class EvaluationRequete(BaseModel):
    """Soumission d'une réponse à un exercice pour correction par l'IA."""
    competence: str = ""
    exercice: str                          # l'énoncé (renvoyé par le client)
    reponse: str                           # le code / la réponse de l'utilisateur


class EvaluationLue(BaseModel):
    actif: bool                            # True si l'IA a réellement corrigé
    retour: str                            # verdict + pistes d'amélioration

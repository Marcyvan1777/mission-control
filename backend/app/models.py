"""
models.py — Les tables de la base de données (couche "modèle").

Chaque classe marquée `table=True` devient une table SQLite. Un objet de cette
classe = une ligne. SQLModel combine SQLAlchemy (le moteur SQL) et Pydantic (la
validation des données) : on décrit la structure une seule fois.

On centralise aussi ici les "énumérations" (listes de valeurs autorisées) pour
les statuts, afin d'éviter les fautes de frappe ailleurs dans le code.
"""

from datetime import date, datetime, timezone
import datetime as _dt  # alias pour annoter un champ nommé "date" sans conflit
from enum import Enum
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def _maintenant() -> datetime:
    """Horodatage UTC « conscient » du fuseau (remplace utcnow, déprécié)."""
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- #
# Énumérations : les seules valeurs autorisées pour certains champs.
# --------------------------------------------------------------------------- #
class StatutBloc(str, Enum):
    """Cycle de vie d'un bloc de compétence."""
    en_file = "en_file"        # pas encore commencé
    en_cours = "en_cours"      # le fameux "bloc dominant" (un seul à la fois)
    en_pause = "en_pause"      # démarré puis suspendu
    livre = "livre"            # livrable publié -> déclenche les tests de vérité
    en_continu = "en_continu"  # statut spécial (bloc Communication) : jamais "fini"


class TypeTest(str, Enum):
    """Les deux tests de vérité programmés à la livraison d'un bloc."""
    oral_3min = "oral_3min"              # explication orale 3 minutes, à J+2
    reconstruction = "reconstruction"    # reconstruction de mémoire, à J+7


class StatutTest(str, Enum):
    en_attente = "en_attente"
    reussi = "reussi"
    echoue = "echoue"


class CleRoutine(str, Enum):
    """Les deux routines quotidiennes parallèles."""
    katas = "katas"
    sql = "sql"


class StatutEtape(str, Enum):
    """État d'une étape du curriculum d'un bloc."""
    a_faire = "a_faire"
    en_cours = "en_cours"      # au moins quelques minutes accumulées
    terminee = "terminee"


class TypeRessource(str, Enum):
    """Nature d'une ressource de la bibliothèque."""
    livre = "livre"
    video = "video"
    cours = "cours"
    plateforme = "plateforme"
    documentation = "documentation"


class TypeJour(str, Enum):
    """Type de journée retenu par le moteur de planification."""
    semaine = "semaine"
    weekend = "weekend"
    examens = "examens"


class TypeTache(str, Enum):
    """Nature d'une tâche du plan du jour (fixe l'ordre de priorité)."""
    routine = "routine"            # P1
    test = "test"                  # P2 (test de vérité échu)
    etape = "etape"                # P3 (progression du bloc dominant)
    communication = "communication"  # tâche créée à la livraison d'un bloc
    bilan = "bilan"                # P4 (dimanche)
    info = "info"                  # message (ex: pas de bloc dominant)


class StatutValidation(str, Enum):
    """Résultat de la validation du soir pour une tâche."""
    a_faire = "a_faire"
    fait = "fait"
    partiel = "partiel"
    non_fait = "non_fait"


# --------------------------------------------------------------------------- #
# Tables.
# --------------------------------------------------------------------------- #
class Bloc(SQLModel, table=True):
    """Une compétence à acquérir (il y en a 16 au départ)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    nom: str
    budget_min: Optional[float] = None          # heures minimales estimées
    budget_max: Optional[float] = None           # heures maximales (sert au signal "trop lent")
    livrable: str                                # la preuve concrète attendue
    ressource: str                               # la ressource principale conseillée
    statut: StatutBloc = Field(default=StatutBloc.en_file)
    ordre: int = 0                               # ordre d'affichage / progression pédagogique
    notes_md: str = ""                           # carnet d'architecture (markdown libre)
    personnalise: bool = False                   # True si créé par l'utilisateur (donc supprimable)
    date_demarrage: Optional[date] = None
    date_livraison: Optional[date] = None


class SessionTravail(SQLModel, table=True):
    """Une session de travail loguée : X heures sur un bloc, un jour donné."""
    id: Optional[int] = Field(default=None, primary_key=True)
    bloc_id: int = Field(foreign_key="bloc.id")
    date: date
    duree_h: float                               # par pas de 0,5 h côté interface
    note_production: str = ""                     # "ce que j'ai produit"
    cree_le: datetime = Field(default_factory=_maintenant)


class Routine(SQLModel, table=True):
    """Définition d'une habitude quotidienne (katas Python, SQL)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    cle: CleRoutine = Field(index=True, unique=True)
    nom: str
    objectif_normal: str = ""
    objectif_reduit: str = ""                     # objectif affiché en mode examens


class RoutineCheck(SQLModel, table=True):
    """Une coche = la routine a été faite ce jour-là (base du calcul de streak)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    routine_id: int = Field(foreign_key="routine.id")
    date: date


class TestVerite(SQLModel, table=True):
    """Un test de vérité programmé automatiquement à la livraison d'un bloc."""
    # Indique à pytest de NE PAS confondre cette classe avec une classe de test
    # (son nom commence par "Test"), ce n'est qu'un modèle de données.
    __test__ = False

    id: Optional[int] = Field(default=None, primary_key=True)
    bloc_id: int = Field(foreign_key="bloc.id")
    type: TypeTest
    date_echeance: date
    statut: StatutTest = Field(default=StatutTest.en_attente)
    origine: str = ""                             # ex: "livraison" ou "reprise après échec"
    cree_le: datetime = Field(default_factory=_maintenant)


class Bilan(SQLModel, table=True):
    """Le bilan hebdomadaire du dimanche soir."""
    id: Optional[int] = Field(default=None, primary_key=True)
    date: date                                    # date du dimanche concerné
    produit: str = ""                             # "qu'ai-je produit cette semaine ?"
    creneaux_profonds: str = ""                   # "mes 3 créneaux profonds de la semaine prochaine"
    heures_semaine: float = 0.0                   # total d'heures loguées cette semaine (photo)
    cree_le: datetime = Field(default_factory=_maintenant)


class Jalon(SQLModel, table=True):
    """Une gare-jalon de La Ligne (M1, M3, M6, M9, M12)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str                                     # "M1", "M3", ...
    mois: int                                     # 1, 3, 6, 9, 12 (position sur la frise)
    titre: str
    details: str


class Parametres(SQLModel, table=True):
    """Configuration globale (une seule ligne : c'est un "singleton")."""
    id: Optional[int] = Field(default=None, primary_key=True)
    date_depart: date                             # début des 12 mois -> position de la locomotive
    mode_examens: bool = False                    # met le plan en pause officielle
    examens_debut: Optional[date] = None
    examens_fin: Optional[date] = None
    # Temps disponibles par défaut, utilisés par le moteur de planification.
    minutes_semaine: int = 90                     # créneau par défaut un jour de semaine
    minutes_weekend: int = 180                    # créneau par défaut le week-end


# --------------------------------------------------------------------------- #
# Nouveautés V3 : curriculum (étapes), bibliothèque (ressources) et plan du jour.
# --------------------------------------------------------------------------- #
class Etape(SQLModel, table=True):
    """
    Une étape ordonnée du curriculum d'un bloc (ex : « CS50P leçons 0 à 4 »).

    `minutes_faites` accumule les minutes réellement validées ; quand elle atteint
    la durée estimée (ou que l'utilisateur marque l'étape terminée), le moteur
    passe à l'étape suivante.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    bloc_id: int = Field(foreign_key="bloc.id", index=True)
    ordre: int                                    # position dans le bloc (1, 2, 3, ...)
    titre: str
    duree_estimee_h: float                        # budget de l'étape en heures
    minutes_faites: int = 0                       # minutes validées cumulées
    statut: StatutEtape = Field(default=StatutEtape.a_faire)


class Ressource(SQLModel, table=True):
    """Une entrée de la bibliothèque de ressources (livre, vidéo, cours, ...)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    nom: str
    type: TypeRessource
    competence: str = ""                          # bloc/compétence associée (texte lisible)
    lien: str = ""
    principale: bool = False                      # badge "ressource principale"
    gratuit: bool = True
    favori: bool = False


class EtapeRessource(SQLModel, table=True):
    """Table de liaison N–N entre une étape et ses ressources."""
    etape_id: Optional[int] = Field(default=None, foreign_key="etape.id", primary_key=True)
    ressource_id: Optional[int] = Field(default=None, foreign_key="ressource.id", primary_key=True)


class PlanJour(SQLModel, table=True):
    """Le plan généré pour une journée donnée (avec son historique de suivi)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    # On annote via l'alias _dt.date car le nom du champ "date" masquerait sinon
    # le type "date" lors de la résolution des annotations par Pydantic.
    date: _dt.date = Field(index=True, unique=True)   # un seul plan par jour
    type_jour: TypeJour
    minutes_disponibles: int
    genere_le: datetime = Field(default_factory=_maintenant)
    cloture: bool = False                          # journée validée le soir ?
    taux_suivi: Optional[float] = None             # part des minutes prévues réellement faites


class TachePlan(SQLModel, table=True):
    """Une ligne du plan du jour : une tâche à faire, puis à valider le soir."""
    id: Optional[int] = Field(default=None, primary_key=True)
    plan_id: int = Field(foreign_key="planjour.id", index=True)
    ordre: int                                     # ordre d'affichage / de priorité
    type: TypeTache
    titre: str
    duree_min: int
    ref_id: Optional[int] = None                   # id d'étape, de test ou de routine selon le type
    statut_validation: StatutValidation = Field(default=StatutValidation.a_faire)
    minutes_reelles: int = 0
    note: str = ""


class ExerciceJour(SQLModel, table=True):
    """
    L'exercice de kata FIXÉ pour un jour et une routine (katas Python / SQL).

    On le persiste pour qu'il reste STABLE toute la journée : une fois généré, il
    ne change plus quand on change d'onglet ou qu'on redémarre le serveur. La
    contrainte d'unicité (date, cle) garantit un seul exercice par jour et par
    routine.
    """
    __table_args__ = (UniqueConstraint("date", "cle", name="uq_exercice_jour"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    date: _dt.date = Field(index=True)
    cle: str = Field(index=True)                    # clé de routine : "katas" / "sql"
    competence: str = ""
    exercice: str
    genere_par_ia: bool = False                     # True si rédigé par le LLM (sinon repli)
    genere_le: datetime = Field(default_factory=_maintenant)

"""
services/rules.py — Les règles métier héritées des versions précédentes.

(Déménagé depuis app/logic.py en V3 : les règles vivent désormais dans le
dossier services/, à côté du moteur de planification. app/logic.py reste un
simple alias de compatibilité.)

Règles couvertes ici :
- la règle de la série (un seul bloc dominant) ;
- les tests de vérité (J+2 / J+7, reprise après échec) ;
- la règle Communication (tâches créées automatiquement à chaque livraison) ;
- le calcul de streak ;
- les signaux "trop lent" et "consommation".
"""

from datetime import date, timedelta
from typing import Optional

from sqlmodel import Session, select

from ..models import (
    Bloc, StatutBloc,
    SessionTravail,
    Routine, RoutineCheck,
    TestVerite, TypeTest, StatutTest,
    Etape,
)
from ..curriculum import TACHE_COMMUNICATION_README, TACHE_COMMUNICATION_ARTICLE


# --------------------------------------------------------------------------- #
# Règle 1 — La règle de la série : un seul bloc dominant à la fois.
# --------------------------------------------------------------------------- #
def bloc_en_cours(session: Session) -> Optional[Bloc]:
    """Renvoie le bloc actuellement `en_cours`, ou None s'il n'y en a pas."""
    return session.exec(
        select(Bloc).where(Bloc.statut == StatutBloc.en_cours)
    ).first()


class RegleSerieViolee(Exception):
    """Levée quand on tente de démarrer un bloc alors qu'un autre est en cours."""
    def __init__(self, bloc_actuel: Bloc):
        self.bloc_actuel = bloc_actuel
        super().__init__(
            f"Un bloc est déjà en cours : « {bloc_actuel.nom} ». "
            "Livrez-le ou mettez-le en pause avant d'en démarrer un autre."
        )


def demarrer_bloc(session: Session, bloc: Bloc) -> Bloc:
    """
    Démarre un bloc en respectant la règle de la série.

    Si un autre bloc est déjà `en_cours`, on refuse (exception -> HTTP 409).
    """
    actuel = bloc_en_cours(session)
    if actuel is not None and actuel.id != bloc.id:
        raise RegleSerieViolee(actuel)

    bloc.statut = StatutBloc.en_cours
    if bloc.date_demarrage is None:
        bloc.date_demarrage = date.today()
    session.add(bloc)
    session.commit()
    session.refresh(bloc)
    return bloc


def mettre_en_pause(session: Session, bloc: Bloc) -> Bloc:
    """Suspend un bloc : il libère la place pour un autre bloc dominant."""
    bloc.statut = StatutBloc.en_pause
    session.add(bloc)
    session.commit()
    session.refresh(bloc)
    return bloc


# --------------------------------------------------------------------------- #
# Règle 3 — Les tests de vérité + Règle Communication (à la livraison).
# --------------------------------------------------------------------------- #
def livrer_bloc(session: Session, bloc: Bloc, aujourd_hui: Optional[date] = None) -> Bloc:
    """
    Marque un bloc comme `livre` et déclenche les automatismes de livraison :

    1. programme les deux tests de vérité :
       - explication orale 3 minutes à J+2 ;
       - reconstruction de mémoire à J+7 ;
    2. règle Communication : ajoute une étape « README + présentation 5 min »
       au bloc Communication, et un « article de blog » tous les deux blocs livrés.
    """
    aujourd_hui = aujourd_hui or date.today()
    bloc.statut = StatutBloc.livre
    bloc.date_livraison = aujourd_hui
    session.add(bloc)

    session.add(TestVerite(
        bloc_id=bloc.id, type=TypeTest.oral_3min,
        date_echeance=aujourd_hui + timedelta(days=2), origine="livraison",
    ))
    session.add(TestVerite(
        bloc_id=bloc.id, type=TypeTest.reconstruction,
        date_echeance=aujourd_hui + timedelta(days=7), origine="livraison",
    ))
    session.commit()

    # --- Règle Communication ---
    comm = session.exec(select(Bloc).where(Bloc.nom == "Communication")).first()
    if comm is not None and comm.id != bloc.id:
        etapes_comm = session.exec(select(Etape).where(Etape.bloc_id == comm.id)).all()
        prochain_ordre = max((e.ordre for e in etapes_comm), default=0) + 1

        # Une tâche README/présentation par bloc livré (2 à 3 h -> 2,5 h).
        session.add(Etape(
            bloc_id=comm.id, ordre=prochain_ordre,
            titre=f"{TACHE_COMMUNICATION_README} — {bloc.nom}",
            duree_estimee_h=2.5,
        ))

        # Tous les deux blocs livrés : une tâche article de blog.
        nb_livres = len(session.exec(
            select(Bloc).where(Bloc.statut == StatutBloc.livre)
        ).all())
        if nb_livres > 0 and nb_livres % 2 == 0:
            session.add(Etape(
                bloc_id=comm.id, ordre=prochain_ordre + 1,
                titre=f"{TACHE_COMMUNICATION_ARTICLE} — après {nb_livres} blocs livrés",
                duree_estimee_h=3,
            ))
        session.commit()

    session.refresh(bloc)
    return bloc


def marquer_test(session: Session, test: TestVerite, reussi: bool,
                 aujourd_hui: Optional[date] = None) -> Optional[TestVerite]:
    """
    Marque un test réussi ou échoué.

    Un échec n'est pas une faute : c'est une information. On reprogramme donc
    automatiquement une reconstruction de mémoire à J+7 pour reprendre la notion.
    Renvoie le nouveau test créé en cas d'échec (sinon None).
    """
    aujourd_hui = aujourd_hui or date.today()
    nouveau = None

    if reussi:
        test.statut = StatutTest.reussi
    else:
        test.statut = StatutTest.echoue
        nouveau = TestVerite(
            bloc_id=test.bloc_id,
            type=TypeTest.reconstruction,
            date_echeance=aujourd_hui + timedelta(days=7),
            origine="reprise après échec",
        )
        session.add(nouveau)

    session.add(test)
    session.commit()
    if nouveau is not None:
        session.refresh(nouveau)
    return nouveau


# --------------------------------------------------------------------------- #
# Règle 2 — Le calcul du streak (jours consécutifs).
# --------------------------------------------------------------------------- #
def calculer_streak(dates_faites: set[date], aujourd_hui: Optional[date] = None) -> int:
    """
    Compte le nombre de jours consécutifs jusqu'à aujourd'hui.

    Point clé de la méthode : la journée en cours ne casse PAS la série si elle
    n'est pas encore cochée. On commence donc à compter à partir d'aujourd'hui
    si coché, sinon à partir d'hier.
    """
    aujourd_hui = aujourd_hui or date.today()
    jour = aujourd_hui if aujourd_hui in dates_faites else aujourd_hui - timedelta(days=1)

    streak = 0
    while jour in dates_faites:
        streak += 1
        jour -= timedelta(days=1)
    return streak


def streak_routine(session: Session, routine: Routine, aujourd_hui: Optional[date] = None) -> int:
    """Récupère les coches d'une routine et calcule sa série."""
    checks = session.exec(
        select(RoutineCheck).where(RoutineCheck.routine_id == routine.id)
    ).all()
    return calculer_streak({c.date for c in checks}, aujourd_hui)


# --------------------------------------------------------------------------- #
# Règle 4 — Le signal "trop lent" : heures loguées > 2 × budget max.
# --------------------------------------------------------------------------- #
def heures_bloc(session: Session, bloc_id: int) -> float:
    """Somme des heures loguées sur un bloc."""
    sessions = session.exec(
        select(SessionTravail).where(SessionTravail.bloc_id == bloc_id)
    ).all()
    return sum(s.duree_h for s in sessions)


def signal_trop_lent(bloc: Bloc, heures: float) -> Optional[dict]:
    """
    Renvoie une alerte + le remède si le bloc dépasse le double de son budget
    max sans avoir été livré. Sinon None.
    """
    if bloc.budget_max is None or bloc.statut == StatutBloc.livre:
        return None
    if heures > 2 * bloc.budget_max:
        return {
            "type": "trop_lent",
            "message": (
                f"{heures:g} h loguées sur « {bloc.nom} » pour un budget max de "
                f"{bloc.budget_max:g} h : vous dépassez le double sans livraison."
            ),
            "remede": "Réduisez le périmètre et fixez une date de livrable à 10 jours.",
        }
    return None


# --------------------------------------------------------------------------- #
# Règle 5 — Le signal "consommation" : 0 h deux semaines de suite.
# --------------------------------------------------------------------------- #
def lundi_de(jour: date) -> date:
    """Renvoie le lundi de la semaine contenant `jour` (semaine ISO)."""
    return jour - timedelta(days=jour.weekday())


def heures_semaine(session: Session, lundi: date) -> float:
    """Total d'heures loguées sur la semaine commençant le `lundi` donné."""
    dimanche = lundi + timedelta(days=6)
    sessions = session.exec(
        select(SessionTravail).where(
            SessionTravail.date >= lundi,
            SessionTravail.date <= dimanche,
        )
    ).all()
    return sum(s.duree_h for s in sessions)


def signal_consommation(session: Session, aujourd_hui: Optional[date] = None) -> Optional[dict]:
    """
    Alerte si zéro heure loguée sur les deux dernières semaines complètes.
    C'est le détecteur du "mode consommation ou abandon silencieux".
    """
    aujourd_hui = aujourd_hui or date.today()
    lundi_actuel = lundi_de(aujourd_hui)
    lundi_precedent = lundi_actuel - timedelta(days=7)

    h1 = heures_semaine(session, lundi_actuel)
    h2 = heures_semaine(session, lundi_precedent)
    if h1 == 0 and h2 == 0:
        return {
            "type": "consommation",
            "message": "Zéro heure loguée sur deux semaines consécutives.",
            "remede": "Mode consommation ou abandon silencieux : reprenez un créneau profond dès demain.",
        }
    return None

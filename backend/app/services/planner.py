"""
services/planner.py — LE MOTEUR DE PLANIFICATION DÉTERMINISTE (le cœur de la V3).

Chaque matin, ce moteur compose le plan du jour à partir de l'état de la base,
selon un ordre de priorité STRICT et sans aucune intelligence artificielle :

    P1. Les routines : katas Python 20 min + SQL 20 min, tous les jours.
        En mode Examens : katas 15 min seulement, et RIEN d'autre.
    P2. Les tests de vérité échus : 30 min chacun, avant toute progression.
    P3. Le reste du temps -> la prochaine étape non terminée du bloc dominant,
        découpée à la taille du créneau restant.
        (puis, s'il reste du temps, une tâche Communication en attente)
    P4. Le dimanche : la tâche « Bilan de la semaine (20 min) ».

Le module est PUR au sens où il ne connaît ni HTTP ni LLM : uniquement la base
et des dates. C'est ce qui le rend entièrement testable avec pytest. La couche
coach (services/coach.py) peut reformuler le plan ou proposer un autre budget de
minutes, mais c'est TOUJOURS ce moteur qui décide du contenu et de l'ordre.

Le "report" des tâches ne nécessite aucune file d'attente : le moteur recalcule
chaque jour à partir de l'état réel (minutes accumulées sur les étapes, tests
encore en attente). Une tâche non faite hier réapparaît donc mécaniquement, et
une tâche partielle réapparaît avec sa durée restante.
"""

from datetime import date
from typing import Optional

from sqlmodel import Session, select

from ..models import (
    Bloc, StatutBloc,
    Etape, StatutEtape,
    Routine, RoutineCheck, CleRoutine,
    TestVerite, StatutTest, TypeTest,
    SessionTravail,
    Parametres,
    PlanJour, TachePlan, TypeJour, TypeTache, StatutValidation,
)
from . import rules

# --- Constantes du moteur (les durées de la méthode) ------------------------ #
ROUTINE_KATAS_MIN = 20      # katas Python quotidiens
ROUTINE_SQL_MIN = 20        # SQL quotidien
ROUTINE_EXAMENS_MIN = 15    # katas réduits en mode examens
TEST_VERITE_MIN = 30        # un test de vérité échu = 30 min
BILAN_MIN = 20              # bilan du dimanche
CRENEAU_MIN = 15            # en dessous de 15 min restantes, pas de progression

LIBELLE_TEST = {
    TypeTest.oral_3min: "Explication orale 3 min",
    TypeTest.reconstruction: "Reconstruction de mémoire",
}


# --------------------------------------------------------------------------- #
# Petites fonctions d'état, utilisées par le moteur.
# --------------------------------------------------------------------------- #
def minutes_restantes(etape: Etape) -> int:
    """Minutes qu'il reste à faire sur une étape (jamais négatif)."""
    return max(0, int(round(etape.duree_estimee_h * 60)) - etape.minutes_faites)


def prochaine_etape(session: Session, bloc_id: int) -> Optional[Etape]:
    """
    Renvoie la première étape non terminée d'un bloc (dans l'ordre pédagogique).

    Au passage, si une étape a déjà consommé tout son budget sans avoir été
    marquée terminée, on la clôt ("rattrapage paresseux") et on passe à la suivante.
    """
    etapes = session.exec(
        select(Etape)
        .where(Etape.bloc_id == bloc_id, Etape.statut != StatutEtape.terminee)
        .order_by(Etape.ordre)
    ).all()
    for e in etapes:
        if minutes_restantes(e) == 0:
            e.statut = StatutEtape.terminee
            session.add(e)
            session.commit()
            continue
        return e
    return None


def tests_echus(session: Session, jour: date) -> list[TestVerite]:
    """Tests de vérité encore en attente dont l'échéance est atteinte."""
    return session.exec(
        select(TestVerite)
        .where(
            TestVerite.statut == StatutTest.en_attente,
            TestVerite.date_echeance <= jour,
        )
        .order_by(TestVerite.date_echeance)
    ).all()


def taches_du_plan(session: Session, plan_id: int) -> list[TachePlan]:
    """Les tâches d'un plan, dans l'ordre de priorité."""
    return session.exec(
        select(TachePlan).where(TachePlan.plan_id == plan_id).order_by(TachePlan.ordre)
    ).all()


def obtenir_plan(session: Session, jour: date) -> Optional[PlanJour]:
    """Le plan déjà enregistré pour ce jour, s'il existe."""
    return session.exec(select(PlanJour).where(PlanJour.date == jour)).first()


def resynchroniser_plan(session: Session, jour: Optional[date] = None) -> None:
    """
    Recalcule le plan NON clôturé d'un jour pour refléter un changement d'état.

    À appeler quand un fait qui détermine le plan change en cours de journée :
    on démarre / met en pause / livre un bloc dominant, on termine une étape à la
    main… Le plan étant un simple cache de l'état, on le régénère à partir de la
    réalité. On PRÉSERVE le budget de minutes déjà choisi pour la journée (par ex.
    un « aujourd'hui j'ai 45 minutes »), pour ne pas écraser ce réglage.

    Ne fait rien s'il n'existe pas encore de plan (rien à resynchroniser) ou si le
    plan du jour est déjà clôturé (le passé ne se réécrit pas).
    """
    jour = jour or date.today()
    plan = obtenir_plan(session, jour)
    if plan is None or plan.cloture:
        return
    budget_courant = plan.minutes_disponibles
    generer_plan(session, jour=jour, minutes_override=budget_courant)


def _bloc_communication(session: Session) -> Optional[Bloc]:
    return session.exec(select(Bloc).where(Bloc.nom == "Communication")).first()


# --------------------------------------------------------------------------- #
# GÉNÉRATION DU PLAN — l'algorithme central.
# --------------------------------------------------------------------------- #
def generer_plan(
    session: Session,
    jour: Optional[date] = None,
    minutes_override: Optional[int] = None,
) -> PlanJour:
    """
    Génère (ou régénère) le plan d'une journée.

    - Si un plan non clôturé existe déjà pour ce jour, il est remplacé
      (c'est le bouton « régénérer », ou l'ajustement du budget de minutes).
    - Si le plan du jour est déjà clôturé, on le renvoie tel quel : la journée
      est terminée, on ne réécrit pas l'histoire.
    """
    jour = jour or date.today()
    params = session.exec(select(Parametres)).first()

    existant = obtenir_plan(session, jour)
    if existant is not None:
        if existant.cloture:
            return existant
        # Régénération : on efface le plan du jour et ses tâches, puis on repart.
        for t in taches_du_plan(session, existant.id):
            session.delete(t)
        session.delete(existant)
        session.commit()

    # --- 1. Type de jour et budget de minutes ---
    if params is not None and params.mode_examens:
        type_jour = TypeJour.examens
    elif jour.weekday() >= 5:  # 5 = samedi, 6 = dimanche
        type_jour = TypeJour.weekend
    else:
        type_jour = TypeJour.semaine

    if minutes_override is not None:
        budget = max(0, minutes_override)
    elif type_jour == TypeJour.weekend:
        budget = params.minutes_weekend if params else 180
    else:
        budget = params.minutes_semaine if params else 90

    plan = PlanJour(date=jour, type_jour=type_jour, minutes_disponibles=budget)
    session.add(plan)
    session.commit()
    session.refresh(plan)

    # On construit d'abord la liste en mémoire, on ne persiste qu'à la fin.
    taches: list[dict] = []
    routines = {r.cle: r for r in session.exec(select(Routine)).all()}

    # --- P1. Routines (cas particulier : mode examens = katas 15 et RIEN d'autre) ---
    if type_jour == TypeJour.examens:
        katas = routines.get(CleRoutine.katas)
        taches.append(dict(
            type=TypeTache.routine,
            titre="Katas Python — 15 min seulement (mode examens, priorité au master)",
            duree_min=ROUTINE_EXAMENS_MIN,
            ref_id=katas.id if katas else None,
        ))
        _persister(session, plan, taches)
        return plan

    reste = budget
    katas = routines.get(CleRoutine.katas)
    sql = routines.get(CleRoutine.sql)
    taches.append(dict(type=TypeTache.routine, titre="Katas Python",
                       duree_min=ROUTINE_KATAS_MIN, ref_id=katas.id if katas else None))
    taches.append(dict(type=TypeTache.routine, titre="Katas SQL",
                       duree_min=ROUTINE_SQL_MIN, ref_id=sql.id if sql else None))
    reste -= ROUTINE_KATAS_MIN + ROUTINE_SQL_MIN

    # --- P2. Tests de vérité échus : 30 min chacun, AVANT toute progression ---
    for t in tests_echus(session, jour):
        bloc = session.get(Bloc, t.bloc_id)
        taches.append(dict(
            type=TypeTache.test,
            titre=f"Test de vérité — {LIBELLE_TEST[t.type]} ({bloc.nom if bloc else '?'})",
            duree_min=TEST_VERITE_MIN,
            ref_id=t.id,
        ))
        reste -= TEST_VERITE_MIN
    reste = max(0, reste)

    # --- P3. Le reste du temps -> prochaine étape du bloc dominant ---
    dominant = rules.bloc_en_cours(session)
    if dominant is None:
        taches.append(dict(
            type=TypeTache.info,
            titre="Aucun bloc dominant actif — choisissez votre prochain bloc dans l'écran Blocs.",
            duree_min=0, ref_id=None,
        ))
    else:
        etape = prochaine_etape(session, dominant.id)
        if etape is None:
            taches.append(dict(
                type=TypeTache.info,
                titre=f"Toutes les étapes de « {dominant.nom} » sont terminées — publiez le livrable !",
                duree_min=0, ref_id=None,
            ))
        elif reste >= CRENEAU_MIN:
            # L'étape est découpée à la taille du créneau restant.
            duree = min(reste, minutes_restantes(etape))
            taches.append(dict(
                type=TypeTache.etape,
                titre=f"{dominant.nom} — {etape.titre}",
                duree_min=duree, ref_id=etape.id,
            ))
            reste -= duree

    # --- P3 bis. S'il reste du temps : une tâche Communication en attente ---
    comm = _bloc_communication(session)
    if comm is not None and reste >= CRENEAU_MIN:
        etape_comm = prochaine_etape(session, comm.id)
        if etape_comm is not None:
            duree = min(reste, minutes_restantes(etape_comm))
            taches.append(dict(
                type=TypeTache.communication,
                titre=f"Communication — {etape_comm.titre}",
                duree_min=duree, ref_id=etape_comm.id,
            ))
            reste -= duree

    # --- P4. Le dimanche : bilan de la semaine ---
    if jour.weekday() == 6:
        taches.append(dict(
            type=TypeTache.bilan,
            titre="Bilan de la semaine (écran Dimanche soir)",
            duree_min=BILAN_MIN, ref_id=None,
        ))

    _persister(session, plan, taches)
    return plan


def _persister(session: Session, plan: PlanJour, taches: list[dict]) -> None:
    """Enregistre les tâches du plan avec leur ordre de priorité."""
    for ordre, t in enumerate(taches, start=1):
        session.add(TachePlan(plan_id=plan.id, ordre=ordre, **t))
    session.commit()


# --------------------------------------------------------------------------- #
# CLÔTURE DU SOIR — la validation qui prépare le lendemain.
# --------------------------------------------------------------------------- #
def cloturer_plan(
    session: Session,
    plan: PlanJour,
    validations: list[dict],
) -> PlanJour:
    """
    Enregistre la validation du soir et applique ses effets :

    - routine « fait »            -> coche du jour (RoutineCheck) -> streak ;
    - étape / communication       -> minutes accumulées sur l'étape + SessionTravail
                                     (donc heatmap et heures des blocs à jour) ;
                                     étape terminée quand son budget est atteint ;
    - test de vérité « fait »     -> marqué réussi (l'échec, lui, se déclare dans
                                     l'écran Tests, car il reprogramme une reprise) ;
    - calcule le taux de suivi et marque le plan clôturé.

    `validations` : liste de dicts {tache_id, statut, minutes_reelles, note}.
    Les tâches absentes de la liste restent « à faire » (comptées 0).
    Le report au lendemain est implicite : le moteur régénère à partir de l'état.
    """
    if plan.cloture:
        raise ValueError("Ce plan est déjà clôturé.")

    par_id = {v["tache_id"]: v for v in validations}
    total_prevu = 0
    total_credite = 0

    for tache in taches_du_plan(session, plan.id):
        if tache.type == TypeTache.info:
            continue  # une info n'est pas une tâche à valider
        total_prevu += tache.duree_min

        v = par_id.get(tache.id)
        if v is None:
            continue  # non validée = restée « à faire », créditée 0

        statut = StatutValidation(v["statut"])
        minutes = int(v.get("minutes_reelles") or 0)
        # Confort : « fait » sans minutes saisies = on crédite la durée prévue.
        if statut == StatutValidation.fait and minutes == 0:
            minutes = tache.duree_min

        tache.statut_validation = statut
        tache.minutes_reelles = minutes
        tache.note = v.get("note", "") or ""
        session.add(tache)

        # --- Effets selon le type de tâche ---
        if tache.type == TypeTache.routine and statut == StatutValidation.fait:
            _cocher_routine(session, tache.ref_id, plan.date)

        elif tache.type in (TypeTache.etape, TypeTache.communication) and tache.ref_id:
            etape = session.get(Etape, tache.ref_id)
            if etape is not None and minutes > 0:
                etape.minutes_faites += minutes
                # L'étape est terminée si son budget est atteint. « fait » sur la
                # tâche du jour ne suffit pas : la tâche n'était qu'un morceau.
                if minutes_restantes(etape) == 0:
                    etape.statut = StatutEtape.terminee
                else:
                    etape.statut = StatutEtape.en_cours
                session.add(etape)
                # Trace horaire : alimente la heatmap, les stats et le signal trop lent.
                session.add(SessionTravail(
                    bloc_id=etape.bloc_id, date=plan.date,
                    duree_h=round(minutes / 60, 2),
                    note_production=tache.note,
                ))

        elif tache.type == TypeTache.test and statut == StatutValidation.fait and tache.ref_id:
            test = session.get(TestVerite, tache.ref_id)
            if test is not None and test.statut == StatutTest.en_attente:
                rules.marquer_test(session, test, reussi=True, aujourd_hui=plan.date)

        # Le crédit pour le taux de suivi est plafonné à la durée prévue :
        # faire 2 h au lieu de 50 min ne donne pas un suivi > 100 %.
        total_credite += min(minutes, tache.duree_min)

    plan.taux_suivi = round(total_credite / total_prevu, 2) if total_prevu > 0 else None
    plan.cloture = True
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _cocher_routine(session: Session, routine_id: Optional[int], jour: date) -> None:
    """Crée la coche du jour pour une routine (sans doublon)."""
    if routine_id is None:
        return
    existe = session.exec(
        select(RoutineCheck).where(
            RoutineCheck.routine_id == routine_id,
            RoutineCheck.date == jour,
        )
    ).first()
    if existe is None:
        session.add(RoutineCheck(routine_id=routine_id, date=jour))
        session.commit()

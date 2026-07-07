"""
Tests du MOTEUR DE PLANIFICATION (services/planner.py).

On vérifie les comportements qui SONT le produit :
- l'ordre de priorité strict (routines -> tests échus -> étape du dominant) ;
- le découpage de l'étape à la taille du créneau restant ;
- le mode Examens (katas 15 min et rien d'autre) ;
- le bilan ajouté le dimanche ;
- le signalement quand il n'y a pas de bloc dominant ;
- la surcharge « aujourd'hui j'ai X minutes » ;
- la clôture du soir : accumulation des minutes, passage à l'étape suivante,
  coche de routine (streak), taux de suivi, sessions loguées ;
- le report implicite : le lendemain reprend la durée restante ;
- la règle Communication à la livraison d'un bloc.
"""

from datetime import date, timedelta

from sqlmodel import Session, select

from app.models import (
    Bloc, StatutBloc,
    Etape, StatutEtape,
    RoutineCheck,
    TestVerite, TypeTest, StatutTest,
    SessionTravail,
    Parametres,
    TypeJour, TypeTache, StatutValidation,
)
from app.services import planner, rules

# Dates fixes pour des tests déterministes (vérifiées par assertions ci-dessous).
MERCREDI = date(2026, 7, 8)
SAMEDI = date(2026, 7, 11)
DIMANCHE = date(2026, 7, 12)

assert MERCREDI.weekday() == 2
assert SAMEDI.weekday() == 5
assert DIMANCHE.weekday() == 6


# --------------------------------------------------------------------------- #
# Aides.
# --------------------------------------------------------------------------- #
def _demarrer_premier_bloc(session: Session) -> Bloc:
    bloc = session.exec(
        select(Bloc).where(Bloc.statut == StatutBloc.en_file).order_by(Bloc.ordre)
    ).first()
    return rules.demarrer_bloc(session, bloc)


def _taches(session: Session, plan) -> list:
    return planner.taches_du_plan(session, plan.id)


def _premiere_etape(session: Session, bloc: Bloc) -> Etape:
    return session.exec(
        select(Etape).where(Etape.bloc_id == bloc.id).order_by(Etape.ordre)
    ).first()


# --------------------------------------------------------------------------- #
# Composition du plan : priorités et découpage.
# --------------------------------------------------------------------------- #
def test_jour_de_semaine_routines_puis_etape(session: Session):
    bloc = _demarrer_premier_bloc(session)
    plan = planner.generer_plan(session, jour=MERCREDI)

    assert plan.type_jour == TypeJour.semaine
    assert plan.minutes_disponibles == 90  # défaut semaine

    taches = _taches(session, plan)
    types = [t.type for t in taches]
    # P1 : les deux routines d'abord, puis l'étape du dominant.
    assert types[:2] == [TypeTache.routine, TypeTache.routine]
    assert TypeTache.etape in types

    etape_tache = next(t for t in taches if t.type == TypeTache.etape)
    # 90 - 20 (katas) - 20 (sql) = 50 min pour la progression.
    assert etape_tache.duree_min == 50
    assert bloc.nom in etape_tache.titre


def test_tests_echus_avant_progression(session: Session):
    _demarrer_premier_bloc(session)
    # Un test de vérité échu (échéance dépassée, toujours en attente).
    session.add(TestVerite(
        bloc_id=1, type=TypeTest.oral_3min,
        date_echeance=MERCREDI - timedelta(days=1), origine="livraison",
    ))
    session.commit()

    plan = planner.generer_plan(session, jour=MERCREDI)
    taches = _taches(session, plan)
    types = [t.type for t in taches]

    # Ordre strict : routines, puis test, puis étape.
    assert types.index(TypeTache.test) > types.index(TypeTache.routine)
    assert types.index(TypeTache.test) < types.index(TypeTache.etape)

    test_tache = next(t for t in taches if t.type == TypeTache.test)
    assert test_tache.duree_min == 30
    # Le test consomme 30 min : il reste 90 - 40 - 30 = 20 min de progression.
    etape_tache = next(t for t in taches if t.type == TypeTache.etape)
    assert etape_tache.duree_min == 20


def test_mode_examens_katas_seulement(session: Session):
    _demarrer_premier_bloc(session)
    params = session.exec(select(Parametres)).first()
    params.mode_examens = True
    session.add(params)
    session.commit()

    plan = planner.generer_plan(session, jour=MERCREDI)
    taches = _taches(session, plan)

    assert plan.type_jour == TypeJour.examens
    # Katas 15 min et RIEN d'autre, même avec un bloc dominant actif.
    assert len(taches) == 1
    assert taches[0].type == TypeTache.routine
    assert taches[0].duree_min == 15


def test_dimanche_ajoute_le_bilan_et_budget_weekend(session: Session):
    _demarrer_premier_bloc(session)
    plan = planner.generer_plan(session, jour=DIMANCHE)

    assert plan.type_jour == TypeJour.weekend
    assert plan.minutes_disponibles == 180  # défaut week-end

    taches = _taches(session, plan)
    bilan = [t for t in taches if t.type == TypeTache.bilan]
    assert len(bilan) == 1
    assert bilan[0].duree_min == 20
    # Le bilan arrive en dernier (P4).
    assert taches[-1].type == TypeTache.bilan


def test_sans_bloc_dominant_le_plan_le_signale(session: Session):
    plan = planner.generer_plan(session, jour=MERCREDI)
    taches = _taches(session, plan)

    assert all(t.type != TypeTache.etape for t in taches)
    infos = [t for t in taches if t.type == TypeTache.info]
    assert len(infos) == 1
    assert "Blocs" in infos[0].titre


def test_override_minutes_redimensionne_le_plan(session: Session):
    _demarrer_premier_bloc(session)

    # « Aujourd'hui j'ai 45 minutes » : les routines restent (non négociables),
    # mais il ne reste que 5 min < 15 -> pas de tâche de progression.
    plan = planner.generer_plan(session, jour=MERCREDI, minutes_override=45)
    taches = _taches(session, plan)
    assert plan.minutes_disponibles == 45
    assert all(t.type != TypeTache.etape for t in taches)

    # « J'ai 100 minutes » : 100 - 40 = 60 min de progression.
    plan = planner.generer_plan(session, jour=MERCREDI, minutes_override=100)
    etape_tache = next(t for t in _taches(session, plan) if t.type == TypeTache.etape)
    assert etape_tache.duree_min == 60


def test_regeneration_remplace_le_plan_non_cloture(session: Session):
    _demarrer_premier_bloc(session)
    plan1 = planner.generer_plan(session, jour=MERCREDI)
    plan2 = planner.generer_plan(session, jour=MERCREDI, minutes_override=120)

    # Un seul plan pour la date, avec le nouveau budget.
    assert planner.obtenir_plan(session, MERCREDI).id == plan2.id
    assert plan2.minutes_disponibles == 120


# --------------------------------------------------------------------------- #
# Clôture du soir : accumulation, report, avancement d'étape.
# --------------------------------------------------------------------------- #
def test_cloture_accumule_les_minutes_et_reporte_le_restant(session: Session):
    bloc = _demarrer_premier_bloc(session)
    etape = _premiere_etape(session, bloc)
    # On réduit l'étape à 1 h pour un scénario court : 60 minutes de budget.
    etape.duree_estimee_h = 1
    session.add(etape)
    session.commit()

    plan = planner.generer_plan(session, jour=MERCREDI)
    tache_etape = next(t for t in _taches(session, plan) if t.type == TypeTache.etape)
    assert tache_etape.duree_min == 50  # min(50 de créneau, 60 restantes)

    # Le soir : 30 minutes réellement faites (partiel).
    planner.cloturer_plan(session, plan, [
        {"tache_id": tache_etape.id, "statut": "partiel", "minutes_reelles": 30, "note": "avancé"},
    ])
    session.refresh(etape)
    assert etape.minutes_faites == 30
    assert etape.statut == StatutEtape.en_cours

    # Une session de travail a été loguée (heatmap, heures du bloc).
    sessions = session.exec(select(SessionTravail).where(SessionTravail.bloc_id == bloc.id)).all()
    assert len(sessions) == 1
    assert sessions[0].duree_h == 0.5

    # Le LENDEMAIN : le moteur reprend l'étape avec sa durée restante (60-30=30),
    # inférieure au créneau de 50 min -> tâche de 30 min. C'est le report implicite.
    plan2 = planner.generer_plan(session, jour=MERCREDI + timedelta(days=1))
    tache2 = next(t for t in _taches(session, plan2) if t.type == TypeTache.etape)
    assert tache2.ref_id == etape.id
    assert tache2.duree_min == 30


def test_etape_terminee_le_moteur_passe_a_la_suivante(session: Session):
    bloc = _demarrer_premier_bloc(session)
    etapes = session.exec(
        select(Etape).where(Etape.bloc_id == bloc.id).order_by(Etape.ordre)
    ).all()
    premiere, deuxieme = etapes[0], etapes[1]
    premiere.duree_estimee_h = 0.5  # 30 minutes pour terminer vite
    session.add(premiere)
    session.commit()

    plan = planner.generer_plan(session, jour=MERCREDI)
    tache = next(t for t in _taches(session, plan) if t.type == TypeTache.etape)
    assert tache.ref_id == premiere.id
    assert tache.duree_min == 30

    # Le soir : les 30 minutes sont faites -> le budget de l'étape est atteint.
    planner.cloturer_plan(session, plan, [
        {"tache_id": tache.id, "statut": "fait", "minutes_reelles": 30},
    ])
    session.refresh(premiere)
    assert premiere.statut == StatutEtape.terminee

    # Le lendemain, le moteur propose la DEUXIÈME étape.
    plan2 = planner.generer_plan(session, jour=MERCREDI + timedelta(days=1))
    tache2 = next(t for t in _taches(session, plan2) if t.type == TypeTache.etape)
    assert tache2.ref_id == deuxieme.id


def test_cloture_routine_cree_la_coche_et_calcule_le_taux(session: Session):
    _demarrer_premier_bloc(session)
    plan = planner.generer_plan(session, jour=MERCREDI)
    taches = _taches(session, plan)
    katas, sql = taches[0], taches[1]
    etape_tache = next(t for t in taches if t.type == TypeTache.etape)

    planner.cloturer_plan(session, plan, [
        {"tache_id": katas.id, "statut": "fait"},                     # 20/20 (minutes déduites)
        {"tache_id": sql.id, "statut": "non_fait"},                   # 0/20
        {"tache_id": etape_tache.id, "statut": "partiel", "minutes_reelles": 25},  # 25/50
    ])
    session.refresh(plan)

    # Coche de routine créée pour les katas (base du streak), pas pour le SQL.
    checks = session.exec(select(RoutineCheck).where(RoutineCheck.date == MERCREDI)).all()
    assert len(checks) == 1
    assert checks[0].routine_id == katas.ref_id

    # Taux de suivi : (20 + 0 + 25) / (20 + 20 + 50) = 0,5.
    assert plan.cloture is True
    assert plan.taux_suivi == 0.5

    # Un plan clôturé n'est pas régénéré : generer_plan le renvoie tel quel.
    plan_bis = planner.generer_plan(session, jour=MERCREDI, minutes_override=300)
    assert plan_bis.id == plan.id
    assert plan_bis.minutes_disponibles == 90


def test_test_de_verite_fait_est_marque_reussi(session: Session):
    _demarrer_premier_bloc(session)
    test = TestVerite(
        bloc_id=1, type=TypeTest.oral_3min,
        date_echeance=MERCREDI - timedelta(days=1), origine="livraison",
    )
    session.add(test)
    session.commit()

    plan = planner.generer_plan(session, jour=MERCREDI)
    tache_test = next(t for t in _taches(session, plan) if t.type == TypeTache.test)

    planner.cloturer_plan(session, plan, [
        {"tache_id": tache_test.id, "statut": "fait"},
    ])
    session.refresh(test)
    assert test.statut == StatutTest.reussi


# --------------------------------------------------------------------------- #
# Règle Communication : tâches créées à la livraison, reprises par le moteur.
# --------------------------------------------------------------------------- #
def test_livraison_cree_les_taches_communication(session: Session):
    comm = session.exec(select(Bloc).where(Bloc.nom == "Communication")).first()

    bloc1 = session.get(Bloc, 1)
    rules.livrer_bloc(session, bloc1, aujourd_hui=MERCREDI)
    etapes = session.exec(select(Etape).where(Etape.bloc_id == comm.id)).all()
    # 1er bloc livré : une tâche README/présentation.
    assert len(etapes) == 1
    assert "README" in etapes[0].titre

    bloc2 = session.get(Bloc, 2)
    rules.livrer_bloc(session, bloc2, aujourd_hui=MERCREDI)
    etapes = session.exec(select(Etape).where(Etape.bloc_id == comm.id)).all()
    # 2e bloc livré : un README de plus + l'article de blog (tous les 2 blocs).
    assert len(etapes) == 3
    assert any("Article de blog" in e.titre for e in etapes)


def test_communication_entre_dans_le_plan_si_temps_restant(session: Session):
    # Un bloc livré crée une tâche Communication ; sans bloc dominant, le plan
    # du week-end (180 min) a la place de la proposer.
    bloc1 = session.get(Bloc, 1)
    rules.demarrer_bloc(session, bloc1)
    rules.livrer_bloc(session, bloc1, aujourd_hui=SAMEDI - timedelta(days=10))
    # (les tests J+2/J+7 issus de la livraison sont réussis pour dégager le plan)
    for t in planner.tests_echus(session, SAMEDI):
        rules.marquer_test(session, t, reussi=True, aujourd_hui=SAMEDI)

    plan = planner.generer_plan(session, jour=SAMEDI)
    taches = _taches(session, plan)
    comm_taches = [t for t in taches if t.type == TypeTache.communication]
    assert len(comm_taches) == 1
    assert "README" in comm_taches[0].titre

"""
routers/coach.py — Endpoints de la couche coach LLM (optionnelle).

- GET  /coach/statut  : la clé Mistral est-elle configurée ? (écran Paramètres)
- GET  /coach/message : le message de coaching du matin (null si pas de clé) ;
- POST /coach/ajuster : « ajuster ma journée » en langage naturel -> le LLM (ou
  un repli regex) traduit en minutes, puis LE MOTEUR recalcule le plan.

Rappel du contrat : le LLM ne réordonne jamais les priorités. Il ne produit
qu'un texte de motivation ou un budget de minutes.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from ..database import get_session
from ..models import Routine, PlanJour, TypeTache, CleRoutine, ExerciceJour
from ..schemas import AjusterRequete, PlanLu, ExerciceLu, EvaluationRequete, EvaluationLue
from ..services import planner, coach, rules
from ..curriculum import KATAS_RESSOURCES, KATAS_COMPETENCE
from .plan import _plan_lu, _ressources_par_noms

router = APIRouter(prefix="/coach", tags=["coach"])


@router.get("/statut")
def statut():
    """Indique si la couche coach est active (clé MISTRAL_API_KEY présente)."""
    return {"actif": coach.cle_presente()}


@router.get("/message")
def message(session: Session = Depends(get_session)):
    """
    Le message de coaching du matin. Construit le contexte (plan du jour,
    streaks, dernier taux de suivi) et le confie au LLM. Sans clé : {actif: false}.
    """
    if not coach.cle_presente():
        return {"actif": False, "message": None}

    # Le plan du jour (généré si besoin) : le coach commente le plan réel.
    plan = planner.obtenir_plan(session, date.today())
    if plan is None:
        plan = planner.generer_plan(session, jour=date.today())
    taches = planner.taches_du_plan(session, plan.id)

    routines = session.exec(select(Routine)).all()
    streaks = {
        r.nom: rules.streak_routine(session, r) for r in routines
    }
    dominant = rules.bloc_en_cours(session)
    dernier_cloture = session.exec(
        select(PlanJour)
        .where(PlanJour.cloture == True, PlanJour.date < date.today())  # noqa: E712
        .order_by(PlanJour.date.desc())
    ).first()

    contexte = {
        "date": date.today().isoformat(),
        "type de jour": plan.type_jour.value,
        "budget minutes": plan.minutes_disponibles,
        "plan du jour": " | ".join(
            f"{t.titre} ({t.duree_min} min)" for t in taches if t.type != TypeTache.info
        ),
        "bloc dominant": dominant.nom if dominant else "aucun",
        "streaks": ", ".join(f"{nom} : {s} jours" for nom, s in streaks.items()),
        "taux de suivi de la dernière journée clôturée":
            dernier_cloture.taux_suivi if dernier_cloture else "aucune donnée",
    }
    texte = coach.generer_message_coach(contexte)
    return {"actif": True, "message": texte}


@router.post("/ajuster", response_model=PlanLu)
def ajuster(data: AjusterRequete, session: Session = Depends(get_session)):
    """
    « Aujourd'hui je n'ai que 45 minutes », « je suis fatigué »... -> minutes,
    puis régénération du plan PAR LE MOTEUR avec ce nouveau budget.
    """
    existant = planner.obtenir_plan(session, date.today())
    if existant is not None and existant.cloture:
        raise HTTPException(status.HTTP_409_CONFLICT, "La journée est déjà clôturée.")

    budget_defaut = existant.minutes_disponibles if existant else 90
    minutes = coach.extraire_minutes(data.texte, budget_defaut)
    if minutes is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Impossible de déterminer un budget : précisez un nombre de minutes "
            "(exemple : « j'ai 45 minutes »).",
        )

    plan = planner.generer_plan(session, jour=date.today(), minutes_override=minutes)
    return _plan_lu(session, plan)


@router.get("/exercice/{cle}", response_model=ExerciceLu)
def exercice(
    cle: CleRoutine,
    generer: bool = True,
    nouveau: bool = False,
    session: Session = Depends(get_session),
):
    """
    L'exercice de kata du jour pour une routine (`katas` = Python, `sql`).

    L'exercice est FIXÉ pour la journée : une fois généré, il est stocké et
    renvoyé à l'identique (il ne change plus au changement d'onglet ni au
    redémarrage du serveur). Paramètres :

    - `generer=false` : ne rien créer, renvoyer seulement l'exercice déjà fixé
      (existe=false s'il n'y en a pas encore) — utilisé au chargement de l'écran ;
    - `nouveau=true`  : forcer un nouvel exercice qui remplace celui du jour.
    """
    competence = KATAS_COMPETENCE.get(cle.value, cle.value)
    noms_plateformes = KATAS_RESSOURCES.get(cle.value, [])
    plateformes = _ressources_par_noms(session, noms_plateformes)

    existant = session.exec(
        select(ExerciceJour).where(
            ExerciceJour.date == date.today(),
            ExerciceJour.cle == cle.value,
        )
    ).first()

    # On réutilise l'exercice du jour, sauf demande explicite d'en générer un nouveau.
    if existant is not None and not nouveau:
        return ExerciceLu(
            competence=existant.competence, actif=existant.genere_par_ia,
            exercice=existant.exercice, existe=True, plateformes=plateformes,
        )

    # Pas encore d'exercice et on ne veut pas en créer (chargement d'écran) :
    # on signale simplement l'absence.
    if existant is None and not generer:
        return ExerciceLu(
            competence=competence, actif=False, exercice="",
            existe=False, plateformes=plateformes,
        )

    # Génération (première fois du jour, ou remplacement si nouveau=true).
    resultat = coach.generer_exercice(competence, noms_plateformes)
    if existant is None:
        existant = ExerciceJour(date=date.today(), cle=cle.value)
    existant.competence = competence
    existant.exercice = resultat["exercice"]
    existant.genere_par_ia = resultat["actif"]
    session.add(existant)
    session.commit()

    return ExerciceLu(
        competence=competence, actif=resultat["actif"],
        exercice=resultat["exercice"], existe=True, plateformes=plateformes,
    )


@router.post("/exercice/evaluer", response_model=EvaluationLue)
def evaluer(data: EvaluationRequete):
    """
    Corrige la réponse de l'utilisateur à un exercice : verdict + pistes
    d'amélioration. Le client renvoie l'énoncé (l'app est sans état). Sans clé
    Mistral : repli honnête orientant vers l'auto-vérification.
    """
    if not data.reponse.strip():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Réponse vide : colle ton code ou ta réponse avant de soumettre.",
        )
    resultat = coach.evaluer_reponse(data.competence, data.exercice, data.reponse)
    return EvaluationLue(actif=resultat["actif"], retour=resultat["retour"])

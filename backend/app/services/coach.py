"""
services/coach.py — La couche coach LLM, STRICTEMENT OPTIONNELLE.

Contrat non négociable de l'architecture :
- le LLM ne décide JAMAIS des priorités ni du contenu du plan (c'est le rôle
  exclusif du moteur services/planner.py) ;
- il ne fait que (1) reformuler le plan en court message de coaching et
  (2) traduire une phrase libre (« je n'ai que 45 minutes ») en un budget de
  minutes, que le MOTEUR utilise ensuite pour recalculer ;
- si la variable d'environnement MISTRAL_API_KEY est absente, l'application
  fonctionne intégralement : message absent, et extraction des minutes par
  un repli déterministe (expression régulière).

On utilise httpx (déjà dans requirements.txt) pour l'appel HTTP, avec un
timeout court : un coach lent ne doit jamais bloquer l'écran du matin.
"""

import os
import re
from typing import Optional

import httpx

URL_MISTRAL = "https://api.mistral.ai/v1/chat/completions"
MODELE = "mistral-small-latest"
TIMEOUT_S = 15


def cle_presente() -> bool:
    """La couche coach est active si la clé API existe dans l'environnement."""
    return bool(os.environ.get("MISTRAL_API_KEY"))


def _appeler_mistral(messages: list[dict], temperature: float = 0.4) -> Optional[str]:
    """
    Appel brut à l'API Mistral. Renvoie le texte de la réponse, ou None en cas
    d'absence de clé ou d'erreur (réseau, quota...) : le coach échoue en silence,
    jamais l'application.
    """
    cle = os.environ.get("MISTRAL_API_KEY")
    if not cle:
        return None
    try:
        reponse = httpx.post(
            URL_MISTRAL,
            headers={"Authorization": f"Bearer {cle}"},
            json={"model": MODELE, "messages": messages, "temperature": temperature},
            timeout=TIMEOUT_S,
        )
        reponse.raise_for_status()
        return reponse.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# 1) Le message de coaching du matin.
# --------------------------------------------------------------------------- #
def generer_message_coach(contexte: dict) -> Optional[str]:
    """
    Reformule le plan du jour en 3-4 phrases de coaching en français.

    `contexte` est un dictionnaire préparé par le router (plan du jour, streaks,
    dernier taux de suivi, bloc dominant...). Renvoie None si pas de clé/erreur.
    """
    if not cle_presente():
        return None

    lignes = [f"- {cle} : {valeur}" for cle, valeur in contexte.items()]
    messages = [
        {
            "role": "system",
            "content": (
                "Tu es le coach d'un étudiant qui suit un plan d'apprentissage "
                "Data Science / AI Engineering très structuré. Rédige un court "
                "message de coaching en français (3 à 4 phrases maximum), ton "
                "encourageant mais sobre, sans emojis excessifs. Tu ne modifies "
                "JAMAIS le plan : tu le reformules et tu motives. Appuie-toi sur "
                "les streaks et le suivi récent."
            ),
        },
        {
            "role": "user",
            "content": "Voici l'état du jour :\n" + "\n".join(lignes),
        },
    ]
    return _appeler_mistral(messages)


# --------------------------------------------------------------------------- #
# 2) « Ajuster ma journée » : phrase libre -> budget de minutes.
# --------------------------------------------------------------------------- #
def extraire_minutes(texte: str, budget_defaut: int) -> Optional[int]:
    """
    Traduit une phrase libre en nombre de minutes disponibles.

    1. Si la clé LLM est présente : on demande à Mistral UN nombre entier de
       minutes (rien d'autre). Le LLM ne renvoie qu'un budget : c'est ensuite le
       moteur qui recompose le plan.
    2. Sinon (ou si l'appel échoue) : repli déterministe par expression
       régulière (« 45 minutes », « 1h30 », « 2 h »...).

    Renvoie None si aucun nombre n'a pu être déterminé : l'API répondra alors
    en demandant un nombre explicite.
    """
    if cle_presente():
        messages = [
            {
                "role": "system",
                "content": (
                    "L'utilisateur décrit son temps ou son énergie disponible "
                    "aujourd'hui pour étudier. Son budget habituel est de "
                    f"{budget_defaut} minutes. Réponds UNIQUEMENT par un nombre "
                    "entier de minutes (exemple : 45). S'il dit être fatigué sans "
                    "donner de chiffre, propose environ la moitié du budget "
                    "habituel. Aucun autre texte que le nombre."
                ),
            },
            {"role": "user", "content": texte},
        ]
        reponse = _appeler_mistral(messages, temperature=0.0)
        if reponse is not None:
            nombre = re.search(r"\d+", reponse)
            if nombre:
                return int(nombre.group(0))

    return _extraire_minutes_regex(texte)


# --------------------------------------------------------------------------- #
# 3) Générer un exercice de kata du jour (Python / SQL).
# --------------------------------------------------------------------------- #
def generer_exercice(competence: str, plateformes: list[str]) -> dict:
    """
    Propose un exercice concret du jour pour une routine (katas).

    Avec la clé : Mistral rédige un énoncé auto-suffisant (à faire en ~20 min),
    sans donner la solution. Sans clé (ou en cas d'erreur) : repli déterministe
    qui renvoie vers les plateformes d'entraînement.

    Renvoie toujours {actif: bool, exercice: str} : l'appelant n'a jamais à gérer
    d'erreur, le champ `exercice` est toujours exploitable.
    """
    if cle_presente():
        messages = [
            {
                "role": "system",
                "content": (
                    "Tu es un coach qui propose UN exercice de kata quotidien pour "
                    f"un étudiant travaillant la compétence : {competence}. "
                    "Donne un énoncé clair et auto-suffisant, réalisable en 20 "
                    "minutes, avec un exemple d'entrée/sortie si pertinent. "
                    "NE DONNE PAS la solution. Réponds en français, format court "
                    "(un titre, l'énoncé, un critère de réussite). Pas d'emojis."
                ),
            },
            {"role": "user", "content": "Propose l'exercice du jour."},
        ]
        reponse = _appeler_mistral(messages, temperature=0.7)
        if reponse is not None:
            return {"actif": True, "exercice": reponse}

    # Repli déterministe : on oriente vers les plateformes.
    liste = ", ".join(plateformes) if plateformes else "une plateforme de katas"
    return {
        "actif": False,
        "exercice": (
            f"Coach IA inactif (aucune clé Mistral). Pour t'entraîner sur "
            f"« {competence} », prends un exercice non résolu sur : {liste}. "
            "Vise un kata réalisable en 20 minutes."
        ),
    }


# --------------------------------------------------------------------------- #
# 4) Évaluer la réponse de l'utilisateur à un exercice.
# --------------------------------------------------------------------------- #
def evaluer_reponse(competence: str, exercice: str, reponse: str) -> dict:
    """
    Corrige la réponse de l'utilisateur à un kata et propose des améliorations.

    Avec la clé : Mistral dit si c'est juste, pointe les bugs/cas limites et donne
    des pistes concrètes (lisibilité, complexité, style), SANS réécrire tout le
    code à la place de l'étudiant. Sans clé : repli honnête (pas d'évaluation
    possible, on oriente vers l'auto-vérification).

    Renvoie {actif: bool, retour: str} : `retour` est toujours exploitable.
    """
    if cle_presente():
        messages = [
            {
                "role": "system",
                "content": (
                    "Tu es un mentor de code exigeant mais bienveillant, spécialité "
                    f"{competence}. On te donne un ÉNONCÉ d'exercice et la RÉPONSE "
                    "d'un étudiant. Rends une correction en français, structurée "
                    "ainsi : 1) Verdict clair (Correct / Incorrect / Partiel) ; "
                    "2) Bugs ou cas limites manqués, s'il y en a ; 3) Pistes "
                    "d'amélioration concrètes (lisibilité, complexité, style, "
                    "nommage). Sois précis et cite les lignes concernées. NE "
                    "RÉÉCRIS PAS l'intégralité du code à sa place : guide-le. Pas "
                    "d'emojis superflus."
                ),
            },
            {
                "role": "user",
                "content": f"ÉNONCÉ :\n{exercice}\n\nMA RÉPONSE :\n{reponse}",
            },
        ]
        retour = _appeler_mistral(messages, temperature=0.3)
        if retour is not None:
            return {"actif": True, "retour": retour}

    return {
        "actif": False,
        "retour": (
            "Coach IA inactif (aucune clé Mistral) : je ne peux pas évaluer ta "
            "réponse automatiquement. Vérifie-la en soumettant ton code sur la "
            "plateforme d'origine (elle exécute des tests), ou relis-le en "
            "cherchant les cas limites (entrées vides, valeurs négatives, doublons)."
        ),
    }


def _extraire_minutes_regex(texte: str) -> Optional[int]:
    """
    Repli déterministe : cherche une durée dans la phrase, dans cet ordre :
    « 1h30 » / « 2 h » -> heures (+ minutes), « 45 min(utes) », puis un nombre nu.
    """
    t = texte.lower().replace(",", ".")

    # « 1h30 », « 2 h », « 1 heure 15 »
    m = re.search(r"(\d+(?:\.\d+)?)\s*h(?:eures?)?\s*(\d{1,2})?", t)
    if m:
        heures = float(m.group(1))
        minutes = int(m.group(2) or 0)
        return int(round(heures * 60 + minutes))

    # « 45 min », « 30 minutes »
    m = re.search(r"(\d+)\s*min(?:utes?)?", t)
    if m:
        return int(m.group(1))

    # Un nombre nu (« j'ai 45 aujourd'hui ») : interprété en minutes.
    m = re.search(r"\b(\d{1,3})\b", t)
    if m:
        return int(m.group(1))

    return None

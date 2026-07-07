# 🚂 Mission Control

Application web de pilotage **quotidien** d'un plan d'apprentissage
**Data Science / AI Engineering**, en local sur votre machine.

## La boucle d'usage

1. **Le matin** : l'écran d'accueil présente le **plan du jour**, généré
   automatiquement, avec pour chaque tâche sa durée et **les ressources exactes
   à utiliser** (lien, chapitre, playlist).
2. **Vous travaillez** en suivant ce plan, sans réfléchir à « quoi faire ».
3. **Le soir** : vous validez chaque tâche (fait / partiel / non fait, minutes
   réelles, note) et vous **clôturez la journée**.
4. **Le lendemain matin** : le moteur a intégré vos validations (le non-fini est
   reporté ou redimensionné) et présente le nouveau plan. Ainsi de suite jusqu'à
   l'objectif à 12 mois.

**Architecture clé** : le plan est calculé par un **moteur de règles
déterministe** (`services/planner.py`), jamais par un LLM. La couche coach
(Mistral, optionnelle) ne fait que reformuler le plan en message de motivation
et traduire « je n'ai que 45 minutes » en budget — elle ne décide **jamais**
des priorités.

Backend **FastAPI + SQLite (SQLModel)** · Frontend **React (Vite)** · Interface en français.

---

## Lancement rapide

### Mode développement (2 terminaux)

**Terminal 1 — backend :**

```bash
# le venv .venv existe déjà à la racine ; sinon :
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows  (source .venv/bin/activate ailleurs)
pip install -r backend/requirements.txt

cd backend
uvicorn app.main:app --reload
```

- API + documentation interactive : **http://localhost:8000/docs**
- La base (`backend/mission_control.db`), le curriculum (66 étapes) et la
  bibliothèque (60 ressources) sont créés automatiquement au premier démarrage.

**Terminal 2 — frontend :**

```bash
cd frontend
npm install     # une seule fois
npm run dev
```

Interface : **http://localhost:5173**

### Mode Docker (tout-en-un)

```bash
docker compose up --build
```

Application complète sur **http://localhost:8000** (base conservée dans le
volume `mc_data`).

### Activer le coach IA (optionnel)

Copiez le gabarit et renseignez votre clé :

```bash
cp .env.example .env
# puis éditez .env :  MISTRAL_API_KEY=sk-...
```

Le fichier `.env` (à la racine du projet) est **chargé automatiquement** au
démarrage du backend et **ignoré par git** (jamais commité). Seul `.env.example`,
vide, est versionné. Obtenez une clé sur https://console.mistral.ai/.

Avec une clé, trois fonctions IA s'activent (toujours **optionnelles**, jamais
dans la décision du plan) :

- **Un mot du coach** — un court message de motivation, chargé **à la demande**
  (bouton), pour ne pas dépenser de tokens à chaque écran ;
- **Exercice du jour** — sur chaque routine (katas Python / SQL), l'IA génère un
  kata concret ; il est **fixé pour la journée** (stocké en base, identique après
  un changement d'onglet ou un redémarrage) ;
- **Correction** — collez votre réponse, l'IA rend un verdict + des pistes
  d'amélioration (sans réécrire le code à votre place).

Sans clé, l'application fonctionne intégralement — les fonctions dégradent
proprement : l'ajustement « j'ai 45 minutes » marche par analyse de texte, et
« Exercice du jour » renvoie vers les plateformes d'entraînement.

Avec Docker, `docker compose` lit aussi ce `.env` automatiquement.

---

## Tests

```bash
cd backend
pytest -q        # 44 tests
```

Couverts : le **moteur de planification** (priorités, report des tâches,
avancement des étapes, mode Examens, clôture et taux de suivi), la règle de la
série, la création automatique des tests J+2/J+7, le calcul de streak, le
signal de dépassement, et l'API (codes de statut, ressources attachées aux
tâches, repli sans LLM).

---

## Comprendre l'architecture

> Pour un débutant en backend : chaque couche a **un seul rôle** et ne connaît
> que la couche du dessous. C'est ce qui rend le code lisible et testable.

```
   Navigateur (React)
        │  « donne-moi mon plan du jour »   (requête HTTP)
        ▼
┌────────────────────────────────────────────────────────────────────┐
│ ROUTERS   (app/routers/)    → réceptionnent les requêtes HTTP      │
│ SCHEMAS   (app/schemas.py)  → vérifient ce qui entre / sort        │
│ SERVICES  (app/services/)   → LE CERVEAU : planner, rules, coach   │
│ MODELS    (app/models.py)   → la forme des données (tables)        │
│ DATABASE  (app/database.py) → le fichier SQLite                    │
└────────────────────────────────────────────────────────────────────┘
```

### Les couches du backend (`backend/app/`)

| Élément | Rôle |
|---|---|
| **`database.py`** | Ouvre SQLite, crée les tables, fournit une session par requête. |
| **`models.py`** | Ce qui est **stocké** : `Bloc`, `Etape` (curriculum), `Ressource` (bibliothèque), `PlanJour` + `TachePlan` (le plan et son historique), `TestVerite`, `RoutineCheck` (streaks), etc. |
| **`schemas.py`** | Ce que le client **peut envoyer** et ce que l'API **renvoie** (souvent enrichi : ressources attachées aux tâches, minutes restantes calculées…). |
| **`curriculum.py`** | Les données du programme : 66 étapes réparties sur les 16 blocs + 60 ressources. |
| **`seed.py`** | Insère tout cela au premier démarrage (idempotent : ne duplique jamais). |
| **`services/planner.py`** | **Le moteur de planification déterministe** (voir ci-dessous). |
| **`services/rules.py`** | Les règles héritées : règle de la série, tests J+2/J+7, streaks, signaux, règle Communication. |
| **`services/coach.py`** | La couche LLM optionnelle (Mistral) : message de coaching, extraction de minutes, génération d'un kata et correction d'une réponse — chacune avec un repli déterministe sans clé. |
| **`routers/`** | Un fichier par ressource REST (`/plan`, `/blocs`, `/ressources`…) : ils traduisent HTTP ↔ services, sans jamais recoder une règle. |
| **`main.py`** | Assemble tout et sert le frontend construit. |

### Le moteur de planification, en termes simples

Chaque matin (ou quand vous cliquez « régénérer »), le moteur :

1. regarde **quel jour** on est : semaine (90 min par défaut), week-end
   (180 min) ou mode Examens — et applique votre éventuel « aujourd'hui j'ai
   X minutes » ;
2. pose **d'abord les routines** : katas 20 min + SQL 20 min (en Examens :
   katas 15 min, et rien d'autre) ;
3. ajoute **les tests de vérité échus** (30 min chacun) — la consolidation
   passe avant la nouveauté ;
4. remplit **le temps restant avec la prochaine étape non terminée du bloc
   dominant**, découpée à la taille du créneau, ressources attachées ;
   puis une tâche Communication s'il reste de la place ;
5. le dimanche, ajoute « Bilan de la semaine (20 min) ».

**Le soir**, la clôture applique les effets : une routine « faite » coche le
streak ; les minutes d'une étape s'**accumulent** (quand le budget de l'étape
est atteint, le moteur passe à la suivante) et créent une session de travail
(heatmap, compteurs d'heures) ; un test « fait » est marqué réussi. Le **taux
de suivi** de la journée est enregistré.

**Le report ne nécessite aucune file d'attente** : le moteur recalcule chaque
jour à partir de l'état réel. Une tâche non faite hier réapparaît donc
mécaniquement aujourd'hui, et une tâche partielle réapparaît avec sa durée
restante. C'est la beauté d'un moteur *sans état caché* : tout est déductible
de la base.

### Le frontend (`frontend/src/`)

| Élément | Rôle |
|---|---|
| **`api.js`** | Parle à l'API et remonte les messages d'erreur métier. |
| **`App.jsx`** | En-tête « tableau des départs » (bloc dominant, streaks) + onglets. |
| **`onglets/PlanDuJour.jsx`** | L'écran du matin ET du soir : tâches ordonnées avec ressources cliquables, message du coach, « aujourd'hui j'ai X minutes », validation et clôture. |
| **`onglets/Blocs.jsx`** | Blocs + étapes du curriculum, démarrer/pause/livrer, carnet d'architecture. |
| **`onglets/Bibliotheque.jsx`** | La table des 60 ressources, filtrable, avec favoris. |
| **`onglets/Tests.jsx`** | Tests de vérité (réussi/échoué + historique). |
| **`onglets/Dimanche.jsx`** | La Ligne, bilan hebdomadaire, heatmap, graphiques, sessions corrigeables, taux de suivi. |
| **`onglets/Parametres.jsx`** | Temps par défaut, mode Examens, statut du coach, export/import, réinitialisation. |

---

## Les règles métier (le produit)

1. **Règle de la série** — un seul bloc dominant à la fois (verrouillé backend, HTTP 409).
2. **Routines et streaks** — katas + SQL quotidiens ; la journée en cours non cochée ne casse pas la série.
3. **Tests de vérité** — bloc livré → « explication orale 3 min » à J+2 et « reconstruction de mémoire » à J+7 ; échec → reprise à J+7 ; les tests échus entrent en **priorité 2** du plan du jour.
4. **Signal trop lent** — heures > 2× budget max sans livraison → alerte + remède.
5. **Bilan du dimanche** — formulaire + historique ; zéro heure deux semaines de suite → alerte.
6. **La Ligne** — frise ferroviaire 12 mois, 5 gares (M1, M3, M6, M9, M12), locomotive selon la date de départ.
7. **Mode Examens** — pause officielle enregistrée, plan réduit à « katas 15 min ».
8. **Règle Communication** — chaque bloc livré crée une tâche « README + présentation 5 min » ; tous les deux blocs, un « article de blog ».

## L'API en un coup d'œil

| Ressource | Points d'entrée principaux |
|---|---|
| `/plan` | `GET /aujourdhui`, `POST /generer`, `POST /cloturer`, `GET /historique` |
| `/coach` | `GET /statut`, `GET /message`, `POST /ajuster`, `GET /exercice/{cle}`, `POST /exercice/evaluer` |
| `/ressources` | `GET` (filtres), `POST`, `PATCH/{id}`, `DELETE/{id}` |
| `/blocs` | `GET`, `POST`, `PATCH/{id}`, `POST/{id}/demarrer`, `/pause`, `/livrer` |
| `/blocs/{id}/etapes`, `/etapes/{id}` | curriculum : lecture, ajout, clôture manuelle |
| `/tests`, `/routines`, `/sessions`, `/bilans` | héritées V2 |
| `/parametres` | `GET`, `PATCH`, `GET /export`, `POST /import`, `POST /reinitialiser` |
| `/ligne`, `/stats` | frise + heatmap/graphiques |

Documentation complète et testable sur **`/docs`**.

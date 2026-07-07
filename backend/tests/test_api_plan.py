"""
Tests d'API du palier 3 : /plan, /coach (repli sans clé), /ressources, /etapes.

Le moteur lui-même est testé en profondeur dans test_planner.py ; ici on vérifie
la traduction HTTP : codes de statut, formes de réponse, enrichissement des
tâches avec leurs ressources.
"""

import pytest


@pytest.fixture(autouse=True)
def sans_cle_mistral(monkeypatch):
    """Ces tests vérifient le comportement SANS couche LLM (repli déterministe)."""
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)


def test_aujourdhui_genere_le_plan(client):
    r = client.get("/plan/aujourdhui")
    assert r.status_code == 200
    plan = r.json()
    assert plan["cloture"] is False
    types = [t["type"] for t in plan["taches"]]
    # Les routines ouvrent toujours le plan (P1), quel que soit le jour.
    assert types[:2] == ["routine", "routine"]
    # Sans bloc dominant démarré : le plan le signale.
    assert "info" in types

    # Deuxième appel : le plan existant est renvoyé, pas régénéré (même id).
    assert client.get("/plan/aujourdhui").json()["id"] == plan["id"]


def test_taches_etape_portent_leurs_ressources(client):
    client.post("/blocs/1/demarrer")
    plan = client.get("/plan/aujourdhui").json()
    etape = next(t for t in plan["taches"] if t["type"] == "etape")
    # La 1re étape de Python cœur pointe vers CS50P : lien cliquable dans le plan.
    noms = [r["nom"] for r in etape["ressources"]]
    assert "CS50P" in noms


def test_demarrer_bloc_resynchronise_le_plan_du_jour(client):
    # 1) Plan ouvert AVANT tout bloc démarré : il signale l'absence de dominant.
    plan = client.get("/plan/aujourdhui").json()
    types = [t["type"] for t in plan["taches"]]
    assert "info" in types and "etape" not in types

    # 2) On démarre un bloc (comme dans l'écran Blocs).
    assert client.post("/blocs/1/demarrer").status_code == 200

    # 3) Le plan du jour, rouvert, propose maintenant la 1re étape du bloc —
    #    sans qu'on ait cliqué « régénérer » : c'est le correctif de resync.
    plan2 = client.get("/plan/aujourdhui").json()
    types2 = [t["type"] for t in plan2["taches"]]
    assert "etape" in types2
    assert "info" not in types2


def test_resync_preserve_le_budget_ponctuel(client):
    # L'utilisateur règle « aujourd'hui j'ai 60 minutes »...
    assert client.post("/plan/generer", json={"minutes_override": 60}).json()["minutes_disponibles"] == 60
    # ...puis démarre un bloc : le budget choisi ne doit pas être écrasé.
    client.post("/blocs/1/demarrer")
    plan = client.get("/plan/aujourdhui").json()
    assert plan["minutes_disponibles"] == 60


def test_katas_portent_leurs_plateformes(client):
    plan = client.get("/plan/aujourdhui").json()
    routines = [t for t in plan["taches"] if t["type"] == "routine"]
    assert routines, "le plan doit contenir des routines"
    for t in routines:
        # Chaque routine expose sa clé (pour l'exercice IA) et ses plateformes.
        assert t["ref_cle"] in ("katas", "sql")
        assert len(t["ressources"]) > 0
    python = next(t for t in routines if t["ref_cle"] == "katas")
    noms = [r["nom"] for r in python["ressources"]]
    assert "Codewars" in noms and "exercism.org" in noms


def test_exercice_repli_sans_cle(client):
    # Sans clé Mistral : repli déterministe, mais toujours des plateformes utiles.
    r = client.get("/coach/exercice/katas")
    assert r.status_code == 200
    data = r.json()
    assert data["actif"] is False              # pas d'IA -> repli
    assert data["competence"]
    assert [p["nom"] for p in data["plateformes"]]  # plateformes fournies

    # SQL aussi.
    assert client.get("/coach/exercice/sql").json()["plateformes"]
    # Clé de routine invalide -> 422 (validée par l'enum CleRoutine).
    assert client.get("/coach/exercice/inexistant").status_code == 422


def test_exercice_est_fixe_pour_la_journee(client):
    # 1) generer=false avant toute génération : aucun exercice fixé.
    r = client.get("/coach/exercice/katas?generer=false").json()
    assert r["existe"] is False

    # 2) Première demande (bouton) : l'exercice du jour est créé et stocké.
    premier = client.get("/coach/exercice/katas").json()
    assert premier["existe"] is True
    texte = premier["exercice"]

    # 3) Rappels suivants (changement d'onglet, redémarrage serveur) : IDENTIQUE.
    assert client.get("/coach/exercice/katas").json()["exercice"] == texte
    assert client.get("/coach/exercice/katas?generer=false").json()["exercice"] == texte

    # 4) Chaque routine a son propre exercice, indépendant.
    sql = client.get("/coach/exercice/sql").json()
    assert sql["existe"] is True
    assert client.get("/coach/exercice/sql?generer=false").json()["exercice"] == sql["exercice"]

    # 5) nouveau=true force un remplacement (échappatoire volontaire).
    remplace = client.get("/coach/exercice/katas?nouveau=true").json()
    assert remplace["existe"] is True
    # Puis c'est ce nouvel exercice qui devient le stable du jour.
    assert client.get("/coach/exercice/katas").json()["exercice"] == remplace["exercice"]


def test_evaluer_reponse_repli_et_validation(client):
    # Réponse vide -> 422 avec message explicite.
    r = client.post("/coach/exercice/evaluer", json={"exercice": "Écris pgcd(a,b)", "reponse": "  "})
    assert r.status_code == 422

    # Sans clé Mistral : repli honnête, mais réponse exploitable (actif=False).
    r = client.post("/coach/exercice/evaluer", json={
        "competence": "Python", "exercice": "Écris pgcd(a,b)",
        "reponse": "def pgcd(a,b):\n  return a",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["actif"] is False
    assert data["retour"]


def test_cloturer_puis_double_cloture_409(client):
    plan = client.get("/plan/aujourdhui").json()
    katas = plan["taches"][0]

    r = client.post("/plan/cloturer", json={
        "validations": [{"tache_id": katas["id"], "statut": "fait"}],
    })
    assert r.status_code == 200
    assert r.json()["cloture"] is True
    assert r.json()["taux_suivi"] is not None

    # Re-clôturer la même journée : conflit.
    assert client.post("/plan/cloturer", json={"validations": []}).status_code == 409
    # Régénérer une journée clôturée : conflit aussi.
    assert client.post("/plan/generer", json={}).status_code == 409


def test_generer_avec_budget_ponctuel(client):
    r = client.post("/plan/generer", json={"minutes_override": 120})
    assert r.status_code == 200
    assert r.json()["minutes_disponibles"] == 120


def test_coach_statut_et_ajuster_en_repli_regex(client):
    # Sans clé : la couche coach se déclare inactive, mais l'application marche.
    assert client.get("/coach/statut").json() == {"actif": False}
    assert client.get("/coach/message").json()["actif"] is False

    # « Ajuster ma journée » fonctionne sans LLM grâce au repli déterministe.
    r = client.post("/coach/ajuster", json={"texte": "je n'ai que 45 minutes aujourd'hui"})
    assert r.status_code == 200
    assert r.json()["minutes_disponibles"] == 45

    r = client.post("/coach/ajuster", json={"texte": "j'ai 1h30 devant moi"})
    assert r.status_code == 200
    assert r.json()["minutes_disponibles"] == 90

    # Aucune durée détectable : 422 avec un message explicite.
    r = client.post("/coach/ajuster", json={"texte": "je suis fatigué"})
    assert r.status_code == 422


def test_bibliotheque_filtres_et_favori(client):
    tout = client.get("/ressources").json()
    assert len(tout) >= 50  # la bibliothèque complète est bien seedée

    livres = client.get("/ressources?type=livre").json()
    assert livres and all(r["type"] == "livre" for r in livres)

    sql = client.get("/ressources?competence=SQL").json()
    assert sql and all(r["competence"] == "SQL" for r in sql)

    trouve = client.get("/ressources?recherche=leetcode").json()
    assert any("LeetCode" in r["nom"] for r in trouve)

    # Favori : PATCH puis relecture.
    cible = tout[0]
    r = client.patch(f"/ressources/{cible['id']}", json={"favori": True})
    assert r.status_code == 200 and r.json()["favori"] is True


def test_etapes_dun_bloc_et_cloture_manuelle(client):
    etapes = client.get("/blocs/1/etapes").json()
    assert len(etapes) == 5  # Python cœur a 5 étapes
    assert etapes[0]["minutes_restantes"] == etapes[0]["duree_estimee_h"] * 60

    # Marquer la 1re étape terminée manuellement.
    r = client.patch(f"/etapes/{etapes[0]['id']}", json={"statut": "terminee"})
    assert r.status_code == 200 and r.json()["statut"] == "terminee"

    # Ajout d'une étape personnalisée en fin de curriculum.
    r = client.post("/blocs/1/etapes", json={"titre": "Étape perso", "duree_estimee_h": 2})
    assert r.status_code == 201
    assert r.json()["ordre"] == 6

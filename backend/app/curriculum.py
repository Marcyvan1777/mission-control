"""
curriculum.py — Données du curriculum et de la bibliothèque de ressources.

On isole ici les grosses tables de données (étapes de chaque bloc, ressources)
pour que seed.py reste court et lisible. seed.py se contente de parcourir ces
structures et de créer les lignes en base.

- RESSOURCES : la bibliothèque complète (ressources d'étapes + références générales).
- CURRICULUM : pour chaque bloc, la liste ordonnée de ses étapes ; chaque étape
  cite ses ressources PAR LEUR NOM (le lien vers la table Ressource est fait par seed).
"""

# --------------------------------------------------------------------------- #
# La bibliothèque. Chaque entrée : (nom, type, competence, lien, principale, gratuit)
# type ∈ {livre, video, cours, plateforme, documentation}
# --------------------------------------------------------------------------- #
RESSOURCES = [
    # Python cœur
    ("CS50P", "cours", "Python cœur", "https://cs50.harvard.edu/python", True, True),
    ("Codewars", "plateforme", "Python cœur", "https://codewars.com", False, True),
    ("LeetCode", "plateforme", "Python cœur", "https://leetcode.com", True, True),
    # Pandas / NumPy
    ("Kaggle Learn", "cours", "Pandas / NumPy", "https://kaggle.com/learn", False, True),
    ("Python for Data Analysis", "livre", "Pandas / NumPy", "https://wesmckinney.com/book", True, True),
    ("100 pandas puzzles", "plateforme", "Pandas / NumPy", "https://github.com/ajcr/100-pandas-puzzles", False, True),
    ("Kaggle Datasets", "plateforme", "Pandas / NumPy", "https://kaggle.com/datasets", False, True),
    # SQL
    ("SQLBolt", "cours", "SQL", "https://sqlbolt.com", False, True),
    ("Mode SQL Tutorial", "cours", "SQL", "https://mode.com/sql-tutorial", True, True),
    ("pgexercises", "plateforme", "SQL", "https://pgexercises.com", False, True),
    ("DataLemur", "plateforme", "SQL", "https://datalemur.com", False, True),
    ("LeetCode SQL 50", "plateforme", "SQL", "https://leetcode.com/studyplan/top-sql-50", True, True),
    # Git + Linux
    ("learngitbranching", "plateforme", "Git + Linux", "https://learngitbranching.js.org", True, True),
    ("Missing Semester", "cours", "Git + Linux", "https://missing.csail.mit.edu", False, True),
    ("OverTheWire Bandit", "plateforme", "Git + Linux", "https://overthewire.org", False, True),
    # Stats
    ("StatQuest", "video", "Stats et probabilités", "https://youtube.com/@statquest", True, True),
    ("Practical Statistics for Data Scientists", "livre", "Stats et probabilités", "", False, False),
    ("Seeing Theory", "plateforme", "Stats et probabilités", "https://seeing-theory.brown.edu", False, True),
    # Maths du ML
    ("3Blue1Brown", "video", "Maths du ML", "https://youtube.com/@3blue1brown", True, True),
    ("Mathematics for Machine Learning", "livre", "Maths du ML", "https://mml-book.github.io", False, True),
    # ML classique
    ("Andrew Ng ML Specialization", "cours", "ML classique", "https://coursera.org", True, True),
    ("Hands-On ML (Géron)", "livre", "ML classique", "", True, False),
    ("Kaggle Competitions", "plateforme", "ML classique", "https://kaggle.com/competitions", False, True),
    # Deep learning
    ("fast.ai", "cours", "Deep learning", "https://course.fast.ai", True, True),
    ("Andrew Ng DL Specialization", "cours", "Deep learning", "https://coursera.org", False, True),
    ("Karpathy Zero to Hero", "video", "Deep learning", "https://youtube.com/@AndrejKarpathy", True, True),
    ("PyTorch Tutorials", "documentation", "Deep learning", "https://pytorch.org/tutorials", False, True),
    ("Hugging Face", "plateforme", "Deep learning", "https://huggingface.co", False, True),
    # LLM théorie
    ("The Illustrated Transformer", "documentation", "LLM théorie", "https://jalammar.github.io", True, True),
    ("Hugging Face NLP Course", "cours", "LLM théorie", "https://huggingface.co/learn", False, True),
    # RAG et agents
    ("DeepLearning.AI Short Courses", "cours", "RAG et agents", "https://deeplearning.ai/short-courses", False, True),
    ("Mistral Docs", "documentation", "RAG et agents", "https://docs.mistral.ai", False, True),
    ("RAGAS", "documentation", "RAG et agents", "https://docs.ragas.io", False, True),
    ("LangChain / LangGraph", "documentation", "RAG et agents", "https://python.langchain.com", True, True),
    # FastAPI
    ("FastAPI Docs", "documentation", "FastAPI", "https://fastapi.tiangolo.com", True, True),
    # Docker
    ("TechWorld with Nana", "video", "Docker", "https://youtube.com/@TechWorldwithNana", True, True),
    ("docker-curriculum", "cours", "Docker", "https://docker-curriculum.com", False, True),
    # AWS
    ("Stéphane Maarek MLA-C01", "cours", "AWS MLA-C01", "https://udemy.com", True, False),
    ("AWS Skill Builder", "plateforme", "AWS MLA-C01", "https://skillbuilder.aws", False, True),
    ("Tutorials Dojo", "plateforme", "AWS MLA-C01", "https://tutorialsdojo.com", False, False),
    # MLOps
    ("Made With ML", "cours", "MLOps", "https://madewithml.com", True, True),
    ("MLflow", "documentation", "MLOps", "https://mlflow.org", False, True),
    ("Designing ML Systems (Chip Huyen)", "livre", "MLOps", "", False, False),
    # Data engineering
    ("DE Zoomcamp", "cours", "Data engineering socle", "https://github.com/DataTalksClub", True, True),
    ("Fundamentals of Data Engineering", "livre", "Data engineering socle", "", False, False),
    # --- Références générales (non rattachées à une étape précise) ---
    ("Automate the Boring Stuff", "livre", "Général", "https://automatetheboringstuff.com", False, True),
    ("Fluent Python", "livre", "Général", "", False, False),
    ("Real Python", "plateforme", "Général", "https://realpython.com", False, True),
    ("Corey Schafer", "video", "Général", "https://youtube.com/@coreyms", False, True),
    ("exercism.org", "plateforme", "Général", "https://exercism.org", False, True),
    ("ISLR", "livre", "Général", "https://statlearning.com", False, True),
    ("Khan Academy", "cours", "Général", "https://khanacademy.org", False, True),
    ("Understanding Deep Learning", "livre", "Général", "https://udlbook.github.io", False, True),
    ("Dive into Deep Learning", "livre", "Général", "https://d2l.ai", False, True),
    ("promptingguide.ai", "documentation", "Général", "https://promptingguide.ai", False, True),
    ("AI Engineering (Chip Huyen)", "livre", "Général", "", False, False),
    ("LlamaIndex docs", "documentation", "Général", "https://docs.llamaindex.ai", False, True),
    ("Storytelling with Data", "livre", "Communication", "", False, False),
    ("Play with Docker", "plateforme", "Docker", "https://labs.play-with-docker.com", False, True),
    ("Google Colab", "plateforme", "Général", "https://colab.research.google.com", False, True),
]

# --------------------------------------------------------------------------- #
# Le curriculum. Pour chaque bloc : liste d'étapes (titre, durée_h, [ressources]).
# L'ordre de la liste = l'ordre pédagogique des étapes.
# --------------------------------------------------------------------------- #
CURRICULUM = {
    "Python cœur": [
        ("CS50P leçons 0 à 4 + devoirs", 12, ["CS50P"]),
        ("CS50P leçons 5 à 9 + devoirs", 12, ["CS50P"]),
        ("25 katas faciles (8-7 kyu)", 8, ["Codewars", "LeetCode"]),
        ("25 LeetCode Easy — Array/Hash/String", 10, ["LeetCode"]),
        ("Mini-projet CLI propre publié sur GitHub", 6, []),
    ],
    "Pandas / NumPy": [
        ("Kaggle Learn : Pandas + Data Cleaning", 5, ["Kaggle Learn"]),
        ("Python for Data Analysis ch. 5 à 8", 10, ["Python for Data Analysis"]),
        ("50 exercices de 100-pandas-puzzles", 6, ["100 pandas puzzles"]),
        ("Projet : nettoyage d'un dataset, notebook publié", 8, ["Kaggle Datasets"]),
    ],
    "SQL": [
        ("SQLBolt complet", 4, ["SQLBolt"]),
        ("Mode SQL Tutorial : intermédiaire + avancé", 8, ["Mode SQL Tutorial"]),
        ("pgexercises : joins et agrégations", 6, ["pgexercises"]),
        ("Semaine fonctions de fenêtre", 6, ["DataLemur"]),
        ("LeetCode SQL 50", 12, ["LeetCode SQL 50"]),
    ],
    "Git + Linux": [
        ("learngitbranching, tous les niveaux", 5, ["learngitbranching"]),
        ("Missing Semester : leçons shell + Git", 4, ["Missing Semester"]),
        ("OverTheWire Bandit niveaux 0 à 15", 4, ["OverTheWire Bandit"]),
        ("Une pull request de documentation open source", 4, []),
    ],
    "Stats et probabilités": [
        ("StatQuest : Statistics Fundamentals", 8, ["StatQuest"]),
        ("Practical Statistics ch. 1 à 3 + simulations NumPy", 10, ["Practical Statistics for Data Scientists"]),
        ("Tests d'hypothèses et p-value : simulation A/B NumPy", 8, ["StatQuest", "Seeing Theory"]),
        ("Practical Statistics ch. 4 et 5", 8, ["Practical Statistics for Data Scientists"]),
        ("3 explications orales de 3 min (Feynman)", 4, []),
    ],
    "Maths du ML": [
        ("Essence of Linear Algebra", 6, ["3Blue1Brown"]),
        ("Essence of Calculus", 5, ["3Blue1Brown"]),
        ("Notebook NumPy : produit scalaire, similarité cosinus", 5, []),
        ("Mathematics for ML ch. 2 et 3 (survol)", 6, ["Mathematics for Machine Learning"]),
    ],
    "ML classique": [
        ("Andrew Ng ML Specialization, cours 1", 12, ["Andrew Ng ML Specialization"]),
        ("Géron ch. 1 à 3 + compétition Titanic", 12, ["Hands-On ML (Géron)", "Kaggle Competitions"]),
        ("Géron ch. 4 à 6 (linéaires, SVM, arbres)", 12, ["Hands-On ML (Géron)"]),
        ("Géron ch. 7 à 9 + House Prices", 12, ["Hands-On ML (Géron)", "Kaggle Competitions"]),
        ("Régression (gradient) + k-means from scratch NumPy", 8, []),
        ("1 compétition Playground + write-up", 10, ["Kaggle Competitions"]),
    ],
    "Deep learning": [
        ("3Blue1Brown, série Neural Networks", 3, ["3Blue1Brown"]),
        ("fast.ai leçons 1 à 4 OU Ng DL cours 1-2", 16, ["fast.ai", "Andrew Ng DL Specialization"]),
        ("Karpathy : micrograd + makemore partie 1", 10, ["Karpathy Zero to Hero"]),
        ("PyTorch : 60 Minute Blitz + tutoriels", 8, ["PyTorch Tutorials"]),
        ("Fine-tuning d'un modèle Hugging Face + publication", 12, ["Hugging Face"]),
    ],
    "LLM théorie": [
        ("Karpathy, Intro to Large Language Models", 2, ["Karpathy Zero to Hero"]),
        ("Illustrated Transformer + 3B1B attention", 4, ["The Illustrated Transformer", "3Blue1Brown"]),
        ("Hugging Face NLP Course ch. 1 à 3", 8, ["Hugging Face NLP Course"]),
        ("Karpathy, Let's build GPT from scratch", 6, ["Karpathy Zero to Hero"]),
        ("Explication orale de l'attention, enregistrée", 2, []),
    ],
    "RAG et agents": [
        ("Short courses : Prompt Engineering + Building Systems", 6, ["DeepLearning.AI Short Courses"]),
        ("Script d'appels API Mistral en pur requests", 6, ["Mistral Docs"]),
        ("RAG complet pur Python : PDF, chunking, embeddings, cosinus", 16, []),
        ("Évaluation du RAG avec RAGAS", 8, ["RAGAS"]),
        ("Agent ReAct en pur Python avec 2 outils", 10, []),
        ("Refonte avec LangGraph", 12, ["LangChain / LangGraph"]),
        ("README complet + write-up", 4, []),
    ],
    "FastAPI": [
        ("Tutoriel officiel complet", 10, ["FastAPI Docs"]),
        ("API CRUD de livres", 4, ["FastAPI Docs"]),
        ("API /predict exposant un modèle ML + tests pytest", 8, ["FastAPI Docs"]),
    ],
    "Docker": [
        ("TechWorld with Nana, Docker Tutorial", 3, ["TechWorld with Nana"]),
        ("docker-curriculum.com", 3, ["docker-curriculum"]),
        ("Dockeriser l'API /predict, Dockerfile à la main", 6, ["Play with Docker"]),
    ],
    "AWS MLA-C01": [
        ("Cours Stéphane Maarek MLA-C01", 30, ["Stéphane Maarek MLA-C01"]),
        ("Labs pratiques Skill Builder + Free Tier", 12, ["AWS Skill Builder"]),
        ("Examens blancs Tutorials Dojo jusqu'à 80 % stable", 15, ["Tutorials Dojo"]),
        ("Révision ciblée des points faibles + examen", 8, []),
    ],
    "MLOps": [
        ("Made With ML, survol conceptuel", 6, ["Made With ML"]),
        ("MLflow installé et utilisé sur mes projets", 6, ["MLflow"]),
        ("Designing ML Systems (Chip Huyen), chapitres choisis", 5, ["Designing ML Systems (Chip Huyen)"]),
    ],
    "Data engineering socle": [
        ("Data Engineering Zoomcamp, modules 1 et 2", 10, ["DE Zoomcamp"]),
        ("ETL personnel complet", 10, []),
        ("Fundamentals of Data Engineering, survol", 3, ["Fundamentals of Data Engineering"]),
    ],
    # "Communication" n'a pas d'étapes fixes : le moteur crée ses tâches
    # automatiquement à chaque livraison de bloc (README + présentation, article).
}

# Modèles de tâches Communication créées par le moteur à la livraison d'un bloc.
TACHE_COMMUNICATION_README = "README structuré + présentation orale de 5 min"
TACHE_COMMUNICATION_ARTICLE = "Article de blog"

# --------------------------------------------------------------------------- #
# Où faire les routines quotidiennes (katas).
# Les routines ne sont pas des étapes : on les rattache donc à leurs plateformes
# par la clé de routine (voir models.CleRoutine). Le plan du jour affiche ces
# liens sur les tâches de routine, exactement comme pour les étapes.
# Les noms cités doivent exister dans RESSOURCES ci-dessus.
# --------------------------------------------------------------------------- #
KATAS_RESSOURCES = {
    "katas": ["Codewars", "LeetCode", "exercism.org"],
    "sql": ["LeetCode SQL 50", "DataLemur", "pgexercises"],
}

# Compétence à passer au coach IA pour générer un exercice, selon la routine.
KATAS_COMPETENCE = {
    "katas": "Python (algorithmique)",
    "sql": "SQL",
}

"""Opt-in, idempotent demonstration data; never reset existing passwords."""

import os
from .models import User, Program, Profile, CurriculumSubject
from .security import hash_password

DEMO_PROGRAMS = [
    dict(
        name="[Démo] Génie logiciel et IA",
        rag_dept="tic",
        institution="IIT",
        category="Ingénierie",
        description="Exemple pédagogique : informatique, développement logiciel, intelligence artificielle et données.",
        prerequisites="Exemple de prérequis à remplacer par les conditions officielles.",
        outcomes="Développement logiciel, intelligence artificielle, data, informatique",
        accepted_bac_sections=[
            "mathematiques",
            "sciences_techniques",
            "informatique",
            "sciences_experimentales",
        ],
        min_average=12,
        key_subjects=["mathematiques", "informatique", "physique"],
        annual_tuition=6200.0,
        duration_years=5,
        city="Campus El Ons",
        learning_style="pratique",
    ),
    dict(
        name="[Démo] Cycle préparatoire scientifique",
        rag_dept="prepa",
        institution="IIT",
        category="Prépa",
        description="Exemple pédagogique : mathématiques, physique et préparation aux études d’ingénieur.",
        prerequisites="Exemple : baccalauréat scientifique, à confirmer par les admissions.",
        outcomes="Poursuite en ingénierie, sciences, mathématiques",
        accepted_bac_sections=[
            "mathematiques",
            "sciences_experimentales",
            "sciences_techniques",
            "informatique",
        ],
        min_average=12,
        key_subjects=["mathematiques", "physique"],
        annual_tuition=5000.0,
        duration_years=2,
        city="Campus Mharza",
        learning_style="theorique",
    ),
    dict(
        name="[Démo] Licence en management",
        institution="ISB",
        category="Licence",
        description="Exemple pédagogique : management, gestion, commerce et entrepreneuriat.",
        prerequisites="Conditions officielles à renseigner par les admissions.",
        outcomes="Gestion, commerce, management, entrepreneuriat",
        accepted_bac_sections=[],
        min_average=10,
        key_subjects=["gestion", "economie", "francais", "anglais"],
        annual_tuition=4200.0,
        duration_years=3,
        city="Campus El Ons",
        learning_style="pratique",
    ),
    dict(
        name="[Démo] Finance et analyse de données",
        institution="ISB",
        category="Licence",
        description="Exemple pédagogique : finance, économie, statistiques et analyse de données.",
        prerequisites="Conditions officielles à renseigner par les admissions.",
        outcomes="Finance, banque, économie, analyse de données",
        accepted_bac_sections=[
            "economie_gestion",
            "mathematiques",
            "informatique",
            "sciences_experimentales",
        ],
        min_average=11,
        key_subjects=["mathematiques", "economie", "gestion"],
        annual_tuition=4800.0,
        duration_years=3,
        city="Campus Mharza",
        learning_style="mixte",
    ),
]


# Référentiels de démonstration pour la pré-analyse d'équivalence (SA-69).
# Exemples pédagogiques : à remplacer par les maquettes officielles validées.
# (nom, semestre, crédits, heures, mots-clés)
DEMO_CURRICULUM = {
    "[Démo] Génie logiciel et IA": [
        ("Algorithmique et structures de données", 1, 6, 63, ["algorithmique", "structures de données", "tri", "complexité", "récursivité"]),
        ("Analyse", 1, 5, 42, ["suites", "séries", "intégrales", "dérivées"]),
        ("Algèbre linéaire", 1, 4, 42, ["matrices", "espaces vectoriels", "déterminant"]),
        ("Architecture des ordinateurs", 1, 4, 42, ["processeur", "mémoire", "logique", "assembleur"]),
        ("Anglais", 1, 2, 21, []),
        ("Programmation orientée objet", 2, 5, 42, ["classe", "objet", "héritage", "polymorphisme", "java"]),
        ("Probabilités et statistiques", 2, 4, 42, ["probabilités", "variables aléatoires", "statistique"]),
        ("Systèmes d'exploitation", 2, 4, 42, ["processus", "linux", "ordonnancement", "fichiers"]),
        ("Bases de données", 3, 5, 42, ["sql", "modèle relationnel", "normalisation"]),
        ("Réseaux informatiques", 3, 4, 42, ["tcp", "ip", "routage", "protocoles"]),
        ("Développement web", 4, 4, 42, ["html", "javascript", "http", "frontend"]),
        ("Intelligence artificielle", 4, 5, 42, ["apprentissage", "réseaux de neurones", "recherche"]),
    ],
    "[Démo] Licence en management": [
        ("Principes de management", 1, 5, 42, ["organisation", "planification", "leadership"]),
        ("Comptabilité générale", 1, 5, 42, ["bilan", "compte de résultat", "écritures"]),
        ("Microéconomie", 1, 4, 42, ["offre", "demande", "marché", "consommateur"]),
        ("Mathématiques appliquées à la gestion", 1, 4, 42, ["fonctions", "optimisation", "matrices"]),
        ("Anglais des affaires", 2, 2, 21, ["business english"]),
        ("Marketing fondamental", 2, 4, 42, ["mix marketing", "segmentation", "consommateur"]),
        ("Macroéconomie", 2, 4, 42, ["croissance", "inflation", "chômage"]),
        ("Statistiques", 2, 4, 42, ["probabilités", "échantillonnage", "régression"]),
    ],
}


def seed_demo_curriculum(db):
    """Ajoute les référentiels de démonstration aux formations qui n'en ont pas encore."""
    for program_name, subjects in DEMO_CURRICULUM.items():
        program = db.query(Program).filter_by(name=program_name).first()
        if program is None:
            continue
        if db.query(CurriculumSubject).filter_by(program_id=program.id).first():
            continue
        for name, semester, credits, hours, keywords in subjects:
            db.add(CurriculumSubject(
                program_id=program.id,
                name=name,
                semester=semester,
                credits=credits,
                hours=hours,
                keywords=keywords,
            ))


def seed_demo(db):
    for data in DEMO_PROGRAMS:
        program = (
            db.query(Program)
            .filter_by(name=data["name"], institution=data["institution"])
            .first()
        )
        if not program:
            db.add(Program(**data, published=True))
        else:
            # Populate any missing selection or constraints fields
            for field in (
                "accepted_bac_sections",
                "min_average",
                "key_subjects",
                "annual_tuition",
                "duration_years",
                "city",
                "learning_style",
            ):
                if getattr(program, field, None) is None and field in data:
                    setattr(program, field, data[field])
    password = os.getenv("DEMO_PASSWORD", "DemoCampus2026!")
    for email, name, role in [
        ("candidat@demo.tn", "Candidat Démo", "candidate"),
        ("admin@demo.tn", "Administration Démo", "admin"),
    ]:
        if not db.query(User).filter_by(email=email).first():
            user = User(
                email=email,
                full_name=name,
                role=role,
                password_hash=hash_password(password),
            )
            db.add(user)
            db.flush()
            db.add(Profile(user_id=user.id))
    db.flush()
    seed_demo_curriculum(db)
    db.commit()

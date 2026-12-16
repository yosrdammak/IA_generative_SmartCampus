"""Opt-in, idempotent demonstration data; never reset existing passwords."""

import os
from .models import User, Program, Profile, CurriculumSubject
from .security import hash_password

# Programmes de démonstration retirés : seules les filières ajoutées ou synchronisées par l'administration sont proposées.
DEMO_PROGRAMS = []


# Référentiels de démonstration pour la pré-analyse d'équivalence (SA-69).
# Exemples pédagogiques : à remplacer par les maquettes officielles validées.
# (nom, semestre, crédits, heures, mots-clés)
# Référentiels de démonstration retirés (voir ci-dessus).
DEMO_CURRICULUM = {}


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

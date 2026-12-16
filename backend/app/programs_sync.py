"""Synchronise les filières administrateur vers les programmes publiés.

Les candidatures et les demandes d'équivalence référencent un ``Program``.
L'administration crée ses formations dans « Filières & Parcours » (table
``filieres``) : ce module crée/met à jour le ``Program`` publié correspondant
pour qu'elles apparaissent automatiquement dans les listes déroulantes.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from .models import Filiere, Program


def sync_filiere_programs(db: Session) -> bool:
    """Crée ou met à jour un Program publié pour chaque Filiere.

    Retourne True si des modifications ont été faites (flush effectué, pas de
    commit : l'appelant décide).
    """
    changed = False
    filieres = db.query(Filiere).order_by(Filiere.id).all()
    for filiere in filieres:
        program = db.query(Program).filter_by(filiere_id=filiere.id).first()
        if program is None:
            # Adopte un programme non lié portant déjà exactement ce nom
            # pour éviter un doublon lors de la première synchronisation.
            program = (
                db.query(Program)
                .filter(
                    Program.filiere_id.is_(None),
                    Program.name == filiere.label,
                    Program.institution == (filiere.etablissement or "IIT"),
                )
                .first()
            )
            if program is not None:
                program.filiere_id = filiere.id
                changed = True
        if program is None:
            db.add(
                Program(
                    filiere_id=filiere.id,
                    name=filiere.label,
                    institution=filiere.etablissement or "IIT",
                    category=filiere.niveau or "Formation",
                    description=filiere.description or "",
                    prerequisites="",
                    outcomes="",
                    published=True,
                    accepted_bac_sections=[],
                    key_subjects=[],
                )
            )
            changed = True
            continue

        values = {
            "name": filiere.label,
            "institution": filiere.etablissement or "IIT",
            "category": filiere.niveau or program.category or "Formation",
            "description": filiere.description or "",
            "published": True,
        }
        for field, value in values.items():
            if getattr(program, field) != value:
                setattr(program, field, value)
                changed = True

    if changed:
        db.flush()
    return changed

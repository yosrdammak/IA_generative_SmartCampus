"""SA-73 — Préinscription, rendez-vous et accompagnement par l'assistant.

Ce module centralise :
- la sérialisation des candidatures et rendez-vous ;
- la validation des dates de rendez-vous ;
- la détection des démarches demandées dans le chat (préinscription,
  rendez-vous, suivi du dossier) et les actions structurées renvoyées au front.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Optional

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .language import arabizi_to_french
from .models import Application, Appointment, Program, User
from .services import normalize

APPOINTMENT_STATUSES = ("requested", "confirmed", "cancelled", "completed")
APPOINTMENT_STATUS_LABELS = {
    "requested": "en attente de confirmation",
    "confirmed": "confirmé",
    "cancelled": "annulé",
    "completed": "terminé",
}

STATUS_QUERY = re.compile(
    r"\b(ou en est|ou en sont|statut|suivi|mes candidatures|ma candidature|"
    r"mes rendez[- ]?vous|mon rendez[- ]?vous|voir (?:ma|mes|mon))\b"
)
APPOINTMENT_INTENT = re.compile(r"\b(rendez[- ]?vous|rdv|appointment)\b")
APPOINTMENT_MANAGE_INTENT = re.compile(
    r"\b(annul\w*|report\w*|deplac\w*|modifi\w*|changer|reprogramm\w*)\b"
)
APPLICATION_TOPIC = re.compile(
    r"\b(pre[- ]?inscription|pre[- ]?inscrire|inscription|inscrire|"
    r"candidature|candidater|n9ayed|na9yed)\b"
)
DIRECT_APPLICATION_ACTION = re.compile(
    r"\b(faire (?:ma |une )?pre[- ]?inscription|m'?inscrire|inscris[- ]moi|"
    r"ma pre[- ]?inscription|une pre[- ]?inscription|ma candidature|"
    r"candidater|deposer (?:ma |une )?candidature|n9ayed|na9yed|"
    r"enregistrer (?:ma |une )?(?:pre[- ]?inscription|candidature))\b"
)
APPLICATION_REQUEST = re.compile(
    r"\b(je veux|je souhaite|je voudrais|j'aimerais|comment|pouvez[- ]vous|"
    r"aide[- ]moi|aidez[- ]moi)\b"
)
# Questions d'information (frais, conditions, pièces...) : elles doivent rester
# au RAG et ne pas ouvrir le formulaire de préinscription.
APPLICATION_INFO_QUESTION = re.compile(
    r"\b(conditions?|frais|tarifs?|prix|couts?|documents?|pieces?|"
    r"delais?|dates? limites?|qu'?est[- ]ce que|c'?est quoi|definition|"
    r"pourquoi|quels? sont|quelles? sont|informations?|renseignements?)\b"
)
CONSENT_INTENT = re.compile(r"\b(j'?accepte|je consens|consentement|je confirme)\b")
GENERIC_WORDS = {
    "demo", "formation", "formations", "programme", "programmes", "licence",
    "licences", "cycle", "preparatoire", "prepa", "parcours", "filiere",
    "filieres", "option", "options", "study", "program", "de", "du", "des",
    "la", "le", "les", "un", "une", "et", "en", "au", "aux", "a", "d", "l",
    "iit", "isb", "pour", "avec", "dans",
}


def _iso_utc(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def appointment_out(appointment: Appointment) -> dict:
    return {
        "id": appointment.id,
        "application_id": appointment.application_id,
        "scheduled_at": _iso_utc(appointment.scheduled_at),
        "status": appointment.status,
        "proposed_at": _iso_utc(getattr(appointment, "proposed_at", None)),
        "reschedule_note": getattr(appointment, "reschedule_note", None) or "",
    }


def quiz_out(quiz) -> Optional[dict]:
    if quiz is None:
        return None
    questions = quiz.questions or []
    return {
        "id": quiz.id,
        "score": quiz.score,
        "total": len(questions),
        "submitted": quiz.score is not None,
        "orientation": quiz.orientation,
        "submitted_at": _iso_utc(quiz.submitted_at) if quiz.submitted_at else None,
    }


def quizzes_for_applications(db: Session, rows: list[tuple]) -> dict:
    """QCM à afficher pour chaque couple (candidature, programme).

    Le QCM personnalisé appartient au candidat et non à une candidature : on prend son
    dernier QCM soumis pour le même établissement, sinon un QCM sans établissement.
    Celui d'un autre établissement n'est jamais affiché.
    """
    from .models import Quiz

    if not rows:
        return {}
    quizzes = db.query(Quiz).filter(or_(
        Quiz.application_id.in_([application.id for application, _ in rows]),
        and_(
            Quiz.application_id.is_(None),
            Quiz.user_id.in_({application.user_id for application, _ in rows}),
        ),
    )).all()
    found = {}
    for application, program in rows:
        institution = program.institution if program else None
        candidates = [
            quiz for quiz in quizzes
            if quiz.application_id == application.id
            or quiz.application_id is None and quiz.user_id == application.user_id
            and quiz.institution in (None, institution)
        ]
        if candidates:
            found[application.id] = max(candidates, key=lambda quiz: (
                quiz.score is not None,
                quiz.application_id is not None or quiz.institution is not None,
                quiz.id,
            ))
    return found


def application_out(
    application: Application,
    program: Optional[Program] = None,
    appointment: Optional[Appointment] = None,
    quiz=None,
) -> dict:
    return {
        "id": application.id,
        "program_id": application.program_id,
        "user_id": application.user_id,
        "status": application.status,
        "phone": application.phone,
        "created_at": _iso_utc(application.created_at),
        "program_name": program.name if program else None,
        "program_institution": program.institution if program else None,
        "appointment": appointment_out(appointment) if appointment else None,
        "quiz": quiz_out(quiz),
    }


def validate_scheduled_at(when: datetime) -> datetime:
    from fastapi import HTTPException

    if when.tzinfo is None:
        raise HTTPException(422, "Fuseau horaire obligatoire")
    if when <= datetime.now(timezone.utc):
        raise HTTPException(422, "Date future requise")
    return when


def _format_datetime(value: Optional[str]) -> str:
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC")


def _words(value: str) -> list[str]:
    return [
        word
        for word in re.findall(r"[a-z0-9]+", normalize(value or ""))
        if len(word) > 1
    ]


def _program_keywords(program: Program) -> tuple[list[str], set[str], set[str]]:
    name_words = [w for w in _words(program.name) if w not in GENERIC_WORDS]
    strong_text = " ".join(
        filter(
            None,
            (
                program.category or "",
                program.outcomes or "",
                program.rag_dept or "",
            ),
        )
    )
    weak_text = program.description or ""
    strong_words = {
        w
        for w in _words(strong_text)
        if w not in GENERIC_WORDS and w not in name_words
    }
    weak_words = {
        w
        for w in _words(weak_text)
        if w not in GENERIC_WORDS and w not in name_words and w not in strong_words
    }
    return name_words, strong_words, weak_words


def resolve_program(text: str, programs: list[Program]) -> Optional[Program]:
    """Retrouve la formation citée dans un message (nom, catégorie, mots-clés)."""
    text_words = set(_words(text))
    if not text_words:
        return None
    normalized_text = " ".join(_words(text))
    ranked = []
    for program in programs:
        name_words, strong_words, weak_words = _program_keywords(program)
        if not name_words:
            continue
        matched_name = 0
        for word in name_words:
            if word in text_words or (
                len(word) >= 4
                and any(
                    len(candidate) >= 4
                    and SequenceMatcher(None, word, candidate).ratio() >= 0.82
                    for candidate in text_words
                )
            ):
                matched_name += 1
        name_ratio = matched_name / len(name_words)
        normalized_name = " ".join(name_words)
        full_match = bool(normalized_name) and normalized_name in normalized_text
        strong_hits = len(text_words & strong_words)
        weak_hits = len(text_words & weak_words)
        if not (full_match or matched_name or strong_hits or weak_hits >= 2):
            continue
        score = (
            (3.0 if full_match else 0.0)
            + name_ratio * 2.0
            + min(strong_hits, 2) * 1.0
            + min(weak_hits, 3) * 0.2
        )
        ranked.append((score, name_ratio, -program.id, program))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[:3], reverse=True)
    best = ranked[0]
    if best[0] < 0.8:
        return None
    if len(ranked) > 1 and abs(ranked[0][0] - ranked[1][0]) < 0.05 and best[1] < 0.6:
        return None
    return best[3]


def extract_phone(text: str) -> Optional[str]:
    for match in re.finditer(r"\+?\d[\d\s.\-]{5,}\d", text or ""):
        raw = match.group(0).strip()
        if re.search(r"\d{2}[/.-]\d{2}[/.-]\d{4}", raw):
            continue
        digits = re.sub(r"\D", "", raw)
        if digits.startswith("216") and 11 <= len(digits) <= 13:
            return raw
        if len(digits) == 8 and digits[0] in "24579":
            return raw
    return None


def _programs_payload(programs: list[Program]) -> list[dict]:
    return [
        {
            "id": program.id,
            "name": program.name,
            "institution": program.institution,
            "category": program.category,
        }
        for program in programs
    ]


def _application_summary(db: Session, application: Application) -> dict:
    program = db.get(Program, application.program_id)
    appointment = (
        db.query(Appointment)
        .filter_by(application_id=application.id)
        .first()
    )
    quiz = quizzes_for_applications(db, [(application, program)]).get(application.id)
    return {
        "id": application.id,
        "program_id": application.program_id,
        "program_name": program.name if program else f"Formation #{application.program_id}",
        "program_institution": program.institution if program else None,
        "status": application.status,
        "phone": application.phone,
        "created_at": _iso_utc(application.created_at),
        "appointment": appointment_out(appointment) if appointment else None,
        "quiz": quiz_out(quiz),
    }


def _action_result(
    reply: str,
    step: str,
    action: Optional[dict] = None,
) -> dict:
    return {
        "reply": reply,
        "sources": [],
        "steps": [f"action:{step}"],
        "mode": "action",
        "action": action,
    }


def _published_programs(db: Session) -> list[Program]:
    return (
        db.query(Program)
        .filter_by(published=True)
        .order_by(Program.name)
        .all()
    )


def _status_response(db: Session, user: User) -> dict:
    applications = (
        db.query(Application)
        .filter_by(user_id=user.id)
        .order_by(Application.id.desc())
        .all()
    )
    if not applications:
        programs = _published_programs(db)
        action = (
            {"type": "preinscription_form", "programs": _programs_payload(programs)}
            if programs
            else None
        )
        return _action_result(
            "Vous n'avez encore aucune préinscription. Choisissez une formation "
            "ci-dessous pour commencer votre dossier.",
            "status",
            action,
        )

    summaries = [_application_summary(db, application) for application in applications]
    lines = ["Voici l'état de votre dossier :"]
    for summary in summaries:
        line = (
            f"• {summary['program_name']} — préinscription enregistrée "
            f"(dossier #{summary['id']})"
        )
        appointment = summary["appointment"]
        if appointment:
            label = APPOINTMENT_STATUS_LABELS.get(
                appointment["status"], appointment["status"]
            )
            line += (
                f" · rendez-vous {label} le "
                f"{_format_datetime(appointment['scheduled_at'])}"
            )
        else:
            line += " · aucun rendez-vous demandé"
        lines.append(line)
    lines.append(
        "Vous pouvez demander, reporter ou annuler un rendez-vous depuis "
        "« Ma candidature »."
    )
    return _action_result(
        "\n".join(lines),
        "status",
        {"type": "status_summary", "applications": summaries},
    )


def _find_existing_application(
    db: Session, user_id: int, program_id: int
) -> Optional[Application]:
    return (
        db.query(Application)
        .filter_by(user_id=user_id, program_id=program_id)
        .first()
    )


def _create_application(
    db: Session, user: User, program: Program, phone: str
) -> Optional[Application]:
    if _find_existing_application(db, user.id, program.id):
        return None
    application = Application(
        user_id=user.id,
        program_id=program.id,
        phone=phone,
        consent=True,
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    db.refresh(application)
    return application


def _preinscription_response(
    db: Session,
    user: User,
    message: str,
    history: list[tuple[str, str]],
) -> dict:
    programs = _published_programs(db)
    if not programs:
        return _action_result(
            "Aucune formation n'est publiée pour le moment. Contactez le service "
            "des admissions pour être accompagné.",
            "preinscription",
        )

    program = resolve_program(message, programs)
    phone = extract_phone(message)
    if phone and program is None:
        # L'utilisateur répond au téléphone après avoir choisi une formation.
        for _sender, text in reversed(history):
            program = resolve_program(text, programs)
            if program:
                break

    if program is not None:
        existing = _find_existing_application(db, user.id, program.id)
        if existing:
            summary = _application_summary(db, existing)
            return _action_result(
                f"Vous avez déjà une préinscription pour « {program.name} » "
                f"(dossier #{existing.id}). Vous pouvez demander ou suivre votre "
                "rendez-vous ci-dessous.",
                "preinscription",
                {
                    "type": "appointment_form",
                    "applications": [summary],
                    "selected_application_id": existing.id,
                },
            )

    consent_given = bool(CONSENT_INTENT.search(normalize(message)))
    if program is not None and phone and consent_given and not _find_existing_application(
        db, user.id, program.id
    ):
        created = _create_application(db, user, program, phone)
        if created is not None:
            summary = _application_summary(db, created)
            return _action_result(
                f"C'est fait : votre préinscription pour « {program.name} » est "
                f"enregistrée (dossier #{created.id}). Elle ne constitue pas une "
                "décision d'admission. Vous pouvez maintenant demander un "
                "rendez-vous avec les admissions.",
                "preinscription",
                {
                    "type": "appointment_form",
                    "applications": [summary],
                    "selected_application_id": created.id,
                },
            )

    lines = []
    if program is not None:
        lines.append(
            f"Très bien : préinscription pour « {program.name} » "
            f"({program.institution})."
        )
    else:
        lines.append(
            "Je peux enregistrer votre préinscription : choisissez la formation "
            "ci-dessous."
        )
    if phone:
        lines.append(f"Numéro de téléphone détecté : {phone}.")
    else:
        lines.append("Indiquez votre numéro de téléphone.")
    lines.append(
        "Cochez le consentement au traitement des données, puis validez. "
        "La préinscription ne constitue pas une décision d'admission."
    )
    return _action_result(
        "\n".join(lines),
        "preinscription",
        {
            "type": "preinscription_form",
            "programs": _programs_payload(programs),
            "selected_program_id": program.id if program else None,
            "phone": phone,
        },
    )


def _appointment_response(
    db: Session,
    user: User,
    message: str,
) -> dict:
    applications = (
        db.query(Application)
        .filter_by(user_id=user.id)
        .order_by(Application.id.desc())
        .all()
    )
    if not applications:
        programs = _published_programs(db)
        action = (
            {"type": "preinscription_form", "programs": _programs_payload(programs)}
            if programs
            else None
        )
        return _action_result(
            "Pour demander un rendez-vous, il faut d'abord une préinscription. "
            "Choisissez une formation ci-dessous : la demande de rendez-vous "
            "vous sera proposée juste après.",
            "appointment",
            action,
        )

    summaries = [_application_summary(db, application) for application in applications]
    mentioned_programs = _published_programs(db)
    mentioned = resolve_program(message, mentioned_programs)
    selected = None
    if mentioned is not None:
        selected = next(
            (item for item in summaries if item["program_id"] == mentioned.id),
            None,
        )
    if selected is None:
        selected = summaries[0]

    normalized_message = normalize(message)
    manage = APPOINTMENT_MANAGE_INTENT.search(normalized_message)
    if mentioned is not None and not any(
        item["program_id"] == mentioned.id for item in summaries
    ):
        reply = (
            f"Vous n'avez pas encore de préinscription pour « {mentioned.name} ». "
            "Vous pouvez choisir l'une de vos préinscriptions ci-dessous ou "
            "d'abord effectuer cette préinscription depuis « Ma candidature »."
        )
    elif manage and "annul" in normalized_message:
        appointment = selected.get("appointment")
        if appointment and appointment["status"] != "cancelled":
            reply = (
                "Vous pouvez annuler votre rendez-vous ci-dessous ou choisir "
                "une nouvelle date pour le reporter."
            )
        else:
            reply = (
                "Aucun rendez-vous actif à annuler pour cette préinscription. "
                "Vous pouvez en demander un ci-dessous."
            )
    elif manage:
        reply = (
            "Choisissez la nouvelle date et l'heure souhaitées ci-dessous pour "
            "reporter votre rendez-vous."
        )
    elif len(summaries) == 1:
        reply = (
            f"Votre préinscription « {selected['program_name']} » est bien "
            "enregistrée. Choisissez la date et l'heure souhaitées pour votre "
            "rendez-vous avec les admissions."
        )
    else:
        reply = (
            "Choisissez la préinscription concernée puis la date et l'heure "
            "souhaitées pour votre rendez-vous avec les admissions."
        )
    return _action_result(
        reply,
        "appointment",
        {
            "type": "appointment_form",
            "applications": summaries,
            "selected_application_id": selected["id"],
        },
    )


def is_application_intent(normalized: str) -> bool:
    stripped = normalized.strip(" ?!.")
    if DIRECT_APPLICATION_ACTION.search(normalized):
        return True
    if stripped in {
        "preinscription",
        "inscription",
        "candidature",
        "m'inscrire",
        "candidater",
    }:
        return True
    if APPLICATION_INFO_QUESTION.search(normalized):
        return False
    return bool(
        APPLICATION_TOPIC.search(normalized)
        and APPLICATION_REQUEST.search(normalized)
    )


def handle_candidate_action(
    db: Session,
    user: User,
    message: str,
    history: list[tuple[str, str]],
) -> Optional[dict]:
    """Détecte une démarche SA-73 et renvoie la réponse + l'action front."""
    if getattr(user, "role", "candidate") != "candidate":
        return None
    normalized = normalize(arabizi_to_french(message))
    if APPOINTMENT_INTENT.search(normalized) and APPOINTMENT_MANAGE_INTENT.search(
        normalized
    ):
        return _appointment_response(db, user, message)
    if STATUS_QUERY.search(normalized):
        return _status_response(db, user)
    if APPOINTMENT_INTENT.search(normalized):
        return _appointment_response(db, user, message)
    if is_application_intent(normalized):
        return _preinscription_response(db, user, message, history)
    if extract_phone(message):
        recent_text = " ".join(text for _sender, text in history[-6:])
        if is_application_intent(normalize(recent_text)):
            return _preinscription_response(db, user, message, history)
    return None

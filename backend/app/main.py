import logging
import mimetypes
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal, Optional
from uuid import uuid4

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .agentic_rag import DATA_DIR, DEPARTMENTS, HISTORY_MESSAGES, HISTORY_MESSAGE_CHARS, department_for_document
from .config import CORS_ORIGINS, GOOGLE_CLIENT_ID, setting
from .seed import seed_demo
from .services import (
    chat_reply,
    BAC_SECTIONS,
    SUBJECTS,
    SECTION_SUBJECTS,
)
from .rag_service import (
    list_rag_documents,
    rag_answer,
    rag_index_document,
    rag_index_text,
    rag_remove_document,
    rag_document_path,
    rag_document_path_by_name,
    rag_status as get_rag_status,
    rebuild_index,
)
from .database import get_db, SessionLocal
from .models import (
    User,
    Program,
    Profile,
    Conversation,
    Message,
    Application,
    Quiz,
    Appointment,
    Notification,
    EquivalenceRequest,
    EquivalenceSubject,
    Filiere,
)
from .preinscription import (
    APPOINTMENT_STATUSES,
    appointment_out,
    application_out,
    handle_candidate_action,
    quiz_out,
    quizzes_for_applications,
    validate_scheduled_at,
)
from .programs_sync import sync_filiere_programs
from .security import hash_password, verify_password, token, current_user, staff
from .quiz_agent import PersonalizedQuizAgent, QuizAgentError
from .quiz_engine import evaluate_answers, public_questions
from .language import message_language, to_french
from .speech import MAX_AUDIO_BYTES, SpeechError, transcribe
from .orientation import (
    answer_orientation_request,
    asks_facts,
    best_program_line,
    consult_published_programs,
    conversation_exclusions,
    decide_orientation,
    grades_notice,
    is_orientation_request,
    second_cycle_notice,
)
from .orientation_rules import profile_from_text, read_exclusions, target_tracks
from .notifications import format_when, notification_out, notify, notify_staff
from .equivalence_api import (
    router as equivalence_router,
    REQUEST_STATUS_LABELS as EQUIVALENCE_STATUS_LABELS,
    DECISION_LABELS as EQUIVALENCE_DECISION_LABELS,
)

RAG_DOCS_ROOT = DATA_DIR / "filieres"
quiz_agent = PersonalizedQuizAgent()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema is managed by Alembic (see README and Docker CMD).
    with SessionLocal() as db:
        _restore_missing_rag_documents(db)
    if setting("SEED_DEMO").lower() == "true":
        with SessionLocal() as db:
            seed_demo(db)
    with SessionLocal() as db:
        if sync_filiere_programs(db):
            db.commit()
    yield


app = FastAPI(title="SmartCampus AI API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


app.include_router(equivalence_router)  # SA-69 : équivalences académiques


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    # The frontend displays detail as a string; never echo passwords from input.
    details = "; ".join(
        ".".join(str(p) for p in error["loc"][1:]) + ": " + error["msg"]
        for error in exc.errors()
    )
    return JSONResponse(
        status_code=422, content={"detail": "Données invalides : " + details}
    )


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Register(InputModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")


class Login(InputModel):
    email: str
    password: str
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")


class GoogleAuthIn(InputModel):
    credential: str = Field(min_length=10, max_length=4096)


BacSection = Literal[tuple(BAC_SECTIONS)]
Subject = Literal[tuple(SUBJECTS)]
Grade = Annotated[float, Field(ge=0, le=20)]


LEARNING_STYLES = {
    "pratique": "Plutôt pratique (projets, stages, technologie appliquée)",
    "theorique": "Plutôt théorique (fondamentaux, sciences, recherche)",
    "mixte": "Équilibré (théorie et pratique)",
}
CAMPUSES = [
    {"value": "Campus El Ons", "label": "Campus El Ons (IIT)"},
    {"value": "Campus Mharza", "label": "Campus Mharza (IIT)"},
    {"value": "Campus El OnsISB", "label": "Campus El Ons (ISB)"},
]
CITIES = ["Campus El Ons", "Campus Mharza", "Campus El OnsISB", "Sfax", "Tunis"]
POPULAR_INTERESTS = [
    {"id": "ai_data", "label": "Intelligence Artificielle & Data"},
    {"id": "software_web", "label": "Génie Logiciel & Web"},
    {"id": "cybersecurity", "label": "Cybersécurité & Réseaux"},
    {"id": "cloud_devops", "label": "Cloud & DevOps"},
    {"id": "embedded_iot", "label": "Systèmes Embarqués & IoT"},
    {"id": "management", "label": "Management & Entrepreneuriat"},
    {"id": "finance", "label": "Finance & Banque"},
    {"id": "marketing", "label": "Marketing Digital & Business"},
    {"id": "math_physics", "label": "Mathématiques & Sciences"},
    {"id": "commerce", "label": "Commerce International"},
    {"id": "architecture", "label": "Architecture & Design"},
    {"id": "genie_civil", "label": "Génie Civil & Construction"},
    {"id": "genie_mecanique", "label": "Génie Mécanique & Fabrication"},
    {"id": "genie_industriel", "label": "Génie Industriel & Production"},
    {"id": "genie_procedes", "label": "Génie des Procédés & Chimie"},
    {"id": "sante_infirmier", "label": "Santé & Sciences Infirmières"},
    {"id": "reseaux_systemes", "label": "Réseaux & Systèmes Informatiques"},
    {"id": "technologies_innovation", "label": "Technologies & Innovation"},
]


class ProfileIn(InputModel):
    academic_level: str = Field(default="", max_length=120)
    interests: str = Field(default="", max_length=1000)
    goals: str = Field(default="", max_length=1000)
    preferred_language: str = "fr"
    bac_section: Optional[BacSection] = None
    bac_year: Optional[int] = Field(default=None, ge=1980)
    bac_average: Optional[Grade] = None
    subject_grades: dict[Subject, Grade] = Field(default_factory=dict)
    max_budget: Optional[float] = Field(default=None, ge=0)
    study_duration: Optional[int] = Field(default=None, ge=1, le=10)
    city: Optional[str] = Field(default=None, max_length=80)
    learning_style: Optional[str] = Field(default=None, max_length=40)
    optional_subject_name: Optional[str] = Field(default=None, max_length=80)
    degree_name: Optional[str] = Field(default=None, max_length=160)
    institution: Optional[str] = Field(default=None, max_length=160)
    degree_year: Optional[int] = Field(default=None, ge=1980)
    degree_average: Optional[Grade] = None
    degree_average_1: Optional[Grade] = None
    degree_rank_1: Optional[int] = Field(default=None, ge=1)
    degree_average_2: Optional[Grade] = None
    degree_rank_2: Optional[int] = Field(default=None, ge=1)
    degree_average_3: Optional[Grade] = None
    degree_rank_3: Optional[int] = Field(default=None, ge=1)
    master_name: Optional[str] = Field(default=None, max_length=160)
    master_institution: Optional[str] = Field(default=None, max_length=160)
    master_year: Optional[int] = Field(default=None, ge=1980)
    master_average: Optional[Grade] = None
    master_subject_grades: dict[str, Grade] = Field(default_factory=dict)
    prepa_track: Optional[str] = Field(default=None, max_length=80)
    concours_year: Optional[int] = Field(default=None, ge=1980)
    concours_average: Optional[Grade] = None
    concours_rank: Optional[int] = Field(default=None, ge=1)


class ChatIn(InputModel):
    message: str = Field(min_length=1, max_length=3000)
    conversation_id: Optional[int] = None


class ApplicationIn(InputModel):
    program_id: int
    phone: str = Field(min_length=6, max_length=30)
    consent: bool


class AnswersIn(InputModel):
    answers: list[int]


class QuizCreateIn(InputModel):
    orientation: Optional[str] = Field(default=None, max_length=150)
    filiere_id: Optional[int] = Field(default=None, ge=1)
    conversation_context: list[Annotated[str, Field(max_length=1000)]] = Field(
        default_factory=list, max_length=10
    )


class AppointmentIn(InputModel):
    scheduled_at: datetime


class RescheduleAppointmentIn(InputModel):
    scheduled_at: datetime


class AdminAppointmentIn(InputModel):
    status: Literal["requested", "confirmed", "cancelled", "completed"]
    scheduled_at: Optional[datetime] = None


class RescheduleRequestIn(InputModel):
    scheduled_at: datetime
    note: Optional[str] = Field(default=None, max_length=500)


def user_out(u):
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role}


PROFILE_FIELDS = (
    "academic_level",
    "interests",
    "goals",
    "preferred_language",
    "bac_section",
    "bac_year",
    "bac_average",
    "subject_grades",
    "max_budget",
    "study_duration",
    "city",
    "learning_style",
    "optional_subject_name",
    "degree_name",
    "institution",
    "degree_year",
    "degree_average",
    "degree_average_1",
    "degree_rank_1",
    "degree_average_2",
    "degree_rank_2",
    "degree_average_3",
    "degree_rank_3",
    "master_name",
    "master_institution",
    "master_year",
    "master_average",
    "master_subject_grades",
    "prepa_track",
    "concours_year",
    "concours_average",
    "concours_rank",
)

ACADEMIC_LEVELS = ["Bac", "Licence", "Cycle préparatoire", "Master"]
PREPA_TRACKS = ["MP", "PC", "PT", "PSI", "PTSI", "TSI", "BCPST", "ATS", "Prépa intégrée"]


def program_out(x):
    data = {
        k: getattr(x, k)
        for k in (
            "id",
            "name",
            "institution",
            "category",
            "rag_dept",
            "description",
            "prerequisites",
            "outcomes",
            "published",
            "min_average",
            "annual_tuition",
            "duration_years",
            "city",
            "learning_style",
        )
    }
    data["accepted_bac_sections"] = x.accepted_bac_sections or []
    data["key_subjects"] = x.key_subjects or []
    return data


def owned(db, model, id, user, key="user_id"):
    obj = db.get(model, id)
    if not obj or getattr(obj, key) != user.id:
        raise HTTPException(404, "Ressource introuvable")
    return obj


def ensure_profile(db, user):
    profile = db.query(Profile).filter_by(user_id=user.id).first()
    if profile is None:
        profile = Profile(
            user_id=user.id,
            academic_level="",
            interests="",
            goals="",
            preferred_language="fr",
        )
        db.add(profile)
        db.commit()
    return profile


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "chat_provider": setting("CHAT_PROVIDER")}


@app.get("/")
def root():
    return {"status": "SmartCampus Backend is running!", "docs": "/docs"}


@app.post("/api/auth/register", status_code=201)
def register(v: Register, db: Session = Depends(get_db)):
    email = v.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(422, "Adresse email invalide")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "Email déjà utilisé")
    if len(v.full_name.strip()) < 2:
        raise HTTPException(422, "Nom complet invalide")
    u = User(
        email=email,
        full_name=v.full_name.strip(),
        password_hash=hash_password(v.password),
        role="candidate",
    )
    db.add(u)
    try:
        db.flush()
        db.add(Profile(user_id=u.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email déjà utilisé")
    db.refresh(u)
    return {"access_token": token(u), "token_type": "bearer", "user": user_out(u)}


@app.post("/api/auth/login")
def login(v: Login, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == v.email.strip().lower()).first()
    if not u or not verify_password(v.password, u.password_hash):
        raise HTTPException(401, "Identifiants incorrects")
    return {"access_token": token(u), "token_type": "bearer", "user": user_out(u)}


@app.get("/api/auth/me")
def me(u: User = Depends(current_user)):
    return user_out(u)


@app.get("/api/auth/google/config")
def google_auth_config():
    return {"enabled": bool(GOOGLE_CLIENT_ID), "client_id": GOOGLE_CLIENT_ID}


@app.post("/api/auth/google")
def google_auth(v: GoogleAuthIn, db: Session = Depends(get_db)):
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(
            503,
            "Connexion Google non configurée sur le serveur (GOOGLE_CLIENT_ID manquant).",
        )
    try:
        resp = httpx.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": v.credential},
            timeout=8.0,
        )
    except httpx.HTTPError:
        raise HTTPException(502, "Impossible de vérifier le jeton Google")
    if resp.status_code != 200:
        raise HTTPException(401, "Jeton Google invalide ou expiré")

    info = resp.json()
    if info.get("aud") != GOOGLE_CLIENT_ID:
        raise HTTPException(401, "Jeton Google non autorisé pour cette application")
    if str(info.get("email_verified", "")).lower() != "true":
        raise HTTPException(401, "Adresse email Google non vérifiée")

    email = (info.get("email") or "").strip().lower()
    if not email or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(401, "Adresse email introuvable dans le compte Google")

    full_name = (info.get("name") or email.split("@")[0]).strip()[:150] or "Candidat"
    u = db.query(User).filter(User.email == email).first()
    if not u:
        u = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            role="candidate",
        )
        db.add(u)
        try:
            db.flush()
            db.add(Profile(user_id=u.id))
            db.commit()
        except IntegrityError:
            db.rollback()
            u = db.query(User).filter(User.email == email).first()
            if not u:
                raise HTTPException(409, "Impossible de créer le compte Google")
        else:
            db.refresh(u)

    return {"access_token": token(u), "token_type": "bearer", "user": user_out(u)}


@app.get("/api/programs")
def programs(db: Session = Depends(get_db)):
    if sync_filiere_programs(db):
        db.commit()
    return [
        program_out(x)
        for x in db.query(Program)
        .filter(Program.published.is_(True))
        .order_by(Program.name)
        .all()
    ]


@app.get("/api/profile")
def get_profile(u: User = Depends(current_user), db: Session = Depends(get_db)):
    p = ensure_profile(db, u)
    data = {k: getattr(p, k, None) for k in PROFILE_FIELDS}
    data["subject_grades"] = p.subject_grades or {}
    data["master_subject_grades"] = getattr(p, "master_subject_grades", None) or {}
    return data


@app.get("/api/profile/options")
def profile_options():
    return {
        "bac_sections": [{"value": k, "label": v} for k, v in BAC_SECTIONS.items()],
        "subjects": [{"value": k, "label": v} for k, v in SUBJECTS.items()],
        "section_subjects": SECTION_SUBJECTS,
        "learning_styles": [{"value": k, "label": v} for k, v in LEARNING_STYLES.items()],
        "campuses": CAMPUSES,
        "cities": CITIES,
        "popular_interests": POPULAR_INTERESTS,
        "academic_levels": ACADEMIC_LEVELS,
        "prepa_tracks": PREPA_TRACKS,
    }


@app.put("/api/profile")
def update_profile(
    v: ProfileIn, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    p = ensure_profile(db, u)
    if v.preferred_language not in ("fr", "en"):
        raise HTTPException(422, "Langue non prise en charge")
    current_year = datetime.now(timezone.utc).year + 1
    if v.bac_year is not None and v.bac_year > current_year:
        raise HTTPException(422, "Année du bac invalide")
    if v.degree_year is not None and v.degree_year > current_year:
        raise HTTPException(422, "Année d'obtention du diplôme invalide")
    if v.concours_year is not None and v.concours_year > current_year:
        raise HTTPException(422, "Année du concours invalide")
    data = v.model_dump()
    if data["bac_average"] is not None:
        data["bac_average"] = round(data["bac_average"], 2)
    # La moyenne de la licence est celle des années renseignées.
    yearly = [f"degree_average_{year}" for year in (1, 2, 3)]
    averages = [data[field] for field in yearly if data[field] is not None]
    if averages:
        data["degree_average"] = sum(averages) / len(averages)
    elif any(getattr(p, field) is not None for field in yearly):
        data["degree_average"] = None
    for field in ("degree_average", *yearly):
        if data[field] is not None:
            data[field] = round(data[field], 2)
    if data.get("master_average") is not None:
        data["master_average"] = round(data["master_average"], 2)
    if data["concours_average"] is not None:
        data["concours_average"] = round(data["concours_average"], 2)
    data["subject_grades"] = {k: round(g, 2) for k, g in v.subject_grades.items()}
    # Noms de matières libres : on nettoie les clés (espaces, longueur, doublons).
    master_grades = {}
    for name, grade in v.master_subject_grades.items():
        cleaned = " ".join(str(name).split())[:80]
        if cleaned:
            master_grades[cleaned] = round(grade, 2)
    data["master_subject_grades"] = master_grades
    for field, value in data.items():
        setattr(p, field, value)
    db.commit()
    return {"message": "Profil mis à jour"}


@app.get("/api/recommendations")
def recommendations(u: User = Depends(current_user), db: Session = Depends(get_db)):
    result = consult_published_programs(db, ensure_profile(db, u))
    return {
        "method": "compatibility",
        "status": result["status"],
        "disclaimer": "Compatibilité indicative. Seule l’administration décide de l’admission.",
        "missing_profile_fields": result["missing_profile_fields"],
        "recommendations": [
            {"program": program_out(program), **{k: v for k, v in match.items() if k != "verdict"}}
            for program, match in result["recommendations"]
        ],
        "excluded": [
            {
                "program": program_out(program),
                "label": match["label"],
                "reasons": match["ineligibility_reasons"],
            }
            for program, match in result["excluded"]
        ],
    }


@app.get("/api/conversations")
def conversations(u: User = Depends(current_user), db: Session = Depends(get_db)):
    result = []
    for c in (
        db.query(Conversation)
        .filter_by(user_id=u.id)
        .order_by(Conversation.id.desc())
        .all()
    ):
        msgs = (
            db.query(Message).filter_by(conversation_id=c.id).order_by(Message.id).all()
        )
        result.append(
            {
                "id": c.id,
                "messages": [
                    {
                        "sender": m.sender,
                        "text": m.text,
                        "generation_seconds": m.generation_seconds,
                    }
                    for m in msgs
                ],
            }
        )
    return result


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    conversation = owned(db, Conversation, conversation_id, u)
    db.query(Message).filter_by(conversation_id=conversation.id).delete()
    db.delete(conversation)
    db.commit()
    return {"message": "Conversation supprimée"}


@app.get("/api/notifications")
def list_notifications(u: User = Depends(current_user), db: Session = Depends(get_db)):
    items = (
        db.query(Notification)
        .filter_by(user_id=u.id)
        .order_by(Notification.id.desc())
        .limit(50)
        .all()
    )
    return [notification_out(item) for item in items]


@app.get("/api/notifications/unread-count")
def notification_unread_count(u: User = Depends(current_user), db: Session = Depends(get_db)):
    count = (
        db.query(Notification)
        .filter_by(user_id=u.id, is_read=False)
        .count()
    )
    return {"count": count}


@app.post("/api/notifications/read-all")
def notification_read_all(u: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter_by(user_id=u.id, is_read=False).update(
        {Notification.is_read: True}, synchronize_session=False
    )
    db.commit()
    return {"message": "Notifications marquées comme lues"}


@app.post("/api/notifications/{notification_id}/read")
def notification_mark_read(
    notification_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    item = owned(db, Notification, notification_id, u)
    item.is_read = True
    db.commit()
    return notification_out(item)


@app.post("/api/chat")
def chat(v: ChatIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    c = (
        owned(db, Conversation, v.conversation_id, u)
        if v.conversation_id
        else Conversation(user_id=u.id)
    )
    profile = ensure_profile(db, u)
    t0 = time.perf_counter()
    previous = (
        db.query(Message.text)
        .filter_by(conversation_id=c.id, sender="user")
        .order_by(Message.id.desc())
        .limit(HISTORY_MESSAGES)
        .all()[::-1] if c.id is not None else []
    )
    # Un refus exprimé plus tôt reste valable dans la réponse de secours.
    exclusions = conversation_exclusions([*(text for (text,) in previous), v.message])
    orientation = answer_orientation_request(db, profile, v.message, exclusions=exclusions)
    if orientation is not None:
        reply, mode = orientation["reply"], orientation["mode"]
    else:
        history = (
            db.query(Message)
            .filter_by(conversation_id=c.id)
            .order_by(Message.id.desc())
            .limit(10)
            .all()[::-1] if c.id is not None else []
        )
        programs = db.query(Program).filter_by(published=True).order_by(Program.id).all()
        reply, mode = chat_reply(v.message, history, programs, profile)
    gen_sec = round(time.perf_counter() - t0, 1)
    if c.id is None:
        db.add(c)
        db.flush()
    db.add(Message(conversation_id=c.id, sender="user", text=v.message))
    db.add(
        Message(
            conversation_id=c.id,
            sender="assistant",
            text=reply,
            generation_seconds=gen_sec,
        )
    )
    db.commit()
    return {
        "conversation_id": c.id,
        "reply": reply,
        "mode": mode,
        "generation_seconds": gen_sec,
    }


@app.post("/api/applications", status_code=201)
def apply(
    v: ApplicationIn, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    if not v.consent:
        raise HTTPException(422, "Consentement requis")
    pr = db.get(Program, v.program_id)
    if not pr or not pr.published:
        raise HTTPException(404, "Formation indisponible")
    if db.query(Application).filter_by(user_id=u.id, program_id=pr.id).first():
        raise HTTPException(409, "Vous avez déjà candidaté à cette formation")
    a = Application(user_id=u.id, program_id=pr.id, phone=v.phone, consent=True)
    db.add(a)
    try:
        db.flush()
        notify_staff(
            db,
            "application.created",
            "Nouvelle candidature",
            f"{u.full_name} a candidaté à la formation « {pr.name} » ({pr.institution}).",
            institution=pr.institution,
            link="candidatures",
            application_id=a.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Vous avez déjà candidaté à cette formation")
    db.refresh(a)
    return application_out(a, pr)


@app.get("/api/applications")
def my_applications(u: User = Depends(current_user), db: Session = Depends(get_db)):
    applications = (
        db.query(Application)
        .filter_by(user_id=u.id)
        .order_by(Application.id.desc())
        .all()
    )
    if not applications:
        return []
    program_ids = {a.program_id for a in applications}
    application_ids = [a.id for a in applications]
    programs = {
        p.id: p for p in db.query(Program).filter(Program.id.in_(program_ids)).all()
    }
    appointments = {
        ap.application_id: ap
        for ap in db.query(Appointment)
        .filter(Appointment.application_id.in_(application_ids))
        .all()
    }
    quizzes = quizzes_for_applications(db, [(a, programs.get(a.program_id)) for a in applications])
    return [
        application_out(
            a,
            programs.get(a.program_id),
            appointments.get(a.id),
            quizzes.get(a.id),
        )
        for a in applications
    ]


@app.get("/api/applications/{application_id}")
def get_application(
    application_id: int,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    a = owned(db, Application, application_id, u)
    appointment = db.query(Appointment).filter_by(application_id=a.id).first()
    program = db.get(Program, a.program_id)
    quiz = quizzes_for_applications(db, [(a, program)]).get(a.id)
    return application_out(a, program, appointment, quiz)


# Illustrative quiz only: never present it as an official IIT/ISB assessment.
QUESTIONS = [
    {
        "question": "Une bonne orientation doit-elle vérifier les prérequis ?",
        "options": ["Oui", "Non"],
        "answer": 0,
    },
    {
        "question": "Quel acteur valide une décision académique officielle ?",
        "options": ["Le chatbot seul", "Le responsable habilité"],
        "answer": 1,
    },
    {
        "question": "Peut-on modifier les informations de son profil ?",
        "options": ["Oui", "Non"],
        "answer": 0,
    },
]


@app.post("/api/applications/{application_id}/quiz")
def create_quiz(
    application_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    owned(db, Application, application_id, u)
    q = db.query(Quiz).filter_by(application_id=application_id).first()
    if not q:
        q = Quiz(application_id=application_id, questions=QUESTIONS)
        db.add(q)
        db.commit()
        db.refresh(q)
    return {
        "id": q.id,
        "questions": [
            {"question": x["question"], "options": x["options"]} for x in q.questions
        ],
        "total": len(q.questions),
        "score": q.score,
        "submitted": q.score is not None,
    }


@app.post("/api/quizzes/{quiz_id}/submit")
def submit_quiz(
    quiz_id: int,
    v: AnswersIn,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    q = db.get(Quiz, quiz_id)
    if not q:
        raise HTTPException(404, "QCM introuvable")
    if q.application_id is not None:
        owned(db, Application, q.application_id, u)
    elif q.user_id != u.id:
        raise HTTPException(404, "QCM introuvable")
    if q.score is not None:
        raise HTTPException(409, "QCM déjà soumis")
    if len(v.answers) != len(q.questions) or any(
        not isinstance(a, int) or a < 0 or a >= len(q.questions[i]["options"])
        for i, a in enumerate(v.answers)
    ):
        raise HTTPException(422, "Réponses invalides")
    q.answers = v.answers
    q.score, q.report = evaluate_answers(q.questions, v.answers)
    q.submitted_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "id": q.id,
        "orientation": q.orientation,
        "score": q.score,
        "total": len(q.questions),
        "report": q.report,
        "submitted_at": _iso_dt(q.submitted_at),
        "note": "Évaluation indicative, sans valeur de décision officielle",
    }


@app.get("/api/quizzes/mine")
def my_quizzes(u: User = Depends(current_user), db: Session = Depends(get_db)):
    quizzes = (
        db.query(Quiz)
        .filter_by(user_id=u.id)
        .order_by(Quiz.id.desc())
        .all()
    )
    return [
        {
            "id": item.id,
            "orientation": item.orientation,
            "score": item.score,
            "total": len(item.questions),
            "report": item.report,
            "submitted_at": _iso_dt(item.submitted_at),
        }
        for item in quizzes
    ]


@app.post("/api/quizzes", status_code=201)
def create_personalized_quiz(
    v: QuizCreateIn, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    profile = ensure_profile(db, u)
    filiere = None
    if v.filiere_id is not None:
        filiere = db.get(Filiere, v.filiere_id)
        if filiere is None:
            raise HTTPException(404, "Filière introuvable")

    profile_orientation = " ".join(
        part
        for part in (profile.interests, profile.goals, profile.academic_level)
        if part
    )
    orientation = (v.orientation or profile_orientation or "Compétences générales").strip()
    try:
        questions = quiz_agent.generate_questions(
            orientation, _profile_out(profile), v.conversation_context,
            formation=f"{filiere.etablissement} {filiere.label}" if filiere else None,
        )
    except QuizAgentError as exc:
        raise HTTPException(
            503, "L'agent QCM est indisponible. Réessayez plus tard."
        ) from exc
    quiz = Quiz(
        application_id=None,
        user_id=u.id,
        institution=filiere.etablissement if filiere else None,
        orientation=orientation,
        profile_snapshot=_profile_out(profile),
        questions=questions,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return {
        "id": quiz.id,
        "orientation": quiz.orientation,
        "questions": public_questions(quiz.questions),
        "total": len(quiz.questions),
    }


@app.post("/api/applications/{application_id}/appointment")
def request_appointment(
    application_id: int,
    v: AppointmentIn,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    application = owned(db, Application, application_id, u)
    program = db.get(Program, application.program_id)
    when = validate_scheduled_at(v.scheduled_at)
    ap = db.query(Appointment).filter_by(application_id=application_id).first()
    if ap and ap.status != "cancelled":
        raise HTTPException(409, "Rendez-vous déjà demandé")
    if ap:
        ap.scheduled_at = when
        ap.status = "requested"
        ap.proposed_at = None
        ap.reschedule_note = ""
    else:
        ap = Appointment(
            application_id=application_id, scheduled_at=when, status="requested"
        )
        db.add(ap)
        db.flush()
    notify_staff(
        db,
        "appointment.requested",
        "Nouvelle demande de rendez-vous",
        f"{u.full_name} demande un rendez-vous le {format_when(when)}"
        + (f" pour « {program.name} »." if program else "."),
        institution=program.institution if program else None,
        link="appointments",
        application_id=application_id,
        appointment_id=ap.id,
    )
    db.commit()
    db.refresh(ap)
    return {
        **appointment_out(ap),
        "note": "Demande uniquement; aucun créneau officiel réservé.",
    }


@app.put("/api/applications/{application_id}/appointment")
def reschedule_appointment(
    application_id: int,
    v: RescheduleAppointmentIn,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    application = owned(db, Application, application_id, u)
    program = db.get(Program, application.program_id)
    ap = db.query(Appointment).filter_by(application_id=application_id).first()
    if ap is None or ap.status == "cancelled":
        raise HTTPException(404, "Aucun rendez-vous actif à reporter")
    if ap.status == "completed":
        raise HTTPException(409, "Rendez-vous déjà terminé")
    when = validate_scheduled_at(v.scheduled_at)
    ap.scheduled_at = when
    ap.status = "requested"
    ap.proposed_at = None
    ap.reschedule_note = ""
    notify_staff(
        db,
        "appointment.reschedule_requested",
        "Demande de changement de créneau",
        f"{u.full_name} souhaite déplacer son rendez-vous au {format_when(when)}"
        + (f" (« {program.name} »)." if program else "."),
        institution=program.institution if program else None,
        link="appointments",
        application_id=application_id,
        appointment_id=ap.id,
    )
    db.commit()
    db.refresh(ap)
    return appointment_out(ap)


@app.post("/api/applications/{application_id}/appointment/accept-proposal")
def accept_appointment_proposal(
    application_id: int,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    application = owned(db, Application, application_id, u)
    program = db.get(Program, application.program_id)
    ap = db.query(Appointment).filter_by(application_id=application_id).first()
    if ap is None or ap.proposed_at is None:
        raise HTTPException(404, "Aucune proposition de créneau à accepter")
    if ap.status in ("cancelled", "completed"):
        raise HTTPException(409, "Ce rendez-vous ne peut plus être modifié")
    accepted_when = ap.proposed_at
    ap.scheduled_at = ap.proposed_at
    ap.proposed_at = None
    ap.reschedule_note = ""
    ap.status = "confirmed"
    notify_staff(
        db,
        "appointment.proposal_accepted",
        "Créneau proposé accepté",
        f"{u.full_name} a accepté le créneau du {format_when(accepted_when)}"
        + (f" (« {program.name} »)." if program else "."),
        institution=program.institution if program else None,
        link="appointments",
        application_id=application_id,
        appointment_id=ap.id,
    )
    db.commit()
    db.refresh(ap)
    return appointment_out(ap)


@app.delete("/api/applications/{application_id}/appointment")
def cancel_appointment(
    application_id: int,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    application = owned(db, Application, application_id, u)
    program = db.get(Program, application.program_id)
    ap = db.query(Appointment).filter_by(application_id=application_id).first()
    if ap is None:
        raise HTTPException(404, "Aucun rendez-vous à annuler")
    if ap.status == "completed":
        raise HTTPException(409, "Rendez-vous déjà terminé")
    if ap.status != "cancelled":
        ap.status = "cancelled"
        ap.proposed_at = None
        ap.reschedule_note = ""
        notify_staff(
            db,
            "appointment.cancelled",
            "Rendez-vous annulé par le candidat",
            f"{u.full_name} a annulé son rendez-vous"
            + (f" pour « {program.name} »." if program else "."),
            institution=program.institution if program else None,
            link="appointments",
            application_id=application_id,
            appointment_id=ap.id,
        )
        db.commit()
        db.refresh(ap)
    return appointment_out(ap)


def _staff_appointment_query(db: Session, u: User):
    query = (
        db.query(Appointment, Application, Program)
        .join(Application, Appointment.application_id == Application.id)
        .join(Program, Application.program_id == Program.id)
    )
    if u.role in ("academic_iit", "academic_isb"):
        institution = "IIT" if u.role == "academic_iit" else "ISB"
        query = query.filter(Program.institution == institution)
    return query


def _admin_appointment_out(
    appointment: Appointment,
    application: Application,
    program: Program,
    candidate: Optional[User] = None,
) -> dict:
    return {
        **appointment_out(appointment),
        "application_status": application.status,
        "phone": application.phone,
        "program": {
            "id": program.id,
            "name": program.name,
            "institution": program.institution,
        },
        "candidate": {
            "id": application.user_id,
            "full_name": candidate.full_name if candidate else None,
            "email": candidate.email if candidate else None,
        },
    }


@app.get("/api/admin/appointments")
def admin_appointments(
    status: Optional[str] = None,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    if status is not None and status not in APPOINTMENT_STATUSES:
        raise HTTPException(422, "Statut de rendez-vous invalide")
    rows = _staff_appointment_query(db, u).order_by(Appointment.scheduled_at).all()
    user_ids = {application.user_id for _ap, application, _program in rows}
    users = (
        {user.id: user for user in db.query(User).filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )
    items = [
        _admin_appointment_out(
            appointment, application, program, users.get(application.user_id)
        )
        for appointment, application, program in rows
    ]
    if status is not None:
        items = [item for item in items if item["status"] == status]
    return items


@app.put("/api/admin/appointments/{appointment_id}")
def update_admin_appointment(
    appointment_id: int,
    v: AdminAppointmentIn,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Appointment, Application, Program)
        .join(Application, Appointment.application_id == Application.id)
        .join(Program, Application.program_id == Program.id)
        .filter(Appointment.id == appointment_id)
        .first()
    )
    if row is None:
        raise HTTPException(404, "Rendez-vous introuvable")
    appointment, application, program = row
    if u.role in ("academic_iit", "academic_isb"):
        expected = "IIT" if u.role == "academic_iit" else "ISB"
        if program.institution != expected:
            raise HTTPException(403, "Accès refusé à ce rendez-vous")
    if v.status not in APPOINTMENT_STATUSES:
        raise HTTPException(422, "Statut de rendez-vous invalide")
    previous_status = appointment.status
    previous_when = appointment.scheduled_at
    if v.scheduled_at is not None:
        appointment.scheduled_at = validate_scheduled_at(v.scheduled_at)
        appointment.proposed_at = None
        appointment.reschedule_note = ""
    if v.status == "confirmed":
        # Confirmer un rendez-vous avec une proposition en attente valide le créneau proposé.
        if appointment.proposed_at is not None and v.scheduled_at is None:
            appointment.scheduled_at = appointment.proposed_at
        appointment.proposed_at = None
        appointment.reschedule_note = ""
    elif v.status in ("cancelled", "completed"):
        appointment.proposed_at = None
        appointment.reschedule_note = ""
    appointment.status = v.status
    if v.status != previous_status or appointment.scheduled_at != previous_when:
        when_text = format_when(appointment.scheduled_at)
        if v.status == "confirmed":
            kind, title = "appointment.confirmed", "Rendez-vous confirmé"
            body = f"Votre rendez-vous pour « {program.name} » est confirmé le {when_text}."
        elif v.status == "cancelled":
            kind, title = "appointment.cancelled_by_admin", "Rendez-vous annulé"
            body = f"Votre rendez-vous pour « {program.name} » du {when_text} a été annulé par l'administration."
        elif v.status == "completed":
            kind, title = "appointment.completed", "Rendez-vous terminé"
            body = f"Votre rendez-vous pour « {program.name} » du {when_text} est terminé."
        else:
            kind, title = "appointment.updated", "Rendez-vous mis à jour"
            body = f"Votre rendez-vous pour « {program.name} » a été mis à jour : {when_text}."
        notify(
            db,
            application.user_id,
            kind,
            title,
            body,
            link="application",
            application_id=application.id,
            appointment_id=appointment.id,
        )
    db.commit()
    db.refresh(appointment)
    return _admin_appointment_out(
        appointment, application, program, db.get(User, application.user_id)
    )


@app.put("/api/admin/appointments/{appointment_id}/reschedule")
def admin_propose_reschedule(
    appointment_id: int,
    v: RescheduleRequestIn,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Appointment, Application, Program)
        .join(Application, Appointment.application_id == Application.id)
        .join(Program, Application.program_id == Program.id)
        .filter(Appointment.id == appointment_id)
        .first()
    )
    if row is None:
        raise HTTPException(404, "Rendez-vous introuvable")
    appointment, application, program = row
    if u.role in ("academic_iit", "academic_isb"):
        expected = "IIT" if u.role == "academic_iit" else "ISB"
        if program.institution != expected:
            raise HTTPException(403, "Accès refusé à ce rendez-vous")
    if appointment.status in ("cancelled", "completed"):
        raise HTTPException(409, "Ce rendez-vous ne peut plus être modifié")
    appointment.proposed_at = validate_scheduled_at(v.scheduled_at)
    appointment.reschedule_note = (v.note or "").strip()
    notify(
        db,
        application.user_id,
        "appointment.reschedule_proposed",
        "Nouveau créneau proposé",
        f"L'administration vous propose un nouveau créneau le {format_when(appointment.proposed_at)}"
        + (f" pour « {program.name} »." if program else ".")
        + (f" Note : {appointment.reschedule_note}" if appointment.reschedule_note else ""),
        link="application",
        application_id=application.id,
        appointment_id=appointment.id,
    )
    db.commit()
    db.refresh(appointment)
    return _admin_appointment_out(
        appointment, application, program, db.get(User, application.user_id)
    )


def _iso_dt(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _equivalence_summary(db: Session, req: EquivalenceRequest) -> dict:
    program = db.get(Program, req.program_id)
    summary = req.analysis_summary or {}
    return {
        "id": req.id,
        "status": req.status,
        "status_label": EQUIVALENCE_STATUS_LABELS.get(req.status, req.status),
        "decision": req.decision,
        "decision_label": EQUIVALENCE_DECISION_LABELS.get(req.decision)
        if req.decision
        else None,
        "decision_comment": req.decision_comment or "",
        "admitted_level": req.admitted_level or "",
        "program": {
            "id": program.id,
            "name": program.name,
            "institution": program.institution,
        }
        if program
        else None,
        "origin_institution": req.origin_institution,
        "origin_program": req.origin_program,
        "origin_country": req.origin_country or "",
        "origin_level": req.origin_level or "",
        "requested_level": req.requested_level or "",
        "subject_count": db.query(EquivalenceSubject)
        .filter_by(request_id=req.id)
        .count(),
        "recognition_rate": summary.get("recognition_rate"),
        "submitted_at": _iso_dt(req.submitted_at),
        "created_at": _iso_dt(req.created_at),
        "updated_at": _iso_dt(req.updated_at),
    }


def _profile_out(profile: Optional[Profile]) -> Optional[dict]:
    if profile is None:
        return None
    data = {k: getattr(profile, k, None) for k in PROFILE_FIELDS}
    data["subject_grades"] = profile.subject_grades or {}
    return data


def _scoped_application_row(db: Session, u: User, application_id: int):
    row = (
        db.query(Application, Program)
        .join(Program, Application.program_id == Program.id)
        .filter(Application.id == application_id)
        .first()
    )
    if row is None:
        raise HTTPException(404, "Candidature introuvable")
    application, program = row
    if u.role in ("academic_iit", "academic_isb"):
        expected = "IIT" if u.role == "academic_iit" else "ISB"
        if program.institution != expected:
            raise HTTPException(403, "Accès refusé à cette candidature")
    return application, program


@app.get("/api/admin/applications/{application_id}")
def admin_application_detail(
    application_id: int,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    application, program = _scoped_application_row(db, u, application_id)
    appointment = db.query(Appointment).filter_by(application_id=application.id).first()
    quiz = quizzes_for_applications(db, [(application, program)]).get(application.id)
    candidate = db.get(User, application.user_id)
    profile = db.query(Profile).filter_by(user_id=application.user_id).first()
    eq_query = db.query(EquivalenceRequest).filter_by(user_id=application.user_id)
    if u.role in ("academic_iit", "academic_isb"):
        expected = "IIT" if u.role == "academic_iit" else "ISB"
        eq_query = eq_query.join(
            Program, EquivalenceRequest.program_id == Program.id
        ).filter(Program.institution == expected)
    equivalence_requests = eq_query.order_by(EquivalenceRequest.id.desc()).all()
    return {
        **application_out(application, program, appointment, quiz),
        "quiz": {**quiz_out(quiz), "report": quiz.report} if quiz else None,
        "candidate": {
            "id": candidate.id,
            "full_name": candidate.full_name,
            "email": candidate.email,
            "created_at": _iso_dt(candidate.created_at),
        }
        if candidate
        else None,
        "profile": _profile_out(profile),
        "equivalence_requests": [
            _equivalence_summary(db, req) for req in equivalence_requests
        ],
    }


@app.get("/api/dashboard")
def dashboard(u: User = Depends(staff), db: Session = Depends(get_db)):
    query = db.query(Application, Program).join(
        Program, Application.program_id == Program.id
    )
    if u.role in ("academic_iit", "academic_isb"):
        institution = "IIT" if u.role == "academic_iit" else "ISB"
        query = query.filter(Program.institution == institution)
    rows = query.order_by(Application.id.desc()).all()
    application_ids = [application.id for application, _program in rows]
    user_ids = {application.user_id for application, _program in rows}
    appointments = (
        {
            ap.application_id: ap
            for ap in db.query(Appointment)
            .filter(Appointment.application_id.in_(application_ids))
            .all()
        }
        if application_ids
        else {}
    )
    quizzes = quizzes_for_applications(db, rows)
    equivalence_by_user: dict[int, list[dict]] = {}
    if user_ids:
        eq_query = db.query(EquivalenceRequest).filter(
            EquivalenceRequest.user_id.in_(user_ids)
        )
        if u.role in ("academic_iit", "academic_isb"):
            expected = "IIT" if u.role == "academic_iit" else "ISB"
            eq_query = eq_query.join(
                Program, EquivalenceRequest.program_id == Program.id
            ).filter(Program.institution == expected)
        for req in eq_query.order_by(EquivalenceRequest.id.desc()).all():
            equivalence_by_user.setdefault(req.user_id, []).append(
                _equivalence_summary(db, req)
            )
    users = (
        {user.id: user for user in db.query(User).filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )
    items = []
    for application, program in rows:
        item = application_out(
            application,
            program,
            appointments.get(application.id),
            quizzes.get(application.id),
        )
        candidate = users.get(application.user_id)
        item["candidate_name"] = candidate.full_name if candidate else None
        item["candidate_email"] = candidate.email if candidate else None
        item["equivalence_requests"] = equivalence_by_user.get(
            application.user_id, []
        )
        items.append(item)
    appointment_statuses = {}
    for appointment in appointments.values():
        appointment_statuses[appointment.status] = (
            appointment_statuses.get(appointment.status, 0) + 1
        )
    return {
        "applications": items,
        "total_applications": len(items),
        "status_counts": {
            s: sum(application.status == s for application, _program in rows)
            for s in set(application.status for application, _program in rows)
        },
        "total_appointments": len(appointments),
        "appointment_counts": appointment_statuses,
    }


RagDepartment = Literal[tuple(department["key"] for department in DEPARTMENTS)]


class ProgramIn(InputModel):
    name: str = Field(min_length=2, max_length=200)
    institution: str = Field(pattern="^(IIT|ISB)$")
    category: str = Field(min_length=2, max_length=80)
    rag_dept: Optional[RagDepartment] = None
    description: str = Field(default="", max_length=10000)
    prerequisites: str = Field(default="", max_length=10000)
    outcomes: str = Field(default="", max_length=10000)
    published: bool = False
    accepted_bac_sections: list[BacSection] = Field(default_factory=list)
    min_average: Optional[Grade] = None
    key_subjects: list[Subject] = Field(default_factory=list)
    annual_tuition: Optional[float] = Field(default=None, ge=0)
    duration_years: Optional[int] = Field(default=None, ge=1, le=10)
    city: Optional[str] = Field(default="Sfax", max_length=80)
    learning_style: Optional[str] = Field(default="mixte", max_length=40)


def can_manage_program(u, institution):
    if u.role not in ("admin", "direction", "academic_iit", "academic_isb"):
        raise HTTPException(403, "Gestion des formations non autorisée")
    if u.role.startswith("academic_") and u.role != "academic_" + institution.lower():
        raise HTTPException(403, "Établissement non autorisé")


@app.get("/api/admin/programs")
def admin_programs(u: User = Depends(staff), db: Session = Depends(get_db)):
    if sync_filiere_programs(db):
        db.commit()
    query = db.query(Program)
    if u.role in ("academic_iit", "academic_isb"):
        query = query.filter_by(institution=u.role.split("_")[1].upper())
    return [program_out(p) for p in query.order_by(Program.id).all()]


@app.post("/api/admin/programs", status_code=201)
def create_program(
    v: ProgramIn, u: User = Depends(staff), db: Session = Depends(get_db)
):
    can_manage_program(u, v.institution)
    program = Program(**v.model_dump())
    db.add(program)
    db.commit()
    db.refresh(program)
    return program_out(program)


@app.put("/api/admin/programs/{program_id}")
def update_program(
    program_id: int,
    v: ProgramIn,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    program = db.get(Program, program_id)
    if not program:
        raise HTTPException(404, "Formation introuvable")
    can_manage_program(u, program.institution)
    can_manage_program(u, v.institution)
    values = v.model_dump()
    if "rag_dept" not in v.model_fields_set:
        values.pop("rag_dept")
    for field, value in values.items():
        setattr(program, field, value)
    db.commit()
    return program_out(program)


# ---------------------------------------------------------------------------
# RAG — Assistant IIT Sfax avec base de connaissances (ChromaDB + Ollama)
# ---------------------------------------------------------------------------


class RagChatIn(InputModel):
    message: str = Field(min_length=1, max_length=3000)
    conversation_id: Optional[int] = None


class RagHistoryIn(InputModel):
    sender: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=HISTORY_MESSAGE_CHARS)


class RagGuestChatIn(RagChatIn):
    history: list[RagHistoryIn] = Field(default_factory=list, max_length=HISTORY_MESSAGES)


@app.get("/api/rag/status")
def rag_status():
    """Vérifie si le service RAG (Ollama + ChromaDB) est disponible."""
    return get_rag_status()
@app.get("/api/rag/departments")
def rag_departments():
    return DEPARTMENTS


@app.get("/api/rag/documents")
def rag_documents():
    return list_rag_documents()


@app.get("/api/rag/documents/{document_id}/file")
def rag_document_file(document_id: str):
    path = (
        rag_document_path(int(document_id))
        if document_id.isdigit()
        else rag_document_path_by_name(document_id)
    )
    if path is None:
        raise HTTPException(404, "Document RAG introuvable")
    return FileResponse(path, media_type="application/pdf", filename=path.name)


def _answer_candidate_question(db: Session, profile: Optional[Profile], history: list[dict], question: str) -> dict:
    written, question = question, to_french(question)
    # Les règles lisent le français : les mots arabes connus sont remplacés.
    history = [
        {**message, "text": to_french(message["text"])} if message["sender"] == "user" else message for message in history
    ]
    user_messages = [message["text"] for message in history if message["sender"] == "user"]

    known, target = profile_from_text([*user_messages, question], profile)
    # Langue du message ; celle du profil s'il est trop court pour savoir.
    language = known.preferred_language = message_language(written, known.preferred_language or "fr")
    exclusions = conversation_exclusions([*user_messages, question])
    target = read_exclusions(target)[1]
    intro, asked = "", question
    if is_orientation_request(question) and asks_facts(question):
        # Question mixte : les règles donnent le conseil, les documents les faits.
        if target_tracks(target):
            intro = second_cycle_notice(known, target, language)
        else:
            name, intro = best_program_line(consult_published_programs(db, known, exclusions), language)
            asked = f"{question} (formation concernée : {name})" if name else question

    # L'agent reconnaît lui-même un conseil ; il demande alors leur décision aux règles.
    result = rag_answer(
        asked, language=language, history=history, profile=known,
        decide=lambda text: decide_orientation(db, known, text, user_messages, exclusions),
    )
    if result["mode"] == "rag_error":
        # Sans modèle, les règles répondent seules aux demandes de conseil.
        return answer_orientation_request(db, profile, written, user_messages) or result
    notice = grades_notice(profile, known, language) if intro or result["mode"] == "orientation" else ""
    return {**result, "reply": "\n".join(filter(None, (intro, result["reply"], notice)))}


@app.post("/api/rag/chat")
def rag_chat(
    v: RagChatIn,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """
    Endpoint de chat RAG pour les utilisateurs connectés.
    Consulte le catalogue pour l’orientation et le RAG pour les questions documentaires.
    La conversation est sauvegardée en base.
    """
    # Créer ou récupérer la conversation
    c = (
        owned(db, Conversation, v.conversation_id, u)
        if v.conversation_id
        else Conversation(user_id=u.id)
    )

    profile = ensure_profile(db, u)
    t0 = time.perf_counter()
    history_rows: list[tuple[str, str]] = []
    if c.id is not None:
        recent = (
            db.query(Message.sender, Message.text)
            .filter_by(conversation_id=c.id)
            .order_by(Message.id.desc())
            .limit(HISTORY_MESSAGES)
            .all()
        )
        history_rows = [(sender, text) for sender, text in reversed(recent)]
    action_result = handle_candidate_action(db, u, v.message, history_rows)
    if action_result is not None:
        result = action_result
    else:
        history = [{"sender": sender, "text": text} for sender, text in history_rows]
        result = _answer_candidate_question(db, profile, history, v.message)
    gen_sec = round(time.perf_counter() - t0, 1)

    # Sauvegarder dans la conversation
    if c.id is None:
        db.add(c)
        db.flush()
    db.add(Message(conversation_id=c.id, sender="user", text=v.message))
    db.add(
        Message(
            conversation_id=c.id,
            sender="assistant",
            text=result["reply"],
            generation_seconds=gen_sec,
        )
    )
    db.commit()

    return {
        "conversation_id": c.id,
        "reply": result["reply"],
        "sources": result["sources"],
        "steps": result.get("steps", []),
        "mode": result["mode"],
        "action": result.get("action"),
        "generation_seconds": gen_sec,
    }


@app.post("/api/speech/transcribe")
def transcribe_speech(file: UploadFile = File(...), u: User = Depends(current_user)):
    """Transcrit une question dictée ; l'enregistrement n'est pas conservé."""
    try:
        return transcribe(file.file.read(MAX_AUDIO_BYTES + 1))
    except SpeechError as exc:
        raise HTTPException(exc.status, exc.detail) from exc


@app.post("/api/rag/chat/guest")
def rag_chat_guest(v: RagGuestChatIn, db: Session = Depends(get_db)):
    """
    Endpoint RAG pour les visiteurs non connectés (pas de sauvegarde en DB).
    """
    t0 = time.perf_counter()
    result = _answer_candidate_question(
        db, None, [message.model_dump() for message in v.history], v.message
    )
    gen_sec = round(time.perf_counter() - t0, 1)
    return {
        "reply": result["reply"],
        "sources": result["sources"],
        "steps": result.get("steps", []),
        "mode": result["mode"],
        "generation_seconds": gen_sec,
    }


@app.post("/api/rag/rebuild")
def rag_rebuild(u: User = Depends(staff)):
    """
    Reconstruit l'index vectoriel depuis le PDF source.
    Réservé aux administrateurs.
    """
    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Reconstruction de l'index réservée aux administrateurs")
    result = rebuild_index()
    if not result["success"]:
        raise HTTPException(500, f"Échec de la reconstruction : {result.get('error')}")
    return {"message": "Index RAG reconstruit avec succès", **result}


# ---------------------------------------------------------------------------
# SA-56 / SA-58 — Évaluation de la qualité du système RAG
# Les questions sont dans backend/data/rag_eval_questions.json (SA-57 ✅ fait)
# ---------------------------------------------------------------------------

import unicodedata as _unicodedata  # noqa: E402

def _normalize_text(text: str) -> str:
    """Normalise le texte pour la comparaison de mots-clés (minuscule, sans accents)."""
    return "".join(
        c for c in _unicodedata.normalize("NFKD", text.lower())
        if not _unicodedata.combining(c)
    )


@app.post("/api/rag/eval")
def rag_eval(u: User = Depends(staff)):
    """
    SA-56 / SA-58 — Lance l'évaluation automatique du RAG sur les 15 questions
    préparées dans rag_eval_questions.json (SA-57).

    Pour chaque question :
    - Appelle rag_answer()
    - Vérifie la présence des mots-clés attendus dans la réponse
    - Calcule un score 0–100 par question
    - Retourne un rapport global avec recommandations
    """
    import json as _json
    from pathlib import Path as _P

    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Évaluation réservée aux administrateurs")

    # Charger les questions (SA-57 — déjà fait)
    questions_path = _P(__file__).resolve().parents[1] / "data" / "rag_eval_questions.json"
    if not questions_path.exists():
        raise HTTPException(500, "Fichier rag_eval_questions.json introuvable dans backend/data/")

    with open(questions_path, encoding="utf-8") as f:
        questions = _json.load(f)

    results = []
    total_score = 0
    categories_scores: dict[str, list[float]] = {}

    for q in questions:
        q_id = q["id"]
        question_text = q["question"]
        keywords = q.get("keywords", [])
        categorie = q.get("categorie", "Général")

        # Appel RAG
        try:
            rag_result = rag_answer(question_text, language="fr")
            reply = rag_result.get("reply", "")
            sources = rag_result.get("sources", [])
            mode = rag_result.get("mode", "")
        except Exception:
            reply = ""
            sources = []
            mode = "error"

        # Scoring basé sur les mots-clés attendus
        reply_normalized = _normalize_text(reply)
        found = [kw for kw in keywords if _normalize_text(kw) in reply_normalized]
        missing = [kw for kw in keywords if _normalize_text(kw) not in reply_normalized]

        # Score = % de mots-clés trouvés + bonus si au moins 1 source citée
        kw_score = round((len(found) / len(keywords)) * 85) if keywords else 0
        source_bonus = 15 if sources else 0
        score = min(100, kw_score + source_bonus)

        # Pénalité si RAG indisponible
        if mode in ("rag_error", "error"):
            score = 0

        total_score += score
        categories_scores.setdefault(categorie, []).append(score)

        results.append({
            "id": q_id,
            "categorie": categorie,
            "question": question_text,
            "score": score,
            "keywords_found": found,
            "keywords_missing": missing,
            "sources_count": len(sources),
            "mode": mode,
            "reponse_extrait": reply[:200] + ("…" if len(reply) > 200 else ""),
        })

    # Score global
    score_global = round(total_score / len(questions)) if questions else 0

    # Score par catégorie
    scores_par_categorie = {
        cat: round(sum(scores) / len(scores))
        for cat, scores in categories_scores.items()
    }

    # Recommandations automatiques
    recommandations = []
    if score_global >= 80:
        recommandations.append("✅ Système RAG de bonne qualité. Prêt pour la production.")
    elif score_global >= 60:
        recommandations.append("⚠️ Qualité acceptable. Quelques documents sources à améliorer.")
    else:
        recommandations.append("❌ Qualité insuffisante. Vérifiez les documents source et les paramètres RAG (K_SEARCH, N_CONTEXT).")

    # Identifier les catégories faibles
    for cat, score in scores_par_categorie.items():
        if score < 50:
            recommandations.append(f"⚠️ Catégorie '{cat}' : score faible ({score}/100). Ajoutez des documents sur ce sujet.")

    # Identifier les questions en échec
    failed = [r for r in results if r["score"] < 40]
    if failed:
        ids = ", ".join(r["id"] for r in failed)
        recommandations.append(f"❌ Questions à revoir : {ids}")

    return {
        "score_global": score_global,
        "total_questions": len(questions),
        "scores_par_categorie": scores_par_categorie,
        "recommandations": recommandations,
        "questions": results,
        # Rappel : les questions ont été préparées dans le cadre de SA-57
        "source_questions": "rag_eval_questions.json (SA-57)",
    }


# ---------------------------------------------------------------------------
# ADMIN — Filières, Options, Documents RAG (SA-39 → SA-46)
# ---------------------------------------------------------------------------

from .models import Filiere, FiliereOption, RagDocument  # noqa: E402


def _sync_rag_index(
    doc_id: Optional[int] = None,
    operation: str = "create",
    document_name: Optional[str] = None,
) -> None:
    """
    SA-47 — Synchronisation automatique PostgreSQL ↔ ChromaDB (incrémentale).

    - operation='create' ou 'update' : indexe seulement le document concerné
    - operation='delete'             : supprime les vecteurs du document
    - operation='rebuild'            : rebuild complet (fallback)
    """
    logger = logging.getLogger(__name__)
    with SessionLocal() as db:
        try:
            # Marquer "en cours" si on connaît le doc
            if doc_id and operation != "delete":
                doc = db.get(RagDocument, doc_id)
                if doc:
                    doc.statut = "en cours"
                    db.commit()

            # ── Suppression des vecteurs (Lacune 3) ──
            if operation == "delete" and doc_id:
                result_remove = rag_remove_document(
                    doc_id, "fichier", document_name=document_name
                )
                rag_remove_document(doc_id, "texte")
                logger.info(
                    "SA-47: Vecteurs supprimés pour doc_id=%s — %s chunks retirés",
                    doc_id, result_remove.get("removed", 0)
                )
                return

            # ── Indexation incrémentale (Lacune 1 + 2) ──
            if doc_id and operation in ("create", "update"):
                doc = db.get(RagDocument, doc_id)
                if not doc:
                    logger.warning("SA-47: doc_id=%s introuvable", doc_id)
                    return

                if doc.doc_type == "texte" and doc.contenu:
                    # Lacune 2 — Indexer le texte libre directement
                    filiere = db.get(Filiere, doc.filiere_id) if doc.filiere_id else None
                    dept_key = department_for_document(
                        filiere_slug=filiere.slug if filiere else None
                    )

                    result = rag_index_text(
                        doc_id=doc.id,
                        titre=doc.titre,
                        contenu=doc.contenu,
                        categorie=doc.categorie or "",
                        dept_key=dept_key,
                        source_url=doc.source_url or "",
                    )

                elif doc.doc_type == "fichier" and doc.file_path:
                    # Lacune 1 — Indexer seulement ce fichier PDF
                    from pathlib import Path as _P
                    pdf_path = _P(doc.file_path)
                    if not pdf_path.exists():
                        # Essayer la reconstruction globale si fichier absent
                        result = rebuild_index()
                    else:
                        filiere = db.get(Filiere, doc.filiere_id) if doc.filiere_id else None
                        dept_key = department_for_document(
                            file_name=pdf_path.name,
                            filiere_slug=filiere.slug if filiere else None,
                        )

                        result = rag_index_document(
                            pdf_path=str(pdf_path),
                            dept_key=dept_key,
                            file_name=pdf_path.name,
                        )
                else:
                    # Fallback : rebuild global
                    result = rebuild_index()

                success = result.get("success", False)
                doc.statut = "indexé" if success else "erreur"
                db.commit()

                logger.info(
                    "SA-47: Sync incrémentale %s doc_id=%s — added=%s updated=%s success=%s",
                    doc.doc_type, doc_id,
                    result.get("added", "?"), result.get("updated", "?"), success
                )
                return

            # ── Fallback rebuild global ──
            result = rebuild_index()
            if doc_id:
                doc = db.get(RagDocument, doc_id)
                if doc:
                    doc.statut = "indexé" if result.get("success") else "erreur"
                    db.commit()
            logger.info("SA-47: Rebuild global — chunks=%s", result.get("chunks", "?"))

        except Exception as exc:
            logger.exception("SA-47: Erreur sync RAG doc_id=%s : %s", doc_id, exc)
            if doc_id:
                try:
                    doc = db.get(RagDocument, doc_id)
                    if doc:
                        doc.statut = "erreur"
                        db.commit()
                except Exception:
                    pass


def _filiere_out(f: Filiere, db: Session) -> dict:
    opt_count = db.query(FiliereOption.id).filter_by(filiere_id=f.id).count()
    doc_count = db.query(RagDocument.id).filter_by(filiere_id=f.id).count()
    return {
        "id": f.id, "slug": f.slug, "label": f.label,
        "etablissement": f.etablissement, "description": f.description,
        "niveau": f.niveau, "option_count": opt_count, "doc_count": doc_count,
        "created_at": f.created_at.isoformat() if f.created_at else None,
    }


def _option_out(o: FiliereOption) -> dict:
    return {
        "id": o.id, "filiere_id": o.filiere_id, "parent_id": o.parent_id,
        "kind": o.kind or "option", "slug": o.slug,
        "label": o.label, "description": o.description,
        "created_at": o.created_at.isoformat() if o.created_at else None,
    }


@app.get("/api/program-catalogue")
def program_catalogue(db: Session = Depends(get_db)):
    """Expose the admin-managed filière hierarchy to candidate navigation."""
    filieres = db.query(Filiere).order_by(Filiere.label).all()
    options = (
        db.query(FiliereOption)
        .order_by(FiliereOption.label)
        .all()
    )
    by_filiere: dict[int, list[FiliereOption]] = {}
    for option in options:
        by_filiere.setdefault(option.filiere_id, []).append(option)

    catalogue = []
    for filiere in filieres:
        filiere_options = by_filiere.get(filiere.id, [])
        orientations = [
            {
                **_option_out(orientation),
                "options": [
                    _option_out(option)
                    for option in filiere_options
                    if option.parent_id == orientation.id
                ],
            }
            for orientation in filiere_options
            if orientation.kind == "orientation" and orientation.parent_id is None
        ]
        catalogue.append({
            "id": filiere.id,
            "slug": filiere.slug,
            "label": filiere.label,
            "etablissement": filiere.etablissement,
            "niveau": filiere.niveau,
            "description": filiere.description,
            "orientations": orientations,
            "options": [
                _option_out(option)
                for option in filiere_options
                if option.kind != "orientation" and option.parent_id is None
            ],
        })
    return catalogue


def _doc_out(d: RagDocument) -> dict:
    from .database import SessionLocal
    filiere_slug = option_slug = None
    with SessionLocal() as s:
        if d.filiere_id:
            f = s.get(Filiere, d.filiere_id)
            filiere_slug = f.slug if f else None
        if d.option_id:
            o = s.get(FiliereOption, d.option_id)
            option_slug = o.slug if o else None
    return {
        "id": d.id, "filiere_id": d.filiere_id, "option_id": d.option_id,
        "titre": d.titre, "categorie": d.categorie, "source_url": d.source_url,
        "doc_type": d.doc_type, "statut": d.statut, "extrait": d.extrait,
        "filiere": filiere_slug, "option": option_slug,
        "date_ajout": d.created_at.date().isoformat() if d.created_at else None,
        "download_url": f"/api/admin/rag/documents/{d.id}/file" if d.file_path or d.file_content else None,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }


# ── Filières ────────────────────────────────────────────────────────────────

class FiliereIn(InputModel):
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[\w\-]+$")
    label: str = Field(min_length=2, max_length=200)
    etablissement: str = Field(default="IIT", pattern=r"^(IIT|ISB|ISA|2I2S)$")
    description: str = Field(default="", max_length=2000)
    niveau: str = Field(default="", max_length=80)


@app.get("/api/admin/filieres")
def list_filieres(u: User = Depends(staff), db: Session = Depends(get_db)):
    """Liste toutes les filières avec compteurs."""
    filieres = db.query(Filiere).order_by(Filiere.label).all()
    return [_filiere_out(f, db) for f in filieres]


@app.get("/api/admin/filieres/{filiere_id}")
def get_filiere(filiere_id: int, u: User = Depends(staff), db: Session = Depends(get_db)):
    f = db.get(Filiere, filiere_id)
    if not f:
        raise HTTPException(404, "Filière introuvable")
    return _filiere_out(f, db)


@app.post("/api/admin/filieres", status_code=201)
def create_filiere(v: FiliereIn, u: User = Depends(staff), db: Session = Depends(get_db)):
    """Crée une nouvelle filière et le programme publié correspondant."""
    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Réservé aux administrateurs")
    if db.query(Filiere).filter_by(slug=v.slug).first():
        raise HTTPException(409, "Une filière avec ce slug existe déjà")
    f = Filiere(**v.model_dump())
    db.add(f)
    db.flush()
    sync_filiere_programs(db)
    db.commit()
    db.refresh(f)
    return _filiere_out(f, db)


@app.put("/api/admin/filieres/{filiere_id}")
def update_filiere(
    filiere_id: int, v: FiliereIn,
    u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Met à jour une filière et le programme publié correspondant."""
    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Réservé aux administrateurs")
    f = db.get(Filiere, filiere_id)
    if not f:
        raise HTTPException(404, "Filière introuvable")
    # Si slug change, vérifier unicité
    if v.slug != f.slug and db.query(Filiere).filter_by(slug=v.slug).first():
        raise HTTPException(409, "Slug déjà utilisé")
    for field, value in v.model_dump().items():
        setattr(f, field, value)
    db.flush()
    sync_filiere_programs(db)
    db.commit()
    db.refresh(f)
    return _filiere_out(f, db)


@app.delete("/api/admin/filieres/{filiere_ref}", status_code=204)
def delete_filiere(
    filiere_ref: str,
    cascade: bool = False,
    u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Supprime une filière, par id numérique ou par slug."""
    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Réservé aux administrateurs")
    f = (
        db.get(Filiere, int(filiere_ref))
        if filiere_ref.isdigit()
        else db.query(Filiere).filter_by(slug=filiere_ref).first()
    )
    if not f:
        raise HTTPException(404, "Filière introuvable")
    opt_count = db.query(FiliereOption.id).filter_by(filiere_id=f.id).count()
    doc_count = db.query(RagDocument.id).filter_by(filiere_id=f.id).count()
    if (opt_count or doc_count) and not cascade:
        raise HTTPException(
            409,
            f"Cette filière contient {opt_count} option(s) et {doc_count} document(s). "
            "Utilisez ?cascade=true pour tout supprimer."
        )
    if cascade:
        documents = db.query(RagDocument).filter_by(filiere_id=f.id).all()
        for document in documents:
            path = _document_file_path(document)
            if path and path.is_file():
                path.unlink()
        db.query(RagDocument).filter_by(filiere_id=f.id).delete()
        db.query(FiliereOption).filter_by(filiere_id=f.id).delete()
    linked_program = db.query(Program).filter_by(filiere_id=f.id).first()
    if linked_program is not None:
        in_use = (
            db.query(Application.id)
            .filter_by(program_id=linked_program.id)
            .first()
            or db.query(EquivalenceRequest.id)
            .filter_by(program_id=linked_program.id)
            .first()
        )
        if in_use:
            # Conserve l'historique des dossiers mais retire la formation des listes.
            linked_program.filiere_id = None
            linked_program.published = False
        else:
            db.delete(linked_program)
    db.delete(f)
    db.commit()


# ── Options ─────────────────────────────────────────────────────────────────

class OptionIn(InputModel):
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[\w\-]+$")
    label: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    kind: Optional[Literal["orientation", "option"]] = None
    parent_id: Optional[int] = None


def _validate_option_parent(
    db: Session, filiere_id: int, kind: str, parent_id: Optional[int]
) -> None:
    if kind == "orientation" and parent_id is not None:
        raise HTTPException(422, "Une orientation doit être directement rattachée à une filière")
    if parent_id is None:
        return
    parent = db.get(FiliereOption, parent_id)
    if not parent or parent.filiere_id != filiere_id or parent.kind != "orientation":
        raise HTTPException(422, "Une option doit être rattachée à une orientation de la même filière")


@app.get("/api/admin/filieres/{filiere_id}/options")
def list_options(
    filiere_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Liste les options d'une filière."""
    if not db.get(Filiere, filiere_id):
        raise HTTPException(404, "Filière introuvable")
    opts = db.query(FiliereOption).filter_by(filiere_id=filiere_id).order_by(FiliereOption.label).all()
    return [_option_out(o) for o in opts]


@app.post("/api/admin/filieres/{filiere_id}/options", status_code=201)
def create_option(
    filiere_id: int, v: OptionIn,
    u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Ajoute une orientation ou une option à une filière."""
    if not db.get(Filiere, filiere_id):
        raise HTTPException(404, "Filière introuvable")
    if db.query(FiliereOption).filter_by(filiere_id=filiere_id, slug=v.slug).first():
        raise HTTPException(409, "Une orientation ou option avec ce slug existe déjà dans cette filière")
    payload = v.model_dump(exclude={"kind", "parent_id"})
    kind = v.kind or "option"
    _validate_option_parent(db, filiere_id, kind, v.parent_id)
    o = FiliereOption(
        filiere_id=filiere_id,
        kind=kind,
        parent_id=v.parent_id,
        **payload,
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return _option_out(o)


@app.put("/api/admin/options/{option_id}")
def update_option(
    option_id: int, v: OptionIn,
    u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Met à jour une option."""
    o = db.get(FiliereOption, option_id)
    if not o:
        raise HTTPException(404, "Option introuvable")
    payload = v.model_dump(exclude_unset=True)
    kind = payload.get("kind") or o.kind or "option"
    parent_id = payload.get("parent_id", o.parent_id)
    _validate_option_parent(db, o.filiere_id, kind, parent_id)
    if kind != "orientation" and db.query(FiliereOption.id).filter_by(parent_id=o.id).count():
        raise HTTPException(409, "Une orientation contenant des options ne peut pas devenir une option")
    if "kind" in payload:
        payload["kind"] = kind
    for field, value in payload.items():
        setattr(o, field, value)
    db.commit()
    return _option_out(o)


@app.delete("/api/admin/options/{option_id}", status_code=204)
def delete_option(
    option_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Supprime une option."""
    o = db.get(FiliereOption, option_id)
    if not o:
        raise HTTPException(404, "Option introuvable")
    to_delete = [o]
    pending = [o.id]
    while pending:
        child_ids = [
            row[0]
            for row in db.query(FiliereOption.id)
            .filter(FiliereOption.parent_id.in_(pending))
            .all()
        ]
        if not child_ids:
            break
        pending = child_ids
        to_delete.extend(db.query(FiliereOption).filter(FiliereOption.id.in_(child_ids)).all())
    delete_ids = [item.id for item in to_delete]
    db.query(RagDocument).filter(RagDocument.option_id.in_(delete_ids)).update(
        {"option_id": None}, synchronize_session=False
    )
    for item in reversed(to_delete):
        db.delete(item)
    db.commit()


# ── Documents RAG ────────────────────────────────────────────────────────────


def _store_uploaded_file(
    filename: str, content: bytes, filiere_slug: str, doc_title: Optional[str] = None
) -> tuple[str, Path, bytes]:
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".docx", ".txt"):
        raise HTTPException(422, "Formats acceptés : PDF, DOCX, TXT")
    if suffix == ".pdf" and b"%PDF-" not in content[:1024]:
        raise HTTPException(422, "Le fichier ne semble pas être un PDF valide")
    stem = re.sub(r"[^\w-]", "_", Path(filename).stem).strip("._")[:160] or "document"
    folder = RAG_DOCS_ROOT / filiere_slug
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{stem}-{uuid4().hex[:12]}.pdf"

    # Keep a numeric prefix so agentic_rag.list_documents can recognize the PDF.
    if not re.match(r"^\d+_", target.name):
        raise HTTPException(
            422,
            "Nom de fichier incompatible avec le RAG : le nom doit commencer par "
            "un préfixe numérique suivi de `_` (ex. `12_ISB_Marketing.pdf`) "
            "pour que agentic_rag indexe le document.",
        )

    try:
        from .converter_iit import convert_and_standardize_file
        final_content = convert_and_standardize_file(
            filename=filename,
            content=content,
            target_pdf_path=target,
            doc_title=doc_title,
        )
    except Exception as e:
        # Plus de repli silencieux vers l'original NON converti : on ne stocke
        # jamais un PDF qu'agentic_rag ne saura pas découper.
        if target.exists():
            target.unlink(missing_ok=True)
        raise HTTPException(422, f"Erreur lors de la conversion du document au format standard IIT : {e}")

    return str(target.relative_to(DATA_DIR)), target, final_content


def _document_file_path(doc: RagDocument) -> Optional[Path]:
    if not doc.file_path:
        return None
    stored = Path(doc.file_path)
    candidate = stored if stored.is_absolute() else DATA_DIR / stored
    try:
        candidate.resolve().relative_to(DATA_DIR.resolve())
    except ValueError:
        raise HTTPException(404, "Fichier introuvable")
    return candidate


def _restore_missing_rag_documents(db: Session) -> int:
    """Restore missing RAG files from their PostgreSQL binary copies."""
    restored = 0
    documents = (
        db.query(RagDocument)
        .filter(
            RagDocument.doc_type == "fichier",
            RagDocument.file_path.isnot(None),
            RagDocument.file_content.isnot(None),
        )
        .yield_per(100)
    )
    for document in documents:
        path = _document_file_path(document)
        if path is None or path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(document.file_content)
        restored += 1
    if restored:
        logging.getLogger(__name__).info(
            "Restored %s missing RAG document file(s) from PostgreSQL", restored
        )
    return restored


@app.get("/api/admin/rag/documents")
def list_admin_rag_documents(
    filiere_id: Optional[int] = None,
    option_id: Optional[int] = None,
    categorie: Optional[str] = None,
    q: Optional[str] = None,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    """Liste les documents RAG avec filtres optionnels."""
    query = db.query(RagDocument)
    if filiere_id:
        query = query.filter(RagDocument.filiere_id == filiere_id)
    if option_id:
        query = query.filter(RagDocument.option_id == option_id)
    if categorie:
        query = query.filter(RagDocument.categorie == categorie)
    if q:
        query = query.filter(RagDocument.titre.ilike(f"%{q}%"))
    docs = query.order_by(RagDocument.created_at.desc()).all()
    return [_doc_out(d) for d in docs]


@app.get("/api/admin/rag/documents/{doc_id}")
def get_rag_document(doc_id: int, u: User = Depends(staff), db: Session = Depends(get_db)):
    doc = db.get(RagDocument, doc_id)
    if not doc:
        raise HTTPException(404, "Document introuvable")
    return _doc_out(doc)


@app.get("/api/admin/rag/documents/{doc_id}/file")
def download_rag_document(doc_id: int, u: User = Depends(staff), db: Session = Depends(get_db)):
    doc = db.get(RagDocument, doc_id)
    if not doc:
        raise HTTPException(404, "Document introuvable")
    filename = Path(doc.extrait or f"{doc.titre}.pdf").name
    media_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    path = _document_file_path(doc)
    if path and path.is_file():
        return FileResponse(path, media_type=media_type, filename=filename)
    if doc.file_content:
        return Response(
            content=doc.file_content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    raise HTTPException(404, "Fichier PDF introuvable")


@app.post("/api/admin/rag/documents", status_code=201)
async def create_rag_document(
    background_tasks: BackgroundTasks,
    titre: str = Form(...),
    categorie: str = Form(default=""),
    source_url: str = Form(default=""),
    filiere_id: Optional[int] = Form(default=None),
    option_id: Optional[int] = Form(default=None),
    contenu: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    """Crée un document RAG (fichier ou texte libre) et déclenche la sync vectorielle (SA-47)."""
    if u.role not in ("admin", "direction", "academic_iit", "academic_isb"):
        raise HTTPException(403, "Non autorisé")

    doc_type = "fichier" if file else "texte"
    file_path_str = None
    stored_path = None
    file_content = None
    extrait = ""
    filiere = db.get(Filiere, filiere_id) if filiere_id else None

    if filiere_id and filiere is None:
        raise HTTPException(404, "Filière introuvable")
    if option_id:
        option = db.get(FiliereOption, option_id)
        if not option or not filiere or option.filiere_id != filiere.id:
            raise HTTPException(422, "L'option ne correspond pas à la filière sélectionnée")

    if file:
        if not filiere:
            raise HTTPException(422, "La filière est obligatoire pour un fichier")
        content = await file.read()
        if not content:
            raise HTTPException(422, "Le fichier est vide")
        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(413, "Fichier trop volumineux (50 MB max)")
        file_path_str, stored_path, file_content = _store_uploaded_file(
            file.filename or "document.pdf", content, filiere.slug, doc_title=titre
        )
        extrait = Path(file_path_str).name
        if not titre.strip():
            titre = Path(file.filename or "document.pdf").stem
    elif contenu:
        extrait = contenu[:200]
    else:
        raise HTTPException(422, "Fournir un fichier ou un contenu texte")

    doc = RagDocument(
        filiere_id=filiere_id, option_id=option_id,
        titre=titre, categorie=categorie, source_url=source_url,
        doc_type=doc_type, file_path=file_path_str, file_content=file_content,
        contenu=contenu, extrait=extrait, statut="pending",
    )
    try:
        db.add(doc)
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        if stored_path and stored_path.exists():
            stored_path.unlink()
        raise

    # SA-47 — Synchronisation automatique PostgreSQL ↔ ChromaDB en arrière-plan
    background_tasks.add_task(_sync_rag_index, doc.id, "create")

    return _doc_out(doc)


@app.put("/api/admin/rag/documents/{doc_id}")
async def update_rag_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    titre: str = Form(..., min_length=1, max_length=300),
    categorie: str = Form(default="", max_length=80),
    source_url: str = Form(default="", max_length=500),
    filiere_id: Optional[int] = Form(default=None),
    option_id: Optional[int] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Met à jour les métadonnées et, si fourni, le fichier d'un document RAG (SA-47)."""
    doc = db.get(RagDocument, doc_id)
    if not doc:
        raise HTTPException(404, "Document introuvable")
    titre = titre.strip()
    if not titre:
        raise HTTPException(422, "Le titre est requis")
    if filiere_id is not None and not db.get(Filiere, filiere_id):
        raise HTTPException(404, "Filière introuvable")
    if option_id is not None:
        option = db.get(FiliereOption, option_id)
        if not option:
            raise HTTPException(404, "Option introuvable")
        if filiere_id is None or option.filiere_id != filiere_id:
            raise HTTPException(422, "L'option doit appartenir à la filière sélectionnée")

    doc.titre = titre
    doc.categorie = categorie
    doc.source_url = source_url
    doc.filiere_id = filiere_id
    doc.option_id = option_id

    old_path = None
    stored_path = None
    if file:
        filiere = db.get(Filiere, filiere_id) if filiere_id else None
        if not filiere:
            raise HTTPException(422, "La filière est obligatoire pour remplacer le fichier")
        content = await file.read()
        if not content:
            raise HTTPException(422, "Le fichier est vide")
        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(413, "Fichier trop volumineux (50 MB max)")
        old_path = _document_file_path(doc)
        file_path_str, stored_path, file_content = _store_uploaded_file(
            file.filename or "document.pdf", content, filiere.slug, doc_title=titre
        )
        doc.file_path = file_path_str
        doc.file_content = file_content
        doc.contenu = None
        doc.doc_type = "fichier"
        doc.extrait = Path(file_path_str).name
        doc.statut = "pending"

    try:
        db.commit()
    except Exception:
        db.rollback()
        if stored_path and stored_path.exists():
            stored_path.unlink()
        raise

    if old_path and old_path != stored_path and old_path.is_file():
        try:
            old_path.unlink()
        except OSError:
            logging.getLogger(__name__).exception(
                "Unable to remove replaced RAG document file %s", old_path
            )

    # SA-47 — Sync auto si le fichier a changé
    if file:
        background_tasks.add_task(_sync_rag_index, doc.id, "update")

    return _doc_out(doc)


@app.delete("/api/admin/rag/documents/{doc_id}", status_code=204)
def delete_rag_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Supprime un document RAG, son fichier et le retire de ChromaDB (SA-47)."""
    if u.role not in ("admin", "direction", "academic_iit", "academic_isb"):
        raise HTTPException(403, "Non autorisé")
    doc = db.get(RagDocument, doc_id)
    if not doc:
        raise HTTPException(404, "Document introuvable")
    path = _document_file_path(doc)
    if path and path.is_file():
        path.unlink()
    document_name = Path(doc.file_path).name if doc.doc_type == "fichier" and doc.file_path else None
    db.delete(doc)
    db.commit()
    # SA-47 — Rebuild pour retirer les vecteurs du document supprimé
    background_tasks.add_task(_sync_rag_index, doc_id, "delete", document_name)


@app.post("/api/admin/rag/documents/{doc_id}/reindex")
def reindex_document(
    doc_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    """Marque un document pour réindexation et reconstruit l'index RAG global."""
    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Réservé aux administrateurs")
    doc = db.get(RagDocument, doc_id)
    if not doc:
        raise HTTPException(404, "Document introuvable")
    doc.statut = "en cours"
    db.commit()
    result = rebuild_index()
    doc.statut = "indexé" if result.get("success") else "erreur"
    db.commit()
    return {"message": f"Document '{doc.titre}' réindexé.", "statut": doc.statut}


# ── Statistiques admin ───────────────────────────────────────────────────────

@app.get("/api/admin/stats")
def admin_stats(u: User = Depends(staff), db: Session = Depends(get_db)):
    """Statistiques globales pour le dashboard admin."""
    return {
        "filieres": db.query(Filiere).count(),
        "options": db.query(FiliereOption).count(),
        "documents": db.query(RagDocument).count(),
        "documents_par_filiere": [
            {
                "filiere": f.label,
                "count": db.query(RagDocument).filter_by(filiere_id=f.id).count()
            }
            for f in db.query(Filiere).all()
        ],
        "statuts": {
            s: db.query(RagDocument).filter_by(statut=s).count()
            for s in ("pending", "indexé", "en cours", "erreur")
        }
    }


# ── Documents RAG par slug (contrat du frontend admin) ───────────────────────


def _filiere_by_slug(db: Session, slug: str) -> Filiere:
    f = db.query(Filiere).filter_by(slug=slug).first()
    if not f:
        raise HTTPException(404, "Filière introuvable")
    return f


@app.get("/api/admin/filieres/{slug}/docs")
def filiere_docs_by_slug(
    slug: str, u: User = Depends(staff), db: Session = Depends(get_db)
):
    f = _filiere_by_slug(db, slug)
    docs = (
        db.query(RagDocument)
        .filter_by(filiere_id=f.id)
        .order_by(RagDocument.created_at.desc())
        .all()
    )
    return [_doc_out(d) for d in docs]


@app.post("/api/admin/filieres/{slug}/docs", status_code=201)
async def upload_filiere_doc(
    slug: str,
    file: UploadFile = File(...),
    option_id: Optional[int] = Form(default=None),
    u: User = Depends(staff), db: Session = Depends(get_db),
):
    if u.role not in ("admin", "direction", "academic_iit", "academic_isb"):
        raise HTTPException(403, "Non autorisé")
    f = _filiere_by_slug(db, slug)
    fname = file.filename or "document.pdf"
    if not fname.lower().endswith((".pdf", ".docx", ".txt")):
        raise HTTPException(422, "Formats acceptés : PDF, DOCX, TXT")
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(413, "Fichier trop volumineux (50 MB max)")
    if option_id:
        option = db.get(FiliereOption, option_id)
        if not option or option.filiere_id != f.id:
            raise HTTPException(422, "L'option ne correspond pas à cette filière")
    stored_path = None
    file_path, stored_path, file_content = _store_uploaded_file(fname, content, f.slug)
    doc = RagDocument(
        filiere_id=f.id, option_id=option_id, titre=Path(fname).stem,
        doc_type="fichier", file_path=file_path, file_content=file_content,
        extrait=Path(file_path).name, statut="pending",
    )
    try:
        db.add(doc)
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        if stored_path.exists():
            stored_path.unlink()
        raise
    return _doc_out(doc)


@app.delete("/api/admin/filieres/{slug}/docs/{filename}", status_code=204)
def delete_filiere_doc(
    slug: str, filename: str,
    u: User = Depends(staff), db: Session = Depends(get_db),
):
    if u.role not in ("admin", "direction", "academic_iit", "academic_isb"):
        raise HTTPException(403, "Non autorisé")
    f = _filiere_by_slug(db, slug)
    doc = (
        db.query(RagDocument)
        .filter_by(filiere_id=f.id, extrait=filename)
        .first()
    )
    if not doc:
        raise HTTPException(404, "Document introuvable")
    path = _document_file_path(doc)
    if path and path.is_file():
        path.unlink()
    db.delete(doc)
    db.commit()


@app.post("/api/admin/filieres/{slug}/rebuild")
def rebuild_filiere_by_slug(
    slug: str, u: User = Depends(staff), db: Session = Depends(get_db)
):
    if u.role not in ("admin", "direction"):
        raise HTTPException(403, "Réservé aux administrateurs")
    _filiere_by_slug(db, slug)
    result = rebuild_index()
    return {"message": "Index RAG reconstruit", **result}


# ---------------------------------------------------------------------------
# SA-25 / SA-26 / SA-29 — Sessions visiteurs sans compte
# ---------------------------------------------------------------------------

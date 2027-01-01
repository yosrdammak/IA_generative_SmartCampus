"""API des équivalences académiques (SA-69).

* SA-70 — le candidat crée et complète son dossier de demande d'équivalence ;
* SA-71 — la pré-analyse compare ses matières au référentiel de la formation ;
* SA-72 — un rapport est généré et le personnel habilité prend la décision.

Règle centrale : l'analyse automatique est indicative. Seul un membre du
personnel habilité peut enregistrer une décision, et le candidat ne voit les
ajustements de l'évaluateur qu'une fois la décision rendue.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .database import get_db
from .equivalence import (
    STATUS_LABELS,
    SourceSubject,
    TargetSubject,
    analyze,
    summarize,
)
from .equivalence_report import build_report_pdf
from .notifications import notify, notify_staff
from .models import (
    CurriculumSubject,
    EquivalenceMatch,
    EquivalenceRequest,
    EquivalenceSubject,
    Program,
    User,
)
from .security import current_user, staff

router = APIRouter(tags=["equivalences"])

MAX_SUBJECTS = 80
MAX_TRANSCRIPT_BYTES = 5 * 1024 * 1024
REVIEWER_ROLES = ("admin", "direction", "academic_iit", "academic_isb")
EDITABLE_STATUSES = ("brouillon",)
REVIEWABLE_STATUSES = ("soumis", "en_revue")
REQUEST_STATUS_LABELS = {
    "brouillon": "Brouillon",
    "soumis": "Soumis — en attente d'examen",
    "en_revue": "En cours d'examen",
    "decide": "Décision rendue",
}
DECISION_LABELS = {
    "favorable": "Avis favorable",
    "favorable_partiel": "Avis favorable partiel",
    "defavorable": "Avis défavorable",
}

MatchStatus = Literal["equivalent", "partiel", "non_equivalent"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


# ---------------------------------------------------------------------------
# Schémas d'entrée
# ---------------------------------------------------------------------------

class _Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class SubjectIn(_Input):
    code: str = Field(default="", max_length=30)
    name: str = Field(min_length=2, max_length=200)
    year_label: str = Field(default="", max_length=40)
    credits: Optional[float] = Field(default=None, ge=0, le=60)
    hours: Optional[float] = Field(default=None, ge=0, le=1000)
    grade: Optional[float] = Field(default=None, ge=0, le=20)
    description: str = Field(default="", max_length=2000)


class EquivalenceIn(_Input):
    program_id: int
    origin_institution: str = Field(min_length=2, max_length=200)
    origin_program: str = Field(min_length=2, max_length=200)
    origin_country: str = Field(default="Tunisie", max_length=80)
    origin_level: str = Field(default="", max_length=80)
    requested_level: str = Field(default="", max_length=80)
    motivation: str = Field(default="", max_length=3000)
    consent: bool = False
    subjects: list[SubjectIn] = Field(default_factory=list, max_length=MAX_SUBJECTS)


class MatchReviewIn(_Input):
    final_status: Optional[MatchStatus] = None
    reviewer_comment: str = Field(default="", max_length=1000)


class DecisionIn(_Input):
    decision: Literal["favorable", "favorable_partiel", "defavorable"]
    comment: str = Field(default="", max_length=3000)
    admitted_level: str = Field(default="", max_length=80)


class CurriculumIn(_Input):
    code: str = Field(default="", max_length=30)
    name: str = Field(min_length=2, max_length=200)
    semester: int = Field(default=1, ge=1, le=12)
    credits: Optional[float] = Field(default=None, ge=0, le=60)
    hours: Optional[float] = Field(default=None, ge=0, le=1000)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    description: str = Field(default="", max_length=2000)


# ---------------------------------------------------------------------------
# Accès et sérialisation
# ---------------------------------------------------------------------------

def _institution_scope(user: User) -> Optional[str]:
    """Établissement auquel un responsable académique est limité (None = tous)."""
    if user.role in ("academic_iit", "academic_isb"):
        return user.role.split("_")[1].upper()
    return None


def _ensure_program_access(user: User, program: Optional[Program]) -> None:
    scope = _institution_scope(user)
    if program is None or (scope and program.institution != scope):
        raise HTTPException(404, "Dossier introuvable")


def _reviewer(user: User = Depends(staff)) -> User:
    if user.role not in REVIEWER_ROLES:
        raise HTTPException(403, "Décision réservée aux responsables académiques")
    return user


def _own_request(db: Session, request_id: int, user: User) -> EquivalenceRequest:
    req = db.get(EquivalenceRequest, request_id)
    if req is None or req.user_id != user.id:
        raise HTTPException(404, "Dossier introuvable")
    return req


def _staff_request(db: Session, request_id: int, user: User) -> EquivalenceRequest:
    req = db.get(EquivalenceRequest, request_id)
    if req is None or req.status == "brouillon":
        raise HTTPException(404, "Dossier introuvable")
    _ensure_program_access(user, db.get(Program, req.program_id))
    return req


def _subjects(db: Session, req: EquivalenceRequest) -> list[EquivalenceSubject]:
    return (
        db.query(EquivalenceSubject)
        .filter_by(request_id=req.id)
        .order_by(EquivalenceSubject.position, EquivalenceSubject.id)
        .all()
    )


def _matches(db: Session, req: EquivalenceRequest) -> list[EquivalenceMatch]:
    return (
        db.query(EquivalenceMatch)
        .filter_by(request_id=req.id)
        .order_by(EquivalenceMatch.target_semester, EquivalenceMatch.id)
        .all()
    )


def _curriculum(db: Session, program_id: int) -> list[CurriculumSubject]:
    return (
        db.query(CurriculumSubject)
        .filter_by(program_id=program_id)
        .order_by(CurriculumSubject.semester, CurriculumSubject.id)
        .all()
    )


def _subject_out(s: EquivalenceSubject) -> dict:
    return {
        "id": s.id,
        "code": s.code or "",
        "name": s.name,
        "year_label": s.year_label or "",
        "credits": s.credits,
        "hours": s.hours,
        "grade": s.grade,
        "description": s.description or "",
    }


def _curriculum_out(c: CurriculumSubject) -> dict:
    return {
        "id": c.id,
        "program_id": c.program_id,
        "code": c.code or "",
        "name": c.name,
        "semester": c.semester,
        "credits": c.credits,
        "hours": c.hours,
        "keywords": c.keywords or [],
        "description": c.description or "",
    }


def _match_out(m: EquivalenceMatch, names: dict[int, str], reviewed: bool) -> dict:
    data = {
        "id": m.id,
        "target": {
            "code": m.target_code or "",
            "name": m.target_name,
            "semester": m.target_semester,
            "credits": m.target_credits,
            "hours": m.target_hours,
        },
        "sources": [
            {"id": sid, "name": names.get(sid, "Matière supprimée")}
            for sid in (m.source_subject_ids or [])
        ],
        "similarity": m.similarity,
        "coverage": m.coverage,
        "grade": m.grade,
        "score": m.score,
        "auto_status": m.auto_status,
        "auto_status_label": STATUS_LABELS[m.auto_status],
        "reasons": m.reasons or [],
    }
    if reviewed:
        final = m.final_status or m.auto_status
        data.update(
            final_status=final,
            final_status_label=STATUS_LABELS[final],
            overridden=m.final_status is not None and m.final_status != m.auto_status,
            reviewer_comment=m.reviewer_comment or "",
        )
    return data


def _summary_from_matches(
    matches: list[EquivalenceMatch], subjects: list[EquivalenceSubject], reviewed: bool
) -> Optional[dict]:
    if not matches:
        return None
    targets = [
        TargetSubject(
            id=m.id,
            name=m.target_name,
            semester=m.target_semester or 1,
            credits=m.target_credits,
            hours=m.target_hours,
        )
        for m in matches
    ]
    sources = [SourceSubject(id=s.id, name=s.name) for s in subjects]
    rows = [
        {
            "target_id": m.id,
            "source_ids": m.source_subject_ids or [],
            "status": (m.final_status or m.auto_status) if reviewed else m.auto_status,
        }
        for m in matches
    ]
    return summarize(targets, sources, rows)


def _request_out(db: Session, req: EquivalenceRequest, for_staff: bool) -> dict:
    program = db.get(Program, req.program_id)
    subjects = _subjects(db, req)
    matches = _matches(db, req)
    names = {s.id: s.name for s in subjects}
    # Le candidat ne voit l'avis de l'évaluateur qu'une fois la décision rendue.
    reviewed = for_staff or req.status == "decide"
    data = {
        "id": req.id,
        "status": req.status,
        "status_label": REQUEST_STATUS_LABELS.get(req.status, req.status),
        "program": {
            "id": program.id,
            "name": program.name,
            "institution": program.institution,
        } if program else None,
        "origin_institution": req.origin_institution,
        "origin_program": req.origin_program,
        "origin_country": req.origin_country or "",
        "origin_level": req.origin_level or "",
        "requested_level": req.requested_level or "",
        "motivation": req.motivation or "",
        "consent": bool(req.consent),
        "subjects": [_subject_out(s) for s in subjects],
        "transcript": {"filename": req.transcript_filename} if req.transcript_filename else None,
        "analysis": {
            "analyzed_at": _iso(req.analyzed_at),
            "matches": [_match_out(m, names, reviewed) for m in matches],
            "summary": _summary_from_matches(matches, subjects, reviewed=False),
            "reviewed_summary": _summary_from_matches(matches, subjects, reviewed=True)
            if reviewed else None,
        } if matches else None,
        "decision": {
            "value": req.decision,
            "label": DECISION_LABELS.get(req.decision, req.decision),
            "comment": req.decision_comment or "",
            "admitted_level": req.admitted_level or "",
            "decided_at": _iso(req.decided_at),
        } if req.decision else None,
        "submitted_at": _iso(req.submitted_at),
        "created_at": _iso(req.created_at),
        "updated_at": _iso(req.updated_at),
    }
    if for_staff:
        candidate = db.get(User, req.user_id)
        reviewer = db.get(User, req.decided_by) if req.decided_by else None
        data["candidate"] = {
            "id": candidate.id,
            "full_name": candidate.full_name,
            "email": candidate.email,
        } if candidate else None
        if data["decision"]:
            data["decision"]["decided_by"] = reviewer.full_name if reviewer else None
    return data


def _list_item(db: Session, req: EquivalenceRequest, for_staff: bool) -> dict:
    program = db.get(Program, req.program_id)
    summary = req.analysis_summary or {}
    item = {
        "id": req.id,
        "status": req.status,
        "status_label": REQUEST_STATUS_LABELS.get(req.status, req.status),
        "program": {"id": program.id, "name": program.name, "institution": program.institution}
        if program else None,
        "origin_institution": req.origin_institution,
        "origin_program": req.origin_program,
        "subject_count": db.query(EquivalenceSubject).filter_by(request_id=req.id).count(),
        "recognition_rate": summary.get("recognition_rate"),
        "decision": req.decision,
        "decision_label": DECISION_LABELS.get(req.decision) if req.decision else None,
        "submitted_at": _iso(req.submitted_at),
        "updated_at": _iso(req.updated_at),
    }
    if for_staff:
        candidate = db.get(User, req.user_id)
        item["candidate"] = {"full_name": candidate.full_name, "email": candidate.email} if candidate else None
    return item


# ---------------------------------------------------------------------------
# SA-71 : exécution de la pré-analyse
# ---------------------------------------------------------------------------

def run_analysis(db: Session, req: EquivalenceRequest) -> None:
    """(Re)calcule les correspondances. Les ajustements d'un évaluateur sont réinitialisés."""
    curriculum = _curriculum(db, req.program_id)
    if not curriculum:
        raise HTTPException(
            422,
            "Le référentiel des matières de cette formation n'est pas encore disponible. "
            "Contactez le service des admissions.",
        )
    subjects = _subjects(db, req)
    if not subjects:
        raise HTTPException(422, "Ajoutez au moins une matière suivie avant l'analyse.")

    targets = [
        TargetSubject(
            id=c.id,
            name=c.name,
            semester=c.semester or 1,
            credits=c.credits,
            hours=c.hours,
            keywords=c.keywords or [],
            code=c.code or "",
            description=c.description or "",
        )
        for c in curriculum
    ]
    sources = [
        SourceSubject(
            id=s.id,
            name=s.name,
            credits=s.credits,
            hours=s.hours,
            grade=s.grade,
            description=s.description or "",
            code=s.code or "",
            year_label=s.year_label or "",
        )
        for s in subjects
    ]
    result = analyze(targets, sources)
    by_id = {c.id: c for c in curriculum}

    db.query(EquivalenceMatch).filter_by(request_id=req.id).delete()
    for match in result["matches"]:
        target = by_id[match["target_id"]]
        db.add(EquivalenceMatch(
            request_id=req.id,
            curriculum_subject_id=target.id,
            target_name=target.name,
            target_code=target.code or "",
            target_semester=target.semester or 1,
            target_credits=target.credits,
            target_hours=target.hours,
            source_subject_ids=match["source_ids"],
            similarity=match["similarity"],
            coverage=match["coverage"],
            grade=match["grade"],
            score=match["score"],
            auto_status=match["status"],
            reasons=match["reasons"],
        ))
    req.analysis_summary = result["summary"]
    req.analyzed_at = _now()


def _replace_subjects(db: Session, req: EquivalenceRequest, subjects: list[SubjectIn]) -> None:
    db.query(EquivalenceMatch).filter_by(request_id=req.id).delete()
    db.query(EquivalenceSubject).filter_by(request_id=req.id).delete()
    req.analysis_summary = None
    req.analyzed_at = None
    for position, subject in enumerate(subjects):
        db.add(EquivalenceSubject(request_id=req.id, position=position, **subject.model_dump()))


def _published_program(db: Session, program_id: int) -> Program:
    program = db.get(Program, program_id)
    if program is None or not program.published:
        raise HTTPException(404, "Formation indisponible")
    return program


# ---------------------------------------------------------------------------
# SA-70 : dossier du candidat
# ---------------------------------------------------------------------------

@router.get("/api/equivalences/programs")
def equivalence_programs(u: User = Depends(current_user), db: Session = Depends(get_db)):
    """Formations publiées et leur référentiel (base de comparaison visible du candidat)."""
    from .programs_sync import sync_filiere_programs

    if sync_filiere_programs(db):
        db.commit()
    out = []
    for program in db.query(Program).filter_by(published=True).order_by(Program.name).all():
        curriculum = _curriculum(db, program.id)
        out.append({
            "id": program.id,
            "name": program.name,
            "institution": program.institution,
            "category": program.category,
            "duration_years": program.duration_years,
            "curriculum_available": bool(curriculum),
            "curriculum": [_curriculum_out(c) for c in curriculum],
        })
    return out


@router.get("/api/equivalences")
def my_equivalences(u: User = Depends(current_user), db: Session = Depends(get_db)):
    requests = (
        db.query(EquivalenceRequest)
        .filter_by(user_id=u.id)
        .order_by(EquivalenceRequest.id.desc())
        .all()
    )
    return [_list_item(db, r, for_staff=False) for r in requests]


@router.post("/api/equivalences", status_code=201)
def create_equivalence(
    v: EquivalenceIn, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    if u.role != "candidate":
        raise HTTPException(403, "Seuls les candidats peuvent déposer une demande")
    _published_program(db, v.program_id)
    data = v.model_dump(exclude={"subjects"})
    req = EquivalenceRequest(user_id=u.id, status="brouillon", **data)
    db.add(req)
    db.flush()
    _replace_subjects(db, req, v.subjects)
    db.commit()
    db.refresh(req)
    return _request_out(db, req, for_staff=False)


@router.get("/api/equivalences/{request_id}")
def get_equivalence(
    request_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    return _request_out(db, _own_request(db, request_id, u), for_staff=False)


@router.put("/api/equivalences/{request_id}")
def update_equivalence(
    request_id: int,
    v: EquivalenceIn,
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    req = _own_request(db, request_id, u)
    if req.status not in EDITABLE_STATUSES:
        raise HTTPException(409, "Un dossier soumis ne peut plus être modifié")
    _published_program(db, v.program_id)
    for key, value in v.model_dump(exclude={"subjects"}).items():
        setattr(req, key, value)
    _replace_subjects(db, req, v.subjects)
    db.commit()
    db.refresh(req)
    return _request_out(db, req, for_staff=False)


@router.post("/api/equivalences/{request_id}/analyze")
def analyze_equivalence(
    request_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    """Pré-analyse à la demande du candidat, tant que le dossier est un brouillon."""
    req = _own_request(db, request_id, u)
    if req.status not in EDITABLE_STATUSES:
        raise HTTPException(409, "Le dossier est déjà soumis : l'analyse est entre les mains du service")
    run_analysis(db, req)
    db.commit()
    db.refresh(req)
    return _request_out(db, req, for_staff=False)


@router.post("/api/equivalences/{request_id}/submit")
def submit_equivalence(
    request_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    req = _own_request(db, request_id, u)
    if req.status not in EDITABLE_STATUSES:
        raise HTTPException(409, "Dossier déjà soumis")
    if not req.consent:
        raise HTTPException(422, "Le consentement au traitement des données est requis")
    run_analysis(db, req)  # Garantit une analyse à jour au moment du dépôt
    req.status = "soumis"
    req.submitted_at = _now()
    program = db.get(Program, req.program_id)
    notify_staff(
        db,
        "equivalence.submitted",
        "Nouvelle demande d'équivalence",
        f"{u.full_name} a soumis une demande d'équivalence"
        + (f" pour « {program.name} »." if program else "."),
        institution=program.institution if program else None,
        link="equivalences",
        equivalence_id=req.id,
    )
    db.commit()
    db.refresh(req)
    return _request_out(db, req, for_staff=False)


@router.post("/api/equivalences/{request_id}/transcript")
async def upload_transcript(
    request_id: int,
    file: UploadFile = File(...),
    u: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    req = _own_request(db, request_id, u)
    if req.status not in EDITABLE_STATUSES:
        raise HTTPException(409, "Un dossier soumis ne peut plus être modifié")
    content = await file.read(MAX_TRANSCRIPT_BYTES + 1)
    if len(content) > MAX_TRANSCRIPT_BYTES:
        raise HTTPException(413, "Fichier trop volumineux (5 Mo maximum)")
    if not content.startswith(b"%PDF"):
        raise HTTPException(422, "Le relevé de notes doit être un fichier PDF")
    filename = (file.filename or "releve.pdf").replace("\\", "/").split("/")[-1][:255]
    req.transcript_filename = filename
    req.transcript_content = content
    db.commit()
    return {"filename": filename}


def _pdf_response(content: bytes, filename: str, inline: bool = False) -> Response:
    disposition = "inline" if inline else "attachment"
    safe = filename.encode("ascii", "ignore").decode() or "document.pdf"
    safe = safe.replace('"', "")
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{safe}"'},
    )


@router.get("/api/equivalences/{request_id}/transcript")
def download_own_transcript(
    request_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    req = _own_request(db, request_id, u)
    if not req.transcript_content:
        raise HTTPException(404, "Aucun relevé de notes déposé")
    return _pdf_response(req.transcript_content, req.transcript_filename or "releve.pdf")


@router.get("/api/equivalences/{request_id}/report")
def candidate_report(
    request_id: int, u: User = Depends(current_user), db: Session = Depends(get_db)
):
    req = _own_request(db, request_id, u)
    data = _request_out(db, req, for_staff=False)
    if not data["analysis"]:
        raise HTTPException(409, "Lancez d'abord la pré-analyse")
    return _pdf_response(build_report_pdf(data, for_staff=False), f"equivalence-{req.id}.pdf")


# ---------------------------------------------------------------------------
# SA-72 : revue et décision humaine
# ---------------------------------------------------------------------------

@router.get("/api/admin/equivalences")
def staff_equivalences(
    status: Optional[str] = Query(default=None, max_length=20),
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    query = db.query(EquivalenceRequest).filter(EquivalenceRequest.status != "brouillon")
    scope = _institution_scope(u)
    if scope:
        query = query.join(Program, EquivalenceRequest.program_id == Program.id).filter(
            Program.institution == scope
        )
    if status:
        query = query.filter(EquivalenceRequest.status == status)
    requests = query.order_by(EquivalenceRequest.submitted_at.desc(), EquivalenceRequest.id.desc()).all()
    return [_list_item(db, r, for_staff=True) for r in requests]


@router.get("/api/admin/equivalences/{request_id}")
def staff_equivalence(
    request_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    return _request_out(db, _staff_request(db, request_id, u), for_staff=True)


@router.put("/api/admin/equivalences/{request_id}/matches/{match_id}")
def review_match(
    request_id: int,
    match_id: int,
    v: MatchReviewIn,
    u: User = Depends(_reviewer),
    db: Session = Depends(get_db),
):
    req = _staff_request(db, request_id, u)
    if req.status not in REVIEWABLE_STATUSES:
        raise HTTPException(409, "La décision est déjà rendue")
    match = db.get(EquivalenceMatch, match_id)
    if match is None or match.request_id != req.id:
        raise HTTPException(404, "Correspondance introuvable")
    match.final_status = v.final_status
    match.reviewer_comment = v.reviewer_comment
    req.status = "en_revue"
    req.updated_at = _now()
    db.commit()
    return _request_out(db, req, for_staff=True)


@router.post("/api/admin/equivalences/{request_id}/reanalyze")
def staff_reanalyze(
    request_id: int, u: User = Depends(_reviewer), db: Session = Depends(get_db)
):
    """Relance la comparaison (ex. après mise à jour du référentiel)."""
    req = _staff_request(db, request_id, u)
    if req.status not in REVIEWABLE_STATUSES:
        raise HTTPException(409, "La décision est déjà rendue")
    run_analysis(db, req)
    db.commit()
    db.refresh(req)
    return _request_out(db, req, for_staff=True)


@router.post("/api/admin/equivalences/{request_id}/decision")
def decide_equivalence(
    request_id: int,
    v: DecisionIn,
    u: User = Depends(_reviewer),
    db: Session = Depends(get_db),
):
    req = _staff_request(db, request_id, u)
    if req.status not in REVIEWABLE_STATUSES:
        raise HTTPException(409, "La décision est déjà rendue")
    if v.decision != "favorable" and len(v.comment) < 5:
        raise HTTPException(422, "Motivez la décision (commentaire obligatoire)")
    if v.decision != "defavorable" and not v.admitted_level:
        raise HTTPException(422, "Indiquez le niveau d'admission accordé")
    req.decision = v.decision
    req.decision_comment = v.comment
    req.admitted_level = v.admitted_level if v.decision != "defavorable" else ""
    req.decided_by = u.id
    req.decided_at = _now()
    req.status = "decide"
    program = db.get(Program, req.program_id)
    notify(
        db,
        req.user_id,
        "equivalence.decision",
        "Décision rendue pour votre demande d'équivalence",
        f"Avis : {DECISION_LABELS.get(v.decision, v.decision)}"
        + (f" — niveau accordé : {req.admitted_level}." if req.admitted_level else ".")
        + (f" Formation : « {program.name} »." if program else ""),
        link="equivalence",
        equivalence_id=req.id,
    )
    db.commit()
    db.refresh(req)
    return _request_out(db, req, for_staff=True)


@router.get("/api/admin/equivalences/{request_id}/report")
def staff_report(
    request_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    req = _staff_request(db, request_id, u)
    data = _request_out(db, req, for_staff=True)
    if not data["analysis"]:
        raise HTTPException(409, "Aucune analyse disponible")
    return _pdf_response(build_report_pdf(data, for_staff=True), f"equivalence-{req.id}.pdf")


@router.get("/api/admin/equivalences/{request_id}/transcript")
def staff_transcript(
    request_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    req = _staff_request(db, request_id, u)
    if not req.transcript_content:
        raise HTTPException(404, "Aucun relevé de notes déposé")
    return _pdf_response(req.transcript_content, req.transcript_filename or "releve.pdf")


# ---------------------------------------------------------------------------
# Référentiel des matières par formation (base de comparaison)
# ---------------------------------------------------------------------------

def _manageable_program(db: Session, user: User, program_id: int) -> Program:
    program = db.get(Program, program_id)
    _ensure_program_access(user, program)
    if user.role not in REVIEWER_ROLES:
        raise HTTPException(403, "Modification réservée aux responsables académiques")
    return program


@router.get("/api/admin/programs/{program_id}/curriculum")
def list_curriculum(
    program_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    _ensure_program_access(u, db.get(Program, program_id))
    return [_curriculum_out(c) for c in _curriculum(db, program_id)]


@router.post("/api/admin/programs/{program_id}/curriculum", status_code=201)
def create_curriculum_subject(
    program_id: int,
    v: CurriculumIn,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    _manageable_program(db, u, program_id)
    subject = CurriculumSubject(program_id=program_id, **v.model_dump())
    subject.keywords = [k for k in (kw.strip() for kw in v.keywords) if k]
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return _curriculum_out(subject)


@router.put("/api/admin/curriculum/{subject_id}")
def update_curriculum_subject(
    subject_id: int,
    v: CurriculumIn,
    u: User = Depends(staff),
    db: Session = Depends(get_db),
):
    subject = db.get(CurriculumSubject, subject_id)
    if subject is None:
        raise HTTPException(404, "Matière introuvable")
    _manageable_program(db, u, subject.program_id)
    for key, value in v.model_dump().items():
        setattr(subject, key, value)
    subject.keywords = [k for k in (kw.strip() for kw in v.keywords) if k]
    db.commit()
    db.refresh(subject)
    return _curriculum_out(subject)


@router.delete("/api/admin/curriculum/{subject_id}", status_code=204)
def delete_curriculum_subject(
    subject_id: int, u: User = Depends(staff), db: Session = Depends(get_db)
):
    subject = db.get(CurriculumSubject, subject_id)
    if subject is None:
        raise HTTPException(404, "Matière introuvable")
    _manageable_program(db, u, subject.program_id)
    # Les correspondances déjà calculées conservent leur copie de la matière.
    db.query(EquivalenceMatch).filter_by(curriculum_subject_id=subject.id).update(
        {EquivalenceMatch.curriculum_subject_id: None}
    )
    db.delete(subject)
    db.commit()
    return Response(status_code=204)

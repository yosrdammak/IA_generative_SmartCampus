"""Tests SA-69 : dossier d'équivalence, comparaison des matières, rapport et décision humaine."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import main
from app.database import Base, get_db
from app.equivalence import (
    SourceSubject,
    TargetSubject,
    analyze,
    compare_subjects,
    name_similarity,
    tokens,
)
from app.models import CurriculumSubject, Program, User
from app.security import token


# ---------------------------------------------------------------------------
# SA-71 : moteur de comparaison
# ---------------------------------------------------------------------------

def test_tokens_normalise_accents_numbers_and_abbreviations():
    assert tokens("Analyse 2") == ["analyse"]
    assert tokens("Bases de données") == ["base", "donnee"]
    assert tokens("SGBD") == ["base", "donnee"]
    assert tokens("POO") == tokens("Programmation orientée objet")
    assert tokens("Systèmes d'exploitation") == tokens("OS")


def test_name_similarity_rejects_unrelated_subjects_and_tolerates_typos():
    assert name_similarity(tokens("Physique"), tokens("Chimie")) == 0
    assert name_similarity(tokens("Algorithmque"), tokens("Algorithmique")) > 0.8
    assert name_similarity(tokens("Maths"), tokens("Mathématiques")) == 1


TARGETS = [
    TargetSubject(1, "Algorithmique et structures de données", 1, 6, 63, ["algorithmique", "tri", "complexité"]),
    TargetSubject(2, "Analyse", 1, 5, 42),
    TargetSubject(3, "Programmation orientée objet", 2, 5, 42),
    TargetSubject(4, "Bases de données", 3, 5, 42),
    TargetSubject(5, "Anglais", 1, 2, 21),
]


def by_target(matches):
    return {m["target_id"]: m for m in matches}


def test_several_source_subjects_can_cover_one_target():
    sources = [
        SourceSubject(10, "Analyse 1", hours=21, grade=11),
        SourceSubject(11, "Analyse 2", hours=21, grade=14),
    ]
    match = by_target(compare_subjects(TARGETS, sources))[2]
    assert match["status"] == "equivalent"
    assert match["source_ids"] == [10, 11]
    assert match["coverage"] == 1.0
    assert match["grade"] == 12.5


def test_failing_grade_is_never_equivalent():
    sources = [SourceSubject(10, "POO Java", hours=42, grade=8)]
    match = by_target(compare_subjects(TARGETS, sources))[3]
    assert match["status"] == "non_equivalent"
    assert match["score"] == 0
    assert any("Note insuffisante" in r for r in match["reasons"])


def test_insufficient_volume_gives_partial_equivalence():
    sources = [SourceSubject(10, "Bases de données", hours=28, grade=15)]
    match = by_target(compare_subjects(TARGETS, sources))[4]
    assert match["status"] == "partiel"
    assert match["coverage"] == pytest.approx(28 / 42, abs=1e-3)
    assert any("Volume insuffisant" in r for r in match["reasons"])


def test_missing_grade_downgrades_to_partial_for_human_check():
    sources = [SourceSubject(10, "English", hours=21)]
    match = by_target(compare_subjects(TARGETS, sources))[5]
    assert match["status"] == "partiel"
    assert any("Note non renseignée" in r for r in match["reasons"])


def test_content_keywords_refine_the_comparison():
    rich = SourceSubject(10, "Informatique 1", hours=63, grade=14, description="algorithmique, tri, complexité")
    poor = SourceSubject(10, "Informatique 1", hours=63, grade=14)
    assert by_target(compare_subjects(TARGETS, [rich]))[1]["status"] == "equivalent"
    assert by_target(compare_subjects(TARGETS, [poor]))[1]["status"] == "non_equivalent"


def test_each_source_subject_is_used_only_once():
    sources = [SourceSubject(10, "Programmation orientée objet", hours=42, grade=12)]
    matches = compare_subjects(TARGETS, sources)
    assert sum(10 in m["source_ids"] for m in matches) == 1


def test_summary_counts_rate_and_proposes_next_year():
    targets = [
        TargetSubject(1, "Analyse", 1, 6, 42),
        TargetSubject(2, "Algèbre", 2, 6, 42),
        TargetSubject(3, "Bases de données", 3, 6, 42),
    ]
    sources = [
        SourceSubject(10, "Analyse", hours=42, grade=12),
        SourceSubject(11, "Algèbre linéaire", hours=42, grade=13),
        SourceSubject(12, "Histoire de l'art", hours=42, grade=16),
    ]
    summary = analyze(targets, sources)["summary"]
    assert summary["unit"] == "crédits"
    assert summary["counts"] == {"equivalent": 2, "partiel": 0, "non_equivalent": 1}
    assert summary["recognition_rate"] == pytest.approx(2 / 3, abs=1e-3)
    assert summary["by_year"][0]["rate"] == 1.0
    assert summary["proposed_year"] == 2
    assert "2e année" in summary["proposal"]
    assert summary["unmatched_sources"] == [{"id": 12, "name": "Histoire de l'art"}]
    assert "indicative" in summary["disclaimer"]


# ---------------------------------------------------------------------------
# SA-70 / SA-72 : API
# ---------------------------------------------------------------------------

@pytest.fixture
def env():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        users = {
            "candidate": User(email="c@example.test", full_name="Candidate", password_hash="x"),
            "other": User(email="o@example.test", full_name="Other", password_hash="x"),
            "admin": User(email="a@example.test", full_name="Admin", password_hash="x", role="admin"),
            "isb": User(email="i@example.test", full_name="ISB", password_hash="x", role="academic_isb"),
            "interviewer": User(email="v@example.test", full_name="Interviewer", password_hash="x", role="interviewer"),
        }
        db.add_all(users.values())
        program = Program(name="Génie logiciel", institution="IIT", category="Ingénierie", published=True)
        empty = Program(name="Sans référentiel", institution="IIT", category="Licence", published=True)
        db.add_all([program, empty])
        db.flush()
        db.add_all([
            CurriculumSubject(program_id=program.id, name="Analyse", semester=1, credits=6, hours=42),
            CurriculumSubject(program_id=program.id, name="Algèbre", semester=2, credits=6, hours=42),
            CurriculumSubject(program_id=program.id, name="Bases de données", semester=3, credits=6, hours=42),
        ])
        db.commit()
        headers = {k: {"Authorization": f"Bearer {token(u)}"} for k, u in users.items()}
        ids = {"program": program.id, "empty": empty.id}

    def session_override():
        with Session(engine) as db:
            yield db

    main.app.dependency_overrides[get_db] = session_override
    # Sans « with » : le lifespan (restauration RAG sur la vraie base) n'est pas exécuté.
    yield TestClient(main.app), headers, ids
    main.app.dependency_overrides.clear()
    engine.dispose()


def dossier(program_id, **changes):
    payload = {
        "program_id": program_id,
        "origin_institution": "Faculté des Sciences de Sfax",
        "origin_program": "Licence informatique",
        "origin_level": "L1 validée",
        "requested_level": "2e année",
        "consent": True,
        "subjects": [
            {"name": "Analyse 1", "hours": 21, "grade": 12},
            {"name": "Analyse 2", "hours": 21, "grade": 13},
            {"name": "Algèbre linéaire", "hours": 42, "grade": 11},
            {"name": "Histoire de l'art", "hours": 21, "grade": 16},
        ],
    }
    return payload | changes


def test_full_equivalence_workflow(env):
    client, h, ids = env

    # SA-70 : création et modification du brouillon
    created = client.post("/api/equivalences", json=dossier(ids["program"]), headers=h["candidate"])
    assert created.status_code == 201, created.text
    req = created.json()
    assert req["status"] == "brouillon" and len(req["subjects"]) == 4
    updated = client.put(
        f"/api/equivalences/{req['id']}",
        json=dossier(ids["program"], motivation="Réorientation"),
        headers=h["candidate"],
    )
    assert updated.json()["motivation"] == "Réorientation"

    # Les brouillons restent invisibles pour le personnel
    assert client.get("/api/admin/equivalences", headers=h["admin"]).json() == []

    # SA-71 : pré-analyse puis dépôt
    analysed = client.post(f"/api/equivalences/{req['id']}/analyze", headers=h["candidate"]).json()
    statuses = [m["auto_status"] for m in analysed["analysis"]["matches"]]
    assert statuses == ["equivalent", "equivalent", "non_equivalent"]
    assert "final_status" not in analysed["analysis"]["matches"][0]
    submitted = client.post(f"/api/equivalences/{req['id']}/submit", headers=h["candidate"]).json()
    assert submitted["status"] == "soumis"
    assert client.put(
        f"/api/equivalences/{req['id']}", json=dossier(ids["program"]), headers=h["candidate"]
    ).status_code == 409

    # SA-72 : revue matière par matière
    listing = client.get("/api/admin/equivalences", headers=h["admin"]).json()
    assert [r["id"] for r in listing] == [req["id"]]
    detail = client.get(f"/api/admin/equivalences/{req['id']}", headers=h["admin"]).json()
    db_match = detail["analysis"]["matches"][2]
    reviewed = client.put(
        f"/api/admin/equivalences/{req['id']}/matches/{db_match['id']}",
        json={"final_status": "partiel", "reviewer_comment": "Module SQL suivi en stage"},
        headers=h["admin"],
    ).json()
    assert reviewed["status"] == "en_revue"
    assert reviewed["analysis"]["matches"][2]["overridden"] is True
    assert reviewed["analysis"]["reviewed_summary"]["counts"]["partiel"] == 1

    # Le candidat ne voit pas l'avis de l'évaluateur avant la décision
    pending = client.get(f"/api/equivalences/{req['id']}", headers=h["candidate"]).json()
    assert "final_status" not in pending["analysis"]["matches"][2]
    assert pending["decision"] is None

    # Rapport PDF préparant la décision
    report = client.get(f"/api/admin/equivalences/{req['id']}/report", headers=h["admin"])
    assert report.status_code == 200
    assert report.headers["content-type"] == "application/pdf"
    assert report.content.startswith(b"%PDF")

    # Décision humaine
    missing_level = client.post(
        f"/api/admin/equivalences/{req['id']}/decision",
        json={"decision": "favorable_partiel", "comment": "Bases de données à compléter"},
        headers=h["admin"],
    )
    assert missing_level.status_code == 422
    decided = client.post(
        f"/api/admin/equivalences/{req['id']}/decision",
        json={
            "decision": "favorable_partiel",
            "comment": "Bases de données à compléter",
            "admitted_level": "2e année",
        },
        headers=h["admin"],
    ).json()
    assert decided["status"] == "decide"
    assert decided["decision"]["decided_by"] == "Admin"
    assert client.post(
        f"/api/admin/equivalences/{req['id']}/decision",
        json={"decision": "favorable", "admitted_level": "2e année"},
        headers=h["admin"],
    ).status_code == 409

    final = client.get(f"/api/equivalences/{req['id']}", headers=h["candidate"]).json()
    assert final["decision"]["admitted_level"] == "2e année"
    assert final["analysis"]["matches"][2]["final_status"] == "partiel"
    assert "decided_by" not in final["decision"]
    candidate_pdf = client.get(f"/api/equivalences/{req['id']}/report", headers=h["candidate"])
    assert candidate_pdf.content.startswith(b"%PDF")


def test_candidates_only_see_their_own_requests(env):
    client, h, ids = env
    req = client.post("/api/equivalences", json=dossier(ids["program"]), headers=h["candidate"]).json()
    assert client.get(f"/api/equivalences/{req['id']}", headers=h["other"]).status_code == 404
    assert client.post(f"/api/equivalences/{req['id']}/submit", headers=h["other"]).status_code == 404
    assert client.get("/api/equivalences", headers=h["other"]).json() == []


def test_submission_requires_consent_and_curriculum(env):
    client, h, ids = env
    no_consent = client.post(
        "/api/equivalences", json=dossier(ids["program"], consent=False), headers=h["candidate"]
    ).json()
    assert client.post(f"/api/equivalences/{no_consent['id']}/submit", headers=h["candidate"]).status_code == 422

    no_curriculum = client.post(
        "/api/equivalences", json=dossier(ids["empty"]), headers=h["candidate"]
    ).json()
    response = client.post(f"/api/equivalences/{no_curriculum['id']}/submit", headers=h["candidate"])
    assert response.status_code == 422
    assert "référentiel" in response.json()["detail"]


def test_only_authorised_staff_can_decide(env):
    client, h, ids = env
    req = client.post("/api/equivalences", json=dossier(ids["program"]), headers=h["candidate"]).json()
    client.post(f"/api/equivalences/{req['id']}/submit", headers=h["candidate"])
    decision = {"decision": "favorable", "admitted_level": "2e année"}
    url = f"/api/admin/equivalences/{req['id']}/decision"

    assert client.post(url, json=decision, headers=h["candidate"]).status_code == 403
    # Un évaluateur d'entretien peut consulter mais pas statuer
    assert client.get(f"/api/admin/equivalences/{req['id']}", headers=h["interviewer"]).status_code == 200
    assert client.post(url, json=decision, headers=h["interviewer"]).status_code == 403
    # Un responsable ISB ne voit pas les dossiers IIT
    assert client.get("/api/admin/equivalences", headers=h["isb"]).json() == []
    assert client.post(url, json=decision, headers=h["isb"]).status_code == 404
    assert client.post(url, json=decision, headers=h["admin"]).status_code == 200


def test_unfavourable_decision_requires_a_reason(env):
    client, h, ids = env
    req = client.post("/api/equivalences", json=dossier(ids["program"]), headers=h["candidate"]).json()
    client.post(f"/api/equivalences/{req['id']}/submit", headers=h["candidate"])
    response = client.post(
        f"/api/admin/equivalences/{req['id']}/decision",
        json={"decision": "defavorable"},
        headers=h["admin"],
    )
    assert response.status_code == 422


def test_transcript_upload_accepts_only_pdf(env):
    client, h, ids = env
    req = client.post("/api/equivalences", json=dossier(ids["program"]), headers=h["candidate"]).json()
    url = f"/api/equivalences/{req['id']}/transcript"
    bad = client.post(url, files={"file": ("notes.txt", b"hello", "text/plain")}, headers=h["candidate"])
    assert bad.status_code == 422
    ok = client.post(url, files={"file": ("releve.pdf", b"%PDF-1.4 test", "application/pdf")}, headers=h["candidate"])
    assert ok.status_code == 200
    assert client.get(url, headers=h["candidate"]).content == b"%PDF-1.4 test"


def test_curriculum_management_is_scoped(env):
    client, h, ids = env
    url = f"/api/admin/programs/{ids['program']}/curriculum"
    subject = {"name": "Réseaux", "semester": 3, "credits": 4, "hours": 42, "keywords": ["tcp", " ip ", ""]}
    assert client.post(url, json=subject, headers=h["isb"]).status_code == 404
    assert client.post(url, json=subject, headers=h["interviewer"]).status_code == 403
    created = client.post(url, json=subject, headers=h["admin"])
    assert created.status_code == 201
    assert created.json()["keywords"] == ["tcp", "ip"]
    assert len(client.get(url, headers=h["admin"]).json()) == 4
    assert client.delete(f"/api/admin/curriculum/{created.json()['id']}", headers=h["admin"]).status_code == 204

    programs = client.get("/api/equivalences/programs", headers=h["candidate"]).json()
    available = {p["name"]: p["curriculum_available"] for p in programs}
    assert available == {"Génie logiciel": True, "Sans référentiel": False}

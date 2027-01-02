from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import main
from app.database import Base, get_db
from app.models import (
    Application,
    Appointment,
    Conversation,
    EquivalenceRequest,
    Message,
    EquivalenceSubject,
    Program,
    Quiz,
    User,
)
from app.preinscription import extract_phone, is_application_intent, resolve_program
from app.quiz_agent import QUIZ_QUESTIONS_COUNT
from app.services import normalize
from app.security import token


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        candidate = User(
            email="candidate@example.test",
            full_name="Candidat Test",
            password_hash="unused",
        )
        staff = User(
            email="staff@example.test",
            full_name="Staff Test",
            password_hash="unused",
            role="admin",
        )
        db.add_all([candidate, staff])
        db.flush()
        db.add_all(
            [
                Program(
                    name="Génie logiciel et IA",
                    institution="IIT",
                    category="Ingénierie",
                    description="Informatique, logiciel et intelligence artificielle.",
                    outcomes="Développement logiciel, data, informatique",
                    published=True,
                ),
                Program(
                    name="Licence en management",
                    institution="ISB",
                    category="Licence",
                    description="Management, gestion et commerce.",
                    outcomes="Gestion, commerce, management",
                    published=True,
                ),
                Program(
                    name="Brouillon",
                    institution="IIT",
                    category="Ingénierie",
                    description="Non publié",
                    published=False,
                ),
            ]
        )
        db.commit()
        candidate_headers = {"Authorization": f"Bearer {token(candidate)}"}
        staff_headers = {"Authorization": f"Bearer {token(staff)}"}
        candidate_id = candidate.id
        program_ids = {
            p.name: p.id for p in db.query(Program).filter(Program.published.is_(True))
        }

    def session_override():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(main.app.dependency_overrides, get_db, session_override)
    http = TestClient(main.app)
    yield http, candidate_headers, staff_headers, candidate_id, program_ids, engine
    http.close()
    engine.dispose()


def create_application(http, headers, program_id, phone="20 123 456"):
    return http.post(
        "/api/applications",
        json={"program_id": program_id, "phone": phone, "consent": True},
        headers=headers,
    )


def test_preinscription_and_appointment_lifecycle(client):
    http, candidate_headers, staff_headers, _candidate_id, program_ids, _engine = client
    program_id = program_ids["Génie logiciel et IA"]

    refused = http.post(
        "/api/applications",
        json={"program_id": program_id, "phone": "20 123 456", "consent": False},
        headers=candidate_headers,
    )
    assert refused.status_code == 422

    created = create_application(http, candidate_headers, program_id)
    assert created.status_code == 201, created.text
    application = created.json()
    assert application["program_name"] == "Génie logiciel et IA"
    assert application["program_institution"] == "IIT"
    assert application["status"] == "submitted"
    assert application["appointment"] is None
    application_id = application["id"]

    duplicate = create_application(http, candidate_headers, program_id)
    assert duplicate.status_code == 409

    listed = http.get("/api/applications", headers=candidate_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["program_name"] == "Génie logiciel et IA"

    single = http.get(f"/api/applications/{application_id}", headers=candidate_headers)
    assert single.status_code == 200
    assert single.json()["id"] == application_id

    naive = http.post(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-02T10:00:00"},
        headers=candidate_headers,
    )
    assert naive.status_code == 422

    past = http.post(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2020-01-02T10:00:00+00:00"},
        headers=candidate_headers,
    )
    assert past.status_code == 422

    requested = http.post(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-02T10:00:00+00:00"},
        headers=candidate_headers,
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["status"] == "requested"
    assert requested.json()["application_id"] == application_id

    duplicate_appointment = http.post(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-03T10:00:00+00:00"},
        headers=candidate_headers,
    )
    assert duplicate_appointment.status_code == 409

    rescheduled = http.put(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-05T14:30:00+00:00"},
        headers=candidate_headers,
    )
    assert rescheduled.status_code == 200, rescheduled.text
    assert rescheduled.json()["status"] == "requested"
    assert rescheduled.json()["scheduled_at"].startswith("2031-01-05T14:30:00")

    cancelled = http.delete(
        f"/api/applications/{application_id}/appointment",
        headers=candidate_headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    re_requested = http.post(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-06T09:15:00+00:00"},
        headers=candidate_headers,
    )
    assert re_requested.status_code == 200
    assert re_requested.json()["status"] == "requested"

    assert (
        http.get("/api/admin/appointments", headers=candidate_headers).status_code
        == 403
    )
    admin_list = http.get("/api/admin/appointments", headers=staff_headers)
    assert admin_list.status_code == 200
    appointments = admin_list.json()
    assert len(appointments) == 1
    assert appointments[0]["candidate"]["email"] == "candidate@example.test"
    assert appointments[0]["program"]["name"] == "Génie logiciel et IA"
    appointment_id = appointments[0]["id"]

    confirmed = http.put(
        f"/api/admin/appointments/{appointment_id}",
        json={"status": "confirmed"},
        headers=staff_headers,
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"

    after_confirmation = http.get(f"/api/applications/{application_id}", headers=candidate_headers)
    assert after_confirmation.json()["appointment"]["status"] == "confirmed"

    rescheduled_after_confirm = http.put(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-07T11:00:00+00:00"},
        headers=candidate_headers,
    )
    assert rescheduled_after_confirm.status_code == 200
    assert rescheduled_after_confirm.json()["status"] == "requested"

    dashboard = http.get("/api/dashboard", headers=staff_headers)
    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert payload["total_applications"] == 1
    assert payload["applications"][0]["program_name"] == "Génie logiciel et IA"
    assert payload["applications"][0]["candidate_email"] == "candidate@example.test"
    assert payload["total_appointments"] == 1
    assert payload["appointment_counts"] == {"requested": 1}


def test_assistant_guides_preinscription_and_appointment(client, monkeypatch):
    http, candidate_headers, _staff_headers, _candidate_id, _program_ids, engine = client

    def rag_not_expected(*args, **kwargs):
        pytest.fail("Une démarche SA-73 ne doit pas appeler le RAG")

    monkeypatch.setattr(main, "rag_answer", rag_not_expected)

    start = http.post(
        "/api/rag/chat",
        json={"message": "Bonjour, je veux faire ma préinscription"},
        headers=candidate_headers,
    )
    assert start.status_code == 200, start.text
    start_body = start.json()
    assert start_body["mode"] == "action"
    assert start_body["action"]["type"] == "preinscription_form"
    assert {p["name"] for p in start_body["action"]["programs"]} == {
        "Génie logiciel et IA",
        "Licence en management",
    }
    conversation_id = start_body["conversation_id"]

    appointment_without_application = http.post(
        "/api/rag/chat",
        json={
            "message": "Je veux un rendez-vous",
            "conversation_id": conversation_id,
        },
        headers=candidate_headers,
    ).json()
    assert appointment_without_application["action"]["type"] == "preinscription_form"

    created = http.post(
        "/api/rag/chat",
        json={
            "message": (
                "Je veux m'inscrire en génie logiciel, mon numéro est "
                "20 123 456, j'accepte le traitement de mes données."
            ),
            "conversation_id": conversation_id,
        },
        headers=candidate_headers,
    )
    assert created.status_code == 200, created.text
    created_body = created.json()
    assert created_body["action"]["type"] == "appointment_form"
    assert len(created_body["action"]["applications"]) == 1
    assert created_body["action"]["applications"][0]["program_name"] == "Génie logiciel et IA"
    assert created_body["action"]["applications"][0]["appointment"] is None
    with Session(engine) as db:
        assert db.query(Application).count() == 1
        assert db.query(Appointment).count() == 0

    appointment = http.post(
        "/api/rag/chat",
        json={"message": "Je veux prendre un rendez-vous", "conversation_id": conversation_id},
        headers=candidate_headers,
    ).json()
    assert appointment["action"]["type"] == "appointment_form"
    assert appointment["action"]["applications"][0]["program_name"] == "Génie logiciel et IA"

    status = http.post(
        "/api/rag/chat",
        json={"message": "Où en est ma candidature ?", "conversation_id": conversation_id},
        headers=candidate_headers,
    ).json()
    assert status["action"]["type"] == "status_summary"
    assert "Génie logiciel et IA" in status["reply"]
    assert status["action"]["applications"][0]["appointment"] is None

    history = http.get("/api/conversations", headers=candidate_headers).json()
    assert len(history) == 1
    assert len(history[0]["messages"]) == 10


def test_assistant_completes_phone_from_conversation_history(client, monkeypatch):
    http, candidate_headers, _staff_headers, _candidate_id, _program_ids, _engine = client
    monkeypatch.setattr(
        main,
        "rag_answer",
        lambda *args, **kwargs: pytest.fail("Le RAG ne doit pas être appelé"),
    )

    first = http.post(
        "/api/rag/chat",
        json={"message": "Je veux une préinscription en génie logiciel"},
        headers=candidate_headers,
    ).json()
    assert first["action"]["type"] == "preinscription_form"
    assert first["action"]["selected_program_id"] is not None
    assert first["action"]["phone"] is None

    second = http.post(
        "/api/rag/chat",
        json={
            "message": "Mon numéro est le 20 123 456",
            "conversation_id": first["conversation_id"],
        },
        headers=candidate_headers,
    ).json()
    assert second["mode"] == "action"
    assert second["action"]["type"] == "preinscription_form"
    assert second["action"]["selected_program_id"] == first["action"]["selected_program_id"]
    assert second["action"]["phone"] == "20 123 456"


def test_assistant_handles_appointment_cancellation_request(client, monkeypatch):
    http, candidate_headers, _staff_headers, _candidate_id, program_ids, _engine = client
    monkeypatch.setattr(
        main,
        "rag_answer",
        lambda *args, **kwargs: pytest.fail("Le RAG ne doit pas être appelé"),
    )
    created = create_application(
        http, candidate_headers, program_ids["Génie logiciel et IA"]
    )
    application_id = created.json()["id"]
    assert (
        http.post(
            f"/api/applications/{application_id}/appointment",
            json={"scheduled_at": "2031-02-01T09:00:00+00:00"},
            headers=candidate_headers,
        ).status_code
        == 200
    )

    response = http.post(
        "/api/rag/chat",
        json={"message": "Je veux annuler mon rendez-vous"},
        headers=candidate_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "action"
    assert "annuler" in body["reply"].lower()
    assert body["action"]["type"] == "appointment_form"
    assert (
        body["action"]["applications"][0]["appointment"]["status"] == "requested"
    )


def test_admin_proposes_new_slot_and_candidate_accepts(client):
    http, candidate_headers, staff_headers, _candidate_id, program_ids, _engine = client
    application_id = create_application(
        http, candidate_headers, program_ids["Génie logiciel et IA"]
    ).json()["id"]
    assert (
        http.post(
            f"/api/applications/{application_id}/appointment",
            json={"scheduled_at": "2031-01-02T10:00:00+00:00"},
            headers=candidate_headers,
        ).status_code
        == 200
    )
    appointment_id = http.get(
        "/api/admin/appointments", headers=staff_headers
    ).json()[0]["id"]

    naive = http.put(
        f"/api/admin/appointments/{appointment_id}/reschedule",
        json={"scheduled_at": "2031-01-04T15:00:00", "note": "Indisponible"},
        headers=staff_headers,
    )
    assert naive.status_code == 422
    past = http.put(
        f"/api/admin/appointments/{appointment_id}/reschedule",
        json={"scheduled_at": "2020-01-04T15:00:00+00:00"},
        headers=staff_headers,
    )
    assert past.status_code == 422

    proposed = http.put(
        f"/api/admin/appointments/{appointment_id}/reschedule",
        json={
            "scheduled_at": "2031-01-04T15:00:00+00:00",
            "note": "Responsable indisponible à cette heure.",
        },
        headers=staff_headers,
    )
    assert proposed.status_code == 200, proposed.text
    proposal = proposed.json()
    assert proposal["status"] == "requested"
    assert proposal["proposed_at"].startswith("2031-01-04T15:00:00")
    assert proposal["reschedule_note"] == "Responsable indisponible à cette heure."

    candidate_view = http.get(
        f"/api/applications/{application_id}", headers=candidate_headers
    ).json()
    assert candidate_view["appointment"]["proposed_at"].startswith(
        "2031-01-04T15:00:00"
    )

    accepted = http.post(
        f"/api/applications/{application_id}/appointment/accept-proposal",
        headers=candidate_headers,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "confirmed"
    assert accepted.json()["scheduled_at"].startswith("2031-01-04T15:00:00")
    assert accepted.json()["proposed_at"] is None
    assert accepted.json()["reschedule_note"] == ""

    no_proposal = http.post(
        f"/api/applications/{application_id}/appointment/accept-proposal",
        headers=candidate_headers,
    )
    assert no_proposal.status_code == 404

    # Un administrateur qui confirme un rendez-vous avec proposition en attente
    # valide directement le créneau proposé.
    assert (
        http.put(
            f"/api/admin/appointments/{appointment_id}/reschedule",
            json={"scheduled_at": "2031-01-08T09:30:00+00:00"},
            headers=staff_headers,
        ).status_code
        == 200
    )
    confirmed = http.put(
        f"/api/admin/appointments/{appointment_id}",
        json={"status": "confirmed"},
        headers=staff_headers,
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["scheduled_at"].startswith("2031-01-08T09:30:00")
    assert confirmed.json()["proposed_at"] is None

    cancelled = http.delete(
        f"/api/applications/{application_id}/appointment", headers=candidate_headers
    )
    assert cancelled.status_code == 200
    refused = http.put(
        f"/api/admin/appointments/{appointment_id}/reschedule",
        json={"scheduled_at": "2031-01-09T09:30:00+00:00"},
        headers=staff_headers,
    )
    assert refused.status_code == 409


def test_personalized_quiz_score_reaches_admin_with_candidate_context(client, monkeypatch):
    http, candidate_headers, staff_headers, candidate_id, program_ids, engine = client
    generated_questions = [
        {
            "question": f"Question technique numéro {index + 1} ?",
            "options": ["Réponse A", "Réponse B", "Réponse C", "Réponse D"],
            "answer": index % 4,
            "category": f"Compétence {index + 1}",
            "difficulty": "Fondamental",
            "explanation": "Cette réponse correspond à la notion évaluée.",
        }
        for index in range(QUIZ_QUESTIONS_COUNT)
    ]
    agent_context = {}

    def generate_questions(orientation, profile, conversation_context, formation=None):
        agent_context["orientation"] = orientation
        agent_context["profile"] = profile
        agent_context["conversation_context"] = conversation_context
        return generated_questions

    monkeypatch.setattr(main.quiz_agent, "generate_questions", generate_questions)
    profile_update = http.put(
        "/api/profile",
        json={
            "academic_level": "Licence 2",
            "interests": "Génie logiciel et intelligence artificielle",
            "goals": "Développeuse web",
        },
        headers=candidate_headers,
    )
    assert profile_update.status_code == 200

    with Session(engine) as db:
        db.add(
            EquivalenceRequest(
                user_id=candidate_id,
                program_id=program_ids["Génie logiciel et IA"],
                origin_institution="Université de Sfax",
                origin_program="Licence informatique",
            )
        )
        db.commit()

    created = http.post(
        "/api/quizzes",
        json={
            "orientation": "Génie logiciel & Web",
            "conversation_context": [
                "Je veux faire du génie logiciel.",
                "J'ai des difficultés en mathématiques.",
            ],
        },
        headers=candidate_headers,
    )
    assert created.status_code == 201, created.text
    assessment = created.json()
    assert agent_context["orientation"] == "Génie logiciel & Web"
    assert agent_context["profile"]["academic_level"] == "Licence 2"
    assert agent_context["profile"]["interests"] == "Génie logiciel et intelligence artificielle"
    assert agent_context["conversation_context"] == [
        "Je veux faire du génie logiciel.",
        "J'ai des difficultés en mathématiques.",
    ]
    assert assessment["total"] == QUIZ_QUESTIONS_COUNT
    assert len(assessment["questions"]) == QUIZ_QUESTIONS_COUNT
    assert all("answer" not in question for question in assessment["questions"])
    assert all(
        question["category"] and question["difficulty"] and question["points"] == 1
        for question in assessment["questions"]
    )
    assert all("explanation" not in question for question in assessment["questions"])

    with Session(engine) as db:
        stored_quiz = db.get(Quiz, assessment["id"])
        correct_answers = [question["answer"] for question in stored_quiz.questions]

    invalid = http.post(
        f"/api/quizzes/{assessment['id']}/submit",
        json={"answers": [0, 1]},
        headers=candidate_headers,
    )
    assert invalid.status_code == 422

    submitted = http.post(
        f"/api/quizzes/{assessment['id']}/submit",
        json={"answers": correct_answers},
        headers=candidate_headers,
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["score"] == QUIZ_QUESTIONS_COUNT
    assert submitted.json()["total"] == QUIZ_QUESTIONS_COUNT
    report = submitted.json()["report"]
    assert report["percentage"] == 100
    assert report["level"] == "Acquis"
    assert len(report["question_results"]) == QUIZ_QUESTIONS_COUNT
    assert all(answer["correct"] for answer in report["question_results"])
    assert report["category_scores"]
    assert report["recommendation"]

    duplicate = http.post(
        f"/api/quizzes/{assessment['id']}/submit",
        json={"answers": correct_answers},
        headers=candidate_headers,
    )
    assert duplicate.status_code == 409

    candidate_results = http.get("/api/quizzes/mine", headers=candidate_headers)
    assert candidate_results.status_code == 200
    assert candidate_results.json()[0]["score"] == QUIZ_QUESTIONS_COUNT


def test_application_shows_the_candidate_personalized_quiz(client):
    http, candidate_headers, staff_headers, _, program_ids, engine = client
    created = http.post(
        "/api/applications",
        json={"program_id": program_ids["Génie logiciel et IA"], "phone": "55123456", "consent": True},
        headers=candidate_headers,
    )
    assert created.status_code in (200, 201), created.text
    application_id = created.json()["id"]

    def add_quiz(institution, score):
        with Session(engine) as db:
            user_id = db.get(Application, application_id).user_id
            quiz = Quiz(
                user_id=user_id, institution=institution, orientation="Data",
                questions=[{}] * 10, score=score,
                report={"percentage": score * 10} if score is not None else None,
            )
            db.add(quiz)
            db.commit()
            return quiz.id

    def shown():
        detail = http.get(f"/api/admin/applications/{application_id}", headers=staff_headers).json()
        rows = http.get("/api/dashboard", headers=staff_headers).json()["applications"]
        mine = http.get("/api/applications", headers=candidate_headers).json()
        summary = {key: value for key, value in (detail["quiz"] or {}).items() if key != "report"}
        for items in (rows, mine):
            assert summary == (next(row for row in items if row["id"] == application_id)["quiz"] or {})
        return detail["quiz"]

    assert shown() is None
    add_quiz("ISB", 9)
    assert shown() is None  # Autre établissement : non affiché.
    add_quiz(None, 5)
    assert shown()["score"] == 5
    submitted = add_quiz("IIT", 6)
    add_quiz("IIT", None)  # Un QCM commencé ne masque pas le dernier résultat.
    quiz = shown()
    assert (quiz["id"], quiz["score"], quiz["total"], quiz["submitted"]) == (submitted, 6, 10, True)
    assert quiz["orientation"] == "Data" and quiz["report"] == {"percentage": 60}


def test_personalized_quiz_returns_unavailable_when_agent_fails(client, monkeypatch):
    http, candidate_headers, _, _, _, _ = client

    def fail_generation(orientation, profile, conversation_context, formation=None):
        raise main.QuizAgentError("model unavailable")

    monkeypatch.setattr(main.quiz_agent, "generate_questions", fail_generation)
    response = http.post("/api/quizzes", json={}, headers=candidate_headers)

    assert response.status_code == 503
    assert response.json()["detail"] == "L'agent QCM est indisponible. Réessayez plus tard."


def test_admin_candidate_detail_includes_profile_equivalence_and_quiz_score(client):
    http, candidate_headers, staff_headers, candidate_id, program_ids, engine = client
    program_id = program_ids["Génie logiciel et IA"]
    application_id = create_application(
        http, candidate_headers, program_id
    ).json()["id"]

    profile = http.put(
        "/api/profile",
        json={
            "academic_level": "Baccalauréat",
            "interests": "Intelligence artificielle",
            "goals": "Devenir ingénieur logiciel",
            "preferred_language": "fr",
            "bac_section": "informatique",
            "bac_year": 2025,
            "bac_average": 16.5,
            "subject_grades": {"mathematiques": 17.5},
            "max_budget": 8000,
            "study_duration": 5,
            "city": "Sfax",
            "learning_style": "mixte",
        },
        headers=candidate_headers,
    )
    assert profile.status_code == 200, profile.text

    quiz = http.post(
        f"/api/applications/{application_id}/quiz", headers=candidate_headers
    )
    assert quiz.status_code == 200, quiz.text
    quiz_body = quiz.json()
    assert quiz_body["total"] == 3
    submitted = http.post(
        f"/api/quizzes/{quiz_body['id']}/submit",
        json={"answers": [0, 1, 0]},
        headers=candidate_headers,
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["score"] == 3

    detail = http.get(
        f"/api/admin/applications/{application_id}", headers=staff_headers
    )
    assert detail.status_code == 200, detail.text
    data = detail.json()
    assert data["candidate"]["email"] == "candidate@example.test"
    assert data["profile"]["academic_level"] == "Baccalauréat"
    assert data["profile"]["bac_section"] == "informatique"
    assert data["profile"]["bac_average"] == 16.5
    assert data["profile"]["subject_grades"] == {"mathematiques": 17.5}
    assert data["quiz"]["score"] == 3
    assert data["quiz"]["total"] == 3
    assert data["quiz"]["submitted"] is True
    assert data["equivalence_requests"] == []

    with Session(engine) as db:
        request = EquivalenceRequest(
            user_id=candidate_id,
            program_id=program_id,
            origin_institution="FST",
            origin_program="Licence Informatique",
            origin_level="L2",
            requested_level="2e année",
            consent=True,
            status="soumis",
            submitted_at=datetime.now(timezone.utc),
        )
        db.add(request)
        db.flush()
        db.add(
            EquivalenceSubject(
                request_id=request.id,
                position=0,
                name="Algorithmique",
                year_label="L1 - S2",
                credits=6,
                hours=45,
            )
        )
        db.commit()
        request_id = request.id

    detail = http.get(
        f"/api/admin/applications/{application_id}", headers=staff_headers
    ).json()
    assert len(detail["equivalence_requests"]) == 1
    equivalence = detail["equivalence_requests"][0]
    assert equivalence["id"] == request_id
    assert equivalence["status"] == "soumis"
    assert equivalence["status_label"]
    assert equivalence["origin_institution"] == "FST"
    assert equivalence["origin_program"] == "Licence Informatique"
    assert equivalence["subject_count"] == 1
    assert equivalence["program"]["name"] == "Génie logiciel et IA"

    dashboard = http.get("/api/dashboard", headers=staff_headers)
    assert dashboard.status_code == 200
    item = dashboard.json()["applications"][0]
    assert item["quiz"]["score"] == 3
    assert item["quiz"]["total"] == 3
    assert item["equivalence_requests"][0]["id"] == request_id

    assert (
        http.get(
            f"/api/admin/applications/{application_id}", headers=candidate_headers
        ).status_code
        == 403
    )
    assert (
        http.get("/api/admin/applications/999999", headers=staff_headers).status_code
        == 404
    )


def test_program_and_phone_detection_helpers():
    programs = [
        Program(
            id=1,
            name="[Démo] Génie logiciel et IA",
            institution="IIT",
            category="Ingénierie",
            description="Informatique, développement logiciel et données.",
            outcomes="Développement logiciel, intelligence artificielle, data, informatique",
            published=True,
        ),
        Program(
            id=2,
            name="[Démo] Licence en management",
            institution="ISB",
            category="Licence",
            description="Management, gestion et commerce.",
            outcomes="Gestion, commerce, management, entrepreneuriat",
            published=True,
        ),
    ]
    assert resolve_program("je veux m'inscrire en génie logiciel", programs).id == 1
    assert resolve_program("je souhaite faire de l'informatique", programs).id == 1
    assert resolve_program("licence en management", programs).id == 2
    assert resolve_program("je veux m'inscrire", programs) is None
    assert extract_phone("Mon numéro est le 20 123 456") is not None
    assert extract_phone("rendez-vous le 20-12-2026 à 10h") is None


def test_information_questions_are_not_treated_as_preinscription_actions():
    assert is_application_intent(normalize("Je veux faire ma préinscription"))
    assert is_application_intent(normalize("Je veux m'inscrire en génie logiciel"))
    assert is_application_intent(normalize("Comment s'inscrire ?"))
    assert not is_application_intent(
        normalize("Quelles sont les conditions d'inscription ?")
    )
    assert not is_application_intent(normalize("Quels sont les frais d'inscription ?"))
    assert not is_application_intent(
        normalize("Je veux des informations sur la préinscription")
    )


def _put_profile(http, headers, payload):
    response = http.put("/api/profile", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return http.get("/api/profile", headers=headers).json()


def test_profile_degree_details_for_licence(client):
    http, candidate_headers, _staff_headers, *_rest = client
    profile = _put_profile(http, candidate_headers, {
        "academic_level": "Licence",
        "preferred_language": "fr",
        "degree_name": "Licence en informatique",
        "institution": "Faculté des sciences de Sfax",
        "degree_year": 2024,
        "degree_average_1": 12, "degree_rank_1": 20,
        "degree_average_2": 13.25, "degree_rank_2": 11,
        "degree_average_3": 16, "degree_rank_3": 3,
    })
    assert profile["academic_level"] == "Licence"
    assert profile["degree_name"] == "Licence en informatique"
    assert profile["institution"] == "Faculté des sciences de Sfax"
    assert profile["degree_year"] == 2024
    assert profile["degree_average"] == 13.75
    assert [profile[f"degree_average_{year}"] for year in (1, 2, 3)] == [12, 13.25, 16]
    assert [profile[f"degree_rank_{year}"] for year in (1, 2, 3)] == [20, 11, 3]
    assert "core_subject_grades" not in profile
    # Années effacées : la moyenne calculée disparaît avec elles.
    cleared = _put_profile(http, candidate_headers, {"academic_level": "Licence", "degree_average": 13.75})
    assert cleared["degree_average"] is None and cleared["degree_rank_3"] is None


@pytest.mark.parametrize("field, value", [
    ("degree_average_1", 21), ("degree_average_3", -1), ("degree_rank_2", 0),
])
def test_profile_rejects_impossible_licence_results(client, field, value):
    http, candidate_headers, *_rest = client
    response = http.put("/api/profile", json={"academic_level": "Licence", field: value}, headers=candidate_headers)
    assert response.status_code == 422


def test_profile_concours_details_for_prepa(client):
    http, candidate_headers, _staff_headers, *_rest = client
    profile = _put_profile(http, candidate_headers, {
        "academic_level": "Cycle préparatoire",
        "preferred_language": "fr",
        "prepa_track": "MP",
        "concours_year": 2025,
        "concours_average": 15.25,
        "concours_rank": 42,
    })
    assert profile["academic_level"] == "Cycle préparatoire"
    assert profile["prepa_track"] == "MP"
    assert profile["concours_year"] == 2025
    assert profile["concours_average"] == 15.25
    assert profile["concours_rank"] == 42
    assert profile["degree_average_1"] is None


def test_delete_conversation_removes_it_and_its_messages(client):
    http, candidate_headers, staff_headers, candidate_id, _program_ids, engine = client
    with Session(engine) as db:
        conversation = Conversation(user_id=candidate_id)
        db.add(conversation)
        db.flush()
        db.add_all([
            Message(conversation_id=conversation.id, sender="user", text="bonsoir"),
            Message(conversation_id=conversation.id, sender="assistant", text="Bonjour !"),
        ])
        db.commit()
        conversation_id = conversation.id

    # Un autre utilisateur ne peut pas supprimer la conversation.
    forbidden = http.delete(
        f"/api/conversations/{conversation_id}", headers=staff_headers
    )
    assert forbidden.status_code == 404

    deleted = http.delete(
        f"/api/conversations/{conversation_id}", headers=candidate_headers
    )
    assert deleted.status_code == 200, deleted.text
    assert http.get("/api/conversations", headers=candidate_headers).json() == []
    with Session(engine) as db:
        assert db.get(Conversation, conversation_id) is None
        assert db.query(Message).filter_by(conversation_id=conversation_id).count() == 0

    # La supprimer une seconde fois renvoie 404.
    again = http.delete(
        f"/api/conversations/{conversation_id}", headers=candidate_headers
    )
    assert again.status_code == 404

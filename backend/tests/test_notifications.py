"""Alertes in-app : candidature/RDV (candidat <-> admin) et équivalences."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import main
from app.database import Base, get_db
from app.models import CurriculumSubject, Program, User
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
        candidate = User(email="candidate@example.test", full_name="Candidat Test", password_hash="x")
        staff = User(email="staff@example.test", full_name="Staff Test", password_hash="x", role="admin")
        db.add_all([candidate, staff])
        db.flush()
        program = Program(
            name="Génie logiciel et IA",
            institution="IIT",
            category="Ingénierie",
            description="Informatique, logiciel et intelligence artificielle.",
            published=True,
        )
        db.add(program)
        db.flush()
        db.add(CurriculumSubject(program_id=program.id, name="Analyse", semester=1, credits=6, hours=42))
        db.commit()
        headers = {
            "candidate": {"Authorization": f"Bearer {token(candidate)}"},
            "staff": {"Authorization": f"Bearer {token(staff)}"},
        }
        program_id = program.id

    def session_override():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(main.app.dependency_overrides, get_db, session_override)
    http = TestClient(main.app)
    yield http, headers, program_id
    http.close()
    engine.dispose()


def kinds(http, headers):
    response = http.get("/api/notifications", headers=headers)
    assert response.status_code == 200, response.text
    return [item["kind"] for item in response.json()]


def test_application_and_appointment_alerts_both_ways(client):
    http, h, program_id = client

    created = http.post(
        "/api/applications",
        json={"program_id": program_id, "phone": "20 123 456", "consent": True},
        headers=h["candidate"],
    )
    assert created.status_code == 201, created.text
    application_id = created.json()["id"]
    assert kinds(http, h["staff"]) == ["application.created"]
    assert kinds(http, h["candidate"]) == []

    requested = http.post(
        f"/api/applications/{application_id}/appointment",
        json={"scheduled_at": "2031-01-02T10:00:00+00:00"},
        headers=h["candidate"],
    )
    assert requested.status_code == 200, requested.text
    assert kinds(http, h["staff"])[0] == "appointment.requested"

    appointment_id = http.get("/api/admin/appointments", headers=h["staff"]).json()[0]["id"]
    proposed = http.put(
        f"/api/admin/appointments/{appointment_id}/reschedule",
        json={"scheduled_at": "2031-01-05T14:30:00+00:00", "note": "Salle indisponible"},
        headers=h["staff"],
    )
    assert proposed.status_code == 200, proposed.text
    candidate_items = http.get("/api/notifications", headers=h["candidate"]).json()
    assert [i["kind"] for i in candidate_items] == ["appointment.reschedule_proposed"]
    assert "05/01/2031" in candidate_items[0]["body"]
    assert candidate_items[0]["link"] == "application"

    # Compteur non-lus + marquage lu d'une notification, puis toutes.
    assert http.get("/api/notifications/unread-count", headers=h["candidate"]).json() == {"count": 1}
    read = http.post(f"/api/notifications/{candidate_items[0]['id']}/read", headers=h["candidate"])
    assert read.status_code == 200 and read.json()["is_read"] is True
    assert http.get("/api/notifications/unread-count", headers=h["candidate"]).json() == {"count": 0}

    accepted = http.post(
        f"/api/applications/{application_id}/appointment/accept-proposal",
        headers=h["candidate"],
    )
    assert accepted.status_code == 200, accepted.text
    assert kinds(http, h["staff"])[0] == "appointment.proposal_accepted"

    # Reconfirmer sans changement de statut ni de créneau ne génère pas d'alerte parasite.
    confirmed = http.put(
        f"/api/admin/appointments/{appointment_id}",
        json={"status": "confirmed"},
        headers=h["staff"],
    )
    assert confirmed.status_code == 200, confirmed.text
    assert kinds(http, h["candidate"])[0] == "appointment.reschedule_proposed"

    # Un vrai changement de statut par l'admin alerte le candidat.
    completed = http.put(
        f"/api/admin/appointments/{appointment_id}",
        json={"status": "completed"},
        headers=h["staff"],
    )
    assert completed.status_code == 200, completed.text
    assert kinds(http, h["candidate"])[0] == "appointment.completed"


def test_equivalence_alerts_both_ways(client):
    http, h, program_id = client
    created = http.post(
        "/api/equivalences",
        json={
            "program_id": program_id,
            "origin_institution": "Faculté des Sciences de Sfax",
            "origin_program": "Licence informatique",
            "requested_level": "2e année",
            "consent": True,
            "subjects": [{"name": "Analyse 1", "hours": 42, "grade": 12}],
        },
        headers=h["candidate"],
    )
    assert created.status_code == 201, created.text
    request_id = created.json()["id"]

    submitted = http.post(f"/api/equivalences/{request_id}/submit", headers=h["candidate"])
    assert submitted.status_code == 200, submitted.text
    assert kinds(http, h["staff"]) == ["equivalence.submitted"]
    assert kinds(http, h["candidate"]) == []

    decided = http.post(
        f"/api/admin/equivalences/{request_id}/decision",
        json={"decision": "favorable", "comment": "Dossier complet.", "admitted_level": "2e année"},
        headers=h["staff"],
    )
    assert decided.status_code == 200, decided.text
    candidate_items = http.get("/api/notifications", headers=h["candidate"]).json()
    assert [i["kind"] for i in candidate_items] == ["equivalence.decision"]
    assert candidate_items[0]["link"] == "equivalence"
    assert "favorable" in candidate_items[0]["body"].lower()

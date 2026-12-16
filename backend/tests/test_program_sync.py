import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import main
from app.database import Base, get_db
from app.models import Program, User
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
        db.commit()
        candidate_headers = {"Authorization": f"Bearer {token(candidate)}"}
        staff_headers = {"Authorization": f"Bearer {token(staff)}"}

    def session_override():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(main.app.dependency_overrides, get_db, session_override)
    http = TestClient(main.app)
    yield http, candidate_headers, staff_headers, engine
    http.close()
    engine.dispose()


def test_admin_filiere_is_exposed_in_program_dropdowns(client):
    http, candidate_headers, staff_headers, engine = client

    created = http.post(
        "/api/admin/filieres",
        json={
            "slug": "genie-reseaux",
            "label": "Génie des réseaux",
            "etablissement": "IIT",
            "description": "Réseaux et cybersécurité",
            "niveau": "Ingénierie",
        },
        headers=staff_headers,
    )
    assert created.status_code == 201, created.text
    filiere_id = created.json()["id"]

    programs = http.get("/api/programs")
    assert programs.status_code == 200
    match = [p for p in programs.json() if p["name"] == "Génie des réseaux"]
    assert len(match) == 1
    program_id = match[0]["id"]
    assert match[0]["institution"] == "IIT"
    assert match[0]["category"] == "Ingénierie"
    assert match[0]["description"] == "Réseaux et cybersécurité"
    assert match[0]["published"] is True

    eq_programs = http.get("/api/equivalences/programs", headers=candidate_headers)
    assert eq_programs.status_code == 200
    eq_match = [p for p in eq_programs.json() if p["id"] == program_id]
    assert len(eq_match) == 1
    assert eq_match[0]["name"] == "Génie des réseaux"
    assert eq_match[0]["curriculum_available"] is False

    admin_programs = http.get("/api/admin/programs", headers=staff_headers)
    assert admin_programs.status_code == 200
    assert any(p["id"] == program_id for p in admin_programs.json())

    # Le candidat peut candidater à une formation ajoutée par l'admin.
    applied = http.post(
        "/api/applications",
        json={"program_id": program_id, "phone": "20 123 456", "consent": True},
        headers=candidate_headers,
    )
    assert applied.status_code == 201, applied.text
    assert applied.json()["program_name"] == "Génie des réseaux"

    # Une modification de la filière met à jour le programme sans changer son id.
    updated = http.put(
        f"/api/admin/filieres/{filiere_id}",
        json={
            "slug": "genie-reseaux",
            "label": "Génie réseaux et IoT",
            "etablissement": "IIT",
            "description": "Réseaux, IoT et cybersécurité",
            "niveau": "Ingénierie",
        },
        headers=staff_headers,
    )
    assert updated.status_code == 200, updated.text
    programs = http.get("/api/programs").json()
    assert not any(p["name"] == "Génie des réseaux" for p in programs)
    renamed = [p for p in programs if p["id"] == program_id]
    assert len(renamed) == 1
    assert renamed[0]["name"] == "Génie réseaux et IoT"
    assert renamed[0]["description"] == "Réseaux, IoT et cybersécurité"

    # À la suppression, le programme utilisé par un dossier est conservé mais retiré des listes.
    deleted = http.delete(
        f"/api/admin/filieres/{filiere_id}", headers=staff_headers
    )
    assert deleted.status_code == 204
    assert not any(
        p["id"] == program_id
        for p in http.get("/api/programs").json()
    )
    with Session(engine) as db:
        assert db.get(Program, program_id).published is False

    # Une filière sans dossier supprime aussi son programme.
    unused = http.post(
        "/api/admin/filieres",
        json={
            "slug": "formation-temporaire",
            "label": "Formation temporaire",
            "etablissement": "ISB",
            "description": "",
            "niveau": "Licence",
        },
        headers=staff_headers,
    )
    assert unused.status_code == 201
    unused_id = unused.json()["id"]
    with Session(engine) as db:
        temp_program = db.query(Program).filter_by(name="Formation temporaire").first()
        assert temp_program is not None
        temp_program_id = temp_program.id
    assert (
        http.delete(f"/api/admin/filieres/{unused_id}", headers=staff_headers).status_code
        == 204
    )
    with Session(engine) as db:
        assert db.get(Program, temp_program_id) is None

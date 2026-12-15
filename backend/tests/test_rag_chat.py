from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import main, rag_service
from app.database import Base
from app.models import Conversation, Message, Profile


def test_rag_chat_saves_documentary_response_with_incomplete_profile(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    profile = Profile(preferred_language="en", bac_average=15, max_budget=0)
    monkeypatch.setattr(main, "ensure_profile", lambda db, user: profile)

    def answer(question, language, candidate_profile, compatible_programs, history):
        assert question == "Quels sont les frais de la licence ?"
        assert language == "en"
        assert candidate_profile is None
        assert compatible_programs == []
        assert history == []
        return {
            "reply": "Réponse RAG",
            "sources": [],
            "steps": ["route: kb/any"],
            "mode": "rag",
        }

    monkeypatch.setattr(main, "rag_answer", answer)
    with Session(engine) as db:
        response = main.rag_chat(
            main.RagChatIn(message="Quels sont les frais de la licence ?"),
            u=SimpleNamespace(id=1),
            db=db,
        )

        assert response["reply"] == "Réponse RAG"
        assert response["steps"] == ["route: kb/any"]
        assert db.query(Conversation).count() == 1
        assert db.query(Message).count() == 2

    engine.dispose()


def test_legacy_rag_documents_route_uses_service_listing(monkeypatch):
    documents = [{"id": 1, "file_name": "01_general.pdf"}]
    monkeypatch.setattr(main, "list_rag_documents", lambda: documents)

    assert main.rag_documents() == documents


def test_guest_rag_chat_returns_processing_steps(monkeypatch):
    monkeypatch.setattr(
        main,
        "rag_answer",
        lambda *args, **kwargs: {
            "reply": "Réponse",
            "sources": [],
            "steps": ["route: kb/any", "retrieve[1]: 2 passages"],
            "mode": "rag",
        },
    )

    response = main.rag_chat_guest(main.RagGuestChatIn(message="Question"))

    assert response["steps"] == ["route: kb/any", "retrieve[1]: 2 passages"]


def test_public_rag_documents_use_unique_download_urls_for_same_prefix(monkeypatch):
    documents = [
        {
            "id": 1,
            "file_name": "01_IIT_General.pdf",
            "dept_key": "general",
            "updated_at": "2026-12-05T00:00:00+00:00",
            "path": "iit.pdf",
        },
        {
            "id": 1,
            "file_name": "01_ISB_General.pdf",
            "dept_key": "general",
            "updated_at": "2026-12-05T00:00:00+00:00",
            "path": "isb.pdf",
        },
    ]
    monkeypatch.setattr(rag_service, "list_documents", lambda: documents)

    listed = rag_service.list_rag_documents()

    assert listed[0]["id"] == listed[1]["id"]
    assert listed[0]["document_key"] != listed[1]["document_key"]
    assert listed[0]["download_url"] != listed[1]["download_url"]
    assert rag_service.rag_document_path_by_name("01_ISB_General.pdf") == "isb.pdf"


def test_rag_chat_sends_structured_catalogue_and_last_six_exchanges(monkeypatch):
    from app.models import Program

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    profile = Profile(
        preferred_language="fr",
        bac_section="informatique",
        bac_average=15,
        subject_grades={"informatique": 18, "mathematiques": 8},
        interests="informatique",
        max_budget=3500,
    )
    monkeypatch.setattr(main, "ensure_profile", lambda db, user: profile)

    def answer(question, **context):
        assert question == "Et laquelle choisir ?"
        assert context["history"] == [
            {"sender": sender, "text": f"{sender} {number}"}
            for number in range(2, 8)
            for sender in ("user", "assistant")
        ]
        assert "3500 DT" in context["candidate_profile"]
        assert "Informatique : 18/20" in context["candidate_profile"]
        assert "Mathématiques : 8/20" in context["candidate_profile"]
        recommendation, excluded = context["compatible_programs"]
        assert recommendation["name"] == "Génie logiciel"
        assert recommendation["dept_key"] == "tic"
        assert recommendation["matching_keywords"] == ["informatique"]
        assert "Informatique" in recommendation["strengths"]
        assert "Mathématiques" in recommendation["weaknesses"]
        assert recommendation["annual_tuition"] == 3000
        assert recommendation["eligible"]
        assert excluded["name"] == "Data"
        assert not excluded["eligible"]
        assert "budget" in excluded["exclusion_reasons"][0]
        return {"reply": "Réponse RAG", "mode": "rag", "sources": [{"id": "IIT-024"}]}

    monkeypatch.setattr(main, "rag_answer", answer)
    with Session(engine) as db:
        db.add_all([
            Program(name="Génie logiciel", institution="IIT", category="Ingénierie",
                    published=True, description="Informatique", annual_tuition=3000, rag_dept="tic",
                    key_subjects=["informatique", "mathematiques"]),
            Program(name="Data", institution="IIT", category="Ingénierie",
                    published=True, annual_tuition=5000),
            Program(name="Brouillon", institution="IIT", category="Ingénierie", published=False),
        ])
        conversation = Conversation(user_id=1)
        other_conversation = Conversation(user_id=2)
        db.add_all([conversation, other_conversation])
        db.flush()
        conversation_id = conversation.id
        for number in range(8):
            for sender in ("user", "assistant"):
                db.add(Message(conversation_id=conversation_id, sender=sender, text=f"{sender} {number}"))
        db.add(Message(conversation_id=other_conversation.id, sender="user", text="Autre candidat"))
        db.commit()

        response = main.rag_chat(
            main.RagChatIn(message="Et laquelle choisir ?", conversation_id=conversation_id),
            u=SimpleNamespace(id=1),
            db=db,
        )
        assert response["mode"] == "rag"
        assert response["sources"] == [{"id": "IIT-024"}]
        assert db.query(Message).filter_by(conversation_id=conversation_id).count() == 18
    engine.dispose()


def test_rag_availability_retries_after_models_are_installed(monkeypatch):
    checks = iter([RuntimeError("Modèle introuvable : bge-m3"), None])

    class FakeAgent:
        @staticmethod
        def check_models():
            error = next(checks, None)
            if error:
                raise error

        def reload(self):
            return {"chunks": 3}

    monkeypatch.setattr(rag_service, "AgenticRAG", FakeAgent)
    monkeypatch.setattr(rag_service, "_agent", None)
    monkeypatch.setattr(rag_service, "_init_error", None)
    monkeypatch.setattr(rag_service, "_index_report", {})
    monkeypatch.setattr(rag_service, "_retry_after", 0)
    monkeypatch.setattr(rag_service.time, "monotonic", lambda: 10)
    unavailable = rag_service.rag_status()
    assert not unavailable["available"]
    assert "bge-m3" in unavailable["error"]
    assert not rag_service.rag_status()["available"]

    monkeypatch.setattr(rag_service.time, "monotonic", lambda: 21)
    recovered = rag_service.rag_status()
    assert recovered["available"] and recovered["chunks"] == 3

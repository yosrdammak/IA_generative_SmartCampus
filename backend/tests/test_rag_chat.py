from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import main, services
from app.database import Base
from app.models import Conversation, Message, Program, User


def test_rag_chat_keeps_conversation_when_adding_eligible_programs(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        user = User(
            email="candidate@example.com",
            password_hash="hashed",
            full_name="Candidate",
        )
        program = Program(
            name="Génie informatique",
            institution="IIT",
            category="Ingénierie",
            published=True,
        )
        db.add_all([user, program])
        db.commit()

        monkeypatch.setattr(
            services,
            "rank_by_compatibility",
            lambda programs, profile: [
                (program, {"eligible": True, "score": 90})
            ],
        )
        monkeypatch.setattr(
            main,
            "rag_answer",
            lambda *args, **kwargs: {
                "reply": "Réponse test",
                "sources": [],
                "mode": "rag",
            },
        )

        response = main.rag_chat(
            main.RagChatIn(message="Quelle formation me convient ?"),
            user,
            db,
        )

        conversation = db.get(Conversation, response["conversation_id"])
        messages = (
            db.query(Message)
            .filter_by(conversation_id=response["conversation_id"])
            .order_by(Message.id)
            .all()
        )

        assert conversation.user_id == user.id
        assert [message.sender for message in messages] == ["user", "assistant"]

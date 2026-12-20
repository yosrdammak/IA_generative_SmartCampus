import json

import pytest

from app import quiz_agent


def _generated_questions():
    return {
        "questions": [
            {
                "question": f"Quelle notion technique évalue la question {index + 1} ?",
                "options": [
                    f"Option {index + 1}A",
                    f"Option {index + 1}B",
                    f"Option {index + 1}C",
                    f"Option {index + 1}D",
                ],
                "answer": index % 4,
                "category": f"Compétence {index + 1}",
                "difficulty": "Fondamental",
                "explanation": "Cette option décrit correctement la notion.",
            }
            for index in range(quiz_agent.QUIZ_QUESTIONS_COUNT)
        ]
    }


class _FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": self.content}}


class _FakeClient:
    def __init__(self, content, requests):
        self.content = content
        self.requests = requests

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def post(self, url, json):
        self.requests.append((url, json))
        return _FakeResponse(self.content)


def test_agent_generates_configured_questions_with_candidate_context(monkeypatch):
    requests = []
    client_options = []
    generated = _generated_questions()

    def create_client(**options):
        client_options.append(options)
        return _FakeClient(json.dumps(generated), requests)

    monkeypatch.setattr(
        quiz_agent.httpx,
        "Client",
        create_client,
    )
    monkeypatch.setattr(quiz_agent, "QUIZ_AGENT_TIMEOUT_SECONDS", 137)

    questions = quiz_agent.PersonalizedQuizAgent().generate_questions(
        "Génie logiciel",
        {
            "academic_level": "Licence 2",
            "interests": "Développement web",
            "goals": "Devenir développeuse",
            "email": "private@example.test",
        },
        [
            "Je veux faire du génie logiciel.",
            "J'ai des difficultés en mathématiques.",
        ],
    )

    assert len(questions) == quiz_agent.QUIZ_QUESTIONS_COUNT
    assert questions[0]["answer"] == 0
    assert client_options[0]["timeout"].read == 137
    assert client_options[0]["timeout"].connect == 10
    assert requests[0][0].endswith("/api/chat")
    assert requests[0][1]["think"] is False
    assert requests[0][1]["options"]["num_predict"] == quiz_agent.QUIZ_OUTPUT_TOKEN_BUDGET
    prompt_context = json.loads(requests[0][1]["messages"][1]["content"])
    assert prompt_context["orientation"] == "Génie logiciel"
    assert prompt_context["profil_academique"] == {
        "academic_level": "Licence 2",
        "interests": "Développement web",
        "goals": "Devenir développeuse",
    }
    assert prompt_context["declarations_du_candidat"] == [
        "Je veux faire du génie logiciel.",
        "J'ai des difficultés en mathématiques.",
    ]


def test_agent_rejects_malformed_question_set(monkeypatch):
    requests = []
    monkeypatch.setattr(
        quiz_agent.httpx,
        "Client",
        lambda **_: _FakeClient('{"questions":[]}', requests),
    )

    with pytest.raises(quiz_agent.QuizAgentError):
        quiz_agent.PersonalizedQuizAgent().generate_questions("Informatique", {})


def test_agent_bounds_conversation_context(monkeypatch):
    requests = []
    generated = _generated_questions()
    monkeypatch.setattr(
        quiz_agent.httpx,
        "Client",
        lambda **_: _FakeClient(json.dumps(generated), requests),
    )

    conversation = [f"Message {index}: " + "x" * 1000 for index in range(10)]
    quiz_agent.PersonalizedQuizAgent().generate_questions(
        "Informatique", {}, conversation
    )

    context = json.loads(requests[0][1]["messages"][1]["content"])
    assert sum(map(len, context["declarations_du_candidat"])) <= 2500
    assert context["declarations_du_candidat"][-1].startswith("Message 9:")

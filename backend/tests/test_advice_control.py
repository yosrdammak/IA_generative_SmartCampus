import json
from types import SimpleNamespace

import pytest

from app.agentic_rag import AgenticRAG
from app.advice_control import find_errors
from app.orientation_rules import profile_from_text

CHOICE = "Licence en informatique"
DECISION = {
    "reply": "• Licence en informatique (IIT) — recommandé : Informatique 19/20",
    "choices": {CHOICE: "licence_info", "Architecture": "architecture"},
    "institutions": {CHOICE: "IIT", "Architecture": "ISA"}, "refused": False, "single": False,
}
GOOD = (
    "Je vous conseille la Licence en informatique : votre 19/20 en informatique est un excellent atout et "
    "rejoint votre intérêt pour la cybersécurité. Le cycle d'ingénieur viendra après la licence."
)


@pytest.fixture
def profile():
    known, _ = profile_from_text([])
    known.academic_level, known.bac_section, known.bac_average = "bac", "mathematiques", 11
    known.subject_grades = {"mathematiques": 7, "physique": 7, "svt": 9, "informatique": 19, "arabe": 10}
    return known


def errors(message, profile, **changes):
    return find_errors(message, profile, DECISION | changes, CHOICE)


@pytest.mark.parametrize("message", [
    GOOD,
    "La Licence en informatique vous convient : informatique 19/20, malgré les mathématiques (7/20) et la physique (7/20).",
    "La Licence en informatique vous convient, avec 19/20 en informatique et 11/20 de moyenne générale.",
    "La Licence en informatique vous convient. La prépa est déconseillée : 7/20 en maths, inférieur à 10/20.",
])
def test_control_accepts_true_statements(profile, message):
    assert errors(message, profile) == []


@pytest.mark.parametrize("addition", [
    "Votre note en Probabilité et statistiques est moyenne (10/20).",
    "Vous avez 15/20 en informatique.",
    "Vous avez 7/20 en informatique et 19/20 en mathématiques.",
    "Vous avez des notes solides en mathématiques.",
    "Je vous recommande aussi le cycle de Génie Informatique.",
    "Un mastère serait un très beau choix.",
    "Le cycle préparatoire vous ira très bien.",
    "Les frais sont de 667 DT.",
    "Contactez l'ISB.",
    "Ton profil est bon.",
    "Bonne continuation !",
])
def test_control_rejects_inventions_and_forbidden_programs(profile, addition):
    assert errors(f"{GOOD} {addition}", profile)


def test_refused_request_must_be_answered_no(profile):
    assert errors(GOOD, profile, refused=True)
    assert errors("Non. " + GOOD, profile)
    assert not errors("Non, la prépa n'est pas conseillée avec 7/20 en maths. " + GOOD, profile, refused=True)


def test_control_accepts_figures_found_in_the_documents(profile):
    message = GOOD + " Le programme compte 12 modules."
    assert errors(message, profile)
    assert not find_errors(message, profile, DECISION, CHOICE, "Programme : 12 modules")


class FakeModel:
    def __init__(self, *messages):
        self.messages, self.prompts = list(messages), []

    def invoke(self, prompt, **options):
        assert options["format"]["properties"]["choix"]["enum"] == list(DECISION["choices"])
        self.prompts.append(prompt)
        return json.dumps({"reflexion": "…", "choix": CHOICE, "message": self.messages.pop(0)})


class FakeBase:
    def __init__(self):
        self.searches = []

    def rankings(self, query, department):
        self.searches.append((query, department))
        return [["IIT-024"]]

    def fuse(self, rankings):
        return [
            SimpleNamespace(page_content="Parcours ARSI", metadata={"id": "IIT-034", "niveau": "Cycle ingénieur"}),
            SimpleNamespace(page_content="Contenu officiel réseaux", metadata={"id": "IIT-024", "niveau": "Licence"}),
        ]


def agent_with(*messages):
    agent = AgenticRAG.__new__(AgenticRAG)
    agent.llm_json, agent.kb = FakeModel(*messages), FakeBase()
    return agent


def advice_state(profile):
    return {
        "question": "Quelle formation choisir selon mes notes ?", "profile": profile, "history": [{"sender": "user", "text": "x"}],
        "decide": lambda question: DECISION | {"details": ""},
    }


def test_single_agent_routes_searches_documents_then_writes_advice(profile):
    agent, state = agent_with(GOOD), advice_state(profile)
    assert agent._rewrite_follow_up(state) == {}
    for node in (agent._route, agent._decide, agent._advice_search, agent._advise):
        state |= node(state)
    assert agent._after_route(state) == "advice" and agent._after_decide(state) == "advice_search"
    assert agent.kb.searches[0][0].startswith(CHOICE) and agent.kb.searches[0][1] == "tic"
    assert "Contenu officiel réseaux" in agent.llm_json.prompts[0]
    assert "ARSI" not in agent.llm_json.prompts[0]
    assert state["answer"].startswith(GOOD) and state["docs"]


def test_advice_is_corrected_once_then_replaced_by_the_rules(profile):
    bad = GOOD + " Votre note en statistiques est 10/20."
    for replies, expected in (([bad, GOOD], GOOD), ([bad, bad], DECISION["reply"])):
        agent, state = agent_with(*replies), advice_state(profile)
        state |= agent._decide(state)
        result = agent._advise(state)
        assert result["answer"].startswith(expected)
        assert "Corrige" in agent.llm_json.prompts[1] and "refusé" in result["steps"][0]


def test_no_search_when_the_rules_have_no_program_to_offer():
    assert AgenticRAG._after_decide({"decision": {"choices": {}}}) == "end"

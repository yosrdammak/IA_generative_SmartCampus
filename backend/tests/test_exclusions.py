"""Lot 1 : une formation ou un établissement refusé ne doit plus apparaître."""

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.agentic_rag import AgenticRAG
from app.database import Base
from app.main import _answer_candidate_question
from app.models import Profile, Program
from app.orientation import answer_orientation_request, decide_orientation, is_orientation_advice
from app.services import normalize

PROGRAMS = (
    (1, "IIT", "Cycle_Preparatoire", "Cycle préparatoire"),
    (2, "IIT", "Departement_Informatique_TIC", "Informatique"),
    (3, "IIT", "2I2S_Licence_Sciences_Infirmieres", "Licence"),
    (4, "ISB", "ISB", "Licence"),
    (5, "ISA", "Architecture_ISA", "Architecture"),
    (6, "IIT", "Genie_Civil", "Cycle ingénieur"),
    (7, "IIT", "Genie_Industriel", "Cycle ingénieur"),
    (8, "IIT", "Licences_Technologiques", "Licence"),
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for number, institution, name, category in PROGRAMS:
            session.add(Program(
                id=number, institution=institution, name=name, category=category,
                published=True, filiere_id=number,
            ))
        session.commit()
        yield session


@pytest.fixture
def nurse():
    """Profil proche du cas réel : l'infirmier est la meilleure formation selon les notes."""
    return Profile(
        academic_level="Bac", bac_section="mathematiques", bac_average=15, preferred_language="fr",
        interests="Marketing Digital & Business, Architecture & Design, Santé & Sciences Infirmières",
        subject_grades={"mathematiques": 7, "physique": 11, "svt": 18, "informatique": 14},
    )


def decide(db, profile, question, previous=()):
    return decide_orientation(db, profile, question, list(previous))


def shown(decision):
    return normalize(" ".join((*decision["choices"], decision["details"], decision["reply"])))


@pytest.mark.parametrize("question", [
    "Je ne veux pas faire infirmier", "je veux pas infirmier", "autre que license infermire", "autre que 2i2s",
    "une autre formation que la licence infirmière", "tout sauf infirmier", "à part 2I2S",
    "je veux une licence mais pas infirmier", "je n’aime pas les sciences infirmières",
    "infirmier ne m'intéresse pas", "non pas infirmier", "I don't want nursing", "anything but nursing",
    "mon note en math est 15 et physique 17 donner moi une suggestion autre que license infermire",
    "Je ne veux pas faire infirmier, proposez-moi une autre formation",
])
def test_refused_nursing_never_appears(db, nurse, question):
    decision = decide(db, nurse, question)
    assert "infirm" not in shown(decision) and "2i2s" not in shown(decision)
    assert decision["choices"] and not decision["refused"]
    assert is_orientation_advice(question)
    # Réponse de secours, quand le modèle est indisponible.
    fallback = normalize(answer_orientation_request(db, nurse, question)["reply"])
    assert "infirm" not in fallback and "2i2s" not in fallback


@pytest.mark.parametrize("question", [
    "je ne sais pas si je peux faire infirmier", "pas seulement infirmier", "pourquoi pas infirmier ?",
    "je ne veux pas seulement infirmier", "rien d'autre que infirmier", "je ne veux pas autre chose que infirmier",
    "je ne suis pas infirmier, je peux le devenir ?", "pourquoi je ne peux pas faire infirmier ?",
    "je ne veux pas rater infirmier", "pas forcément infirmier",
])
def test_doubt_is_not_a_refusal(db, nurse, question):
    assert "Licence en sciences infirmières" in decide(db, nurse, question)["choices"]


def test_not_only_adds_the_other_programs(db, nurse):
    assert len(decide(db, nurse, "pas seulement infirmier")["choices"]) > 1


@pytest.mark.parametrize("question", [
    "je suis faible en informatique, que me conseillez-vous ?",
    "je ne veux pas payer cher pour une formation en informatique",
    "je n'aime pas les maths, je veux faire informatique",
    "je n'ai pas fait informatique au lycée, quelle formation me conseillez-vous ?",
])
def test_negation_about_something_else_keeps_computer_science(db, nurse, question):
    assert "licence en informatique" in shown(decide(db, nurse, question))


def test_disliked_program_is_refused(db, nurse):
    assert "licence en informatique" not in shown(decide(db, nurse, "je n'aime pas l'informatique, que me conseillez-vous ?"))


def test_program_asked_after_the_refusal_is_kept(db, nurse):
    decision = decide(db, nurse, "non pas infirmier, informatique")
    assert list(decision["choices"]) == ["Licence en informatique"]


def test_several_refusals(db, nurse):
    for question in ("ni infirmier ni ISB", "autre que infirmier et ISB", "pas infirmier et pas ISB"):
        text = shown(decide(db, nurse, question))
        assert "infirm" not in text and "isb" not in text and "business" not in text


def test_refused_institution(db, nurse):
    assert "isb" not in shown(decide(db, nurse, "quelle formation me conseillez-vous, pas ISB"))
    decision = decide(db, nurse, "quelle formation me conseillez-vous sauf IIT ?")
    # 2I2S est enregistré sous IIT mais affiché à part : il est conservé.
    assert "iit" not in shown(decision) and "2I2S" in decision["institutions"].values()


def test_only_the_named_specialty_is_refused(db, nurse):
    text = shown(decide(db, nurse, "quelle spécialité de licence informatique choisir, pas cybersécurité"))
    assert "cyber" not in text and "big data" in text


def test_only_the_named_engineering_program_is_refused(db):
    engineer = Profile(academic_level="Licence", preferred_language="fr", interests="construction")
    decision = decide(db, engineer, "quel cycle ingénieur me conseillez-vous, sauf génie civil ?")
    assert "genie civil" not in shown(decision) and "genie industriel" in shown(decision)


def test_refusal_lasts_until_the_program_is_asked_again(db, nurse):
    refusal, question = "Je ne veux pas faire infirmier", "quelle formation me conseillez-vous ?"
    assert "infirm" not in shown(decide(db, nurse, question, [refusal]))
    assert "infirm" not in shown(decide(db, nurse, "donnez-moi une licence", [refusal]))
    # Demander un fait n'annule pas le refus.
    assert "infirm" not in shown(decide(db, nurse, question, [refusal, "combien coûte infirmier ?"]))
    assert "infirm" in shown(decide(db, nurse, "finalement je veux faire infirmier", [refusal]))


def test_nothing_left_is_said(db, nurse):
    decision = decide(db, nurse, "tout sauf IIT, ISB, 2I2S et ISA")
    assert decision["choices"] == {}
    assert "ne reste aucune formation" in decision["reply"]


@pytest.mark.parametrize(("question", "tracks", "institutions"), [
    ("sauf IIT, ISB et 2I2S", {"health"}, {"IIT", "ISB"}),
    ("autre que infirmier, informatique ?", {"health"}, set()),
    ("ma n7ebch infirmier", {"health"}, set()),
    ("je ne veux pas de prépa ni d'architecture", {"prepa", "architecture"}, set()),
    ("quels bacs sont acceptés en licence informatique ?", set(), set()),
    ("il n'y a pas d'informatique à l'ISB ?", set(), set()),
    ("je ne veux pas abandonner l'informatique", set(), set()),
])
def test_reading_of_refusals(question, tracks, institutions):
    from app.orientation_rules import read_exclusions

    found = read_exclusions(question)[0]
    assert (set(found.tracks), set(found.institutions)) == (tracks, institutions)


def test_empty_profile_does_not_list_the_refused_program(db):
    reply = normalize(decide(db, Profile(preferred_language="fr"), "je ne veux pas faire infirmier")["reply"])
    assert "infirm" not in reply and "profil" in reply


def test_chat_sends_the_original_refusal_to_the_rules(db, nurse, monkeypatch):
    # La question peut être reformulée par le modèle : le refus d'origine reste appliqué.
    monkeypatch.setattr("app.main.rag_answer", lambda question, decide, **_: {
        "reply": decide("quelle formation infirmier me conseillez-vous ?")["reply"], "sources": [], "mode": "orientation",
    })
    history = [{"sender": "user", "text": "je ne veux pas faire infirmier"}]
    reply = _answer_candidate_question(db, nurse, history, "et sinon ?")["reply"]
    assert "infirm" not in normalize(reply)


def test_model_text_naming_a_refused_program_is_rejected(db, nurse):
    question = "je ne veux pas faire infirmier"
    good = (
        "La Licence en informatique de l'IIT vous convient : votre note de 14/20 en informatique est un atout. "
        "Consultez son programme pour préparer votre choix."
    )
    bad = good + " La licence infirmière reste aussi intéressante."

    class Model:
        prompts = []
        replies = [bad, good]

        def invoke(self, prompt, **_):
            self.prompts.append(prompt)
            return json.dumps({"reflexion": "", "choix": "Licence en informatique", "message": self.replies.pop(0)})

    agent = AgenticRAG.__new__(AgenticRAG)
    agent.llm_json = Model()
    decision = decide(db, nurse, "je ne veux pas faire infirmier, informatique ?")
    state = {"question": question, "profile": nurse, "decision": decision, "docs": []}
    result = agent._advise(state)
    assert "refusé au contrôle" in result["steps"][0]
    assert "infirm" not in normalize(result["answer"])
    # Les intérêts envoyés au modèle ne remettent pas en avant la formation refusée.
    assert "Sciences Infirmières" not in Model.prompts[0]


def test_grade_of_a_refused_subject_can_still_be_cited(db, nurse):
    from app.advice_control import find_errors

    decision = decide(db, nurse, "je n'aime pas l'informatique, plutôt architecture")
    message = (
        "Architecture, à l'ISA, correspond à votre goût pour le design. Votre moyenne de 15/20 est un atout, "
        "et vos 14/20 en informatique aideront pour les outils numériques."
    )
    def refused(text):
        return any("refusé" in error for error in find_errors(text, nurse, decision, "Architecture"))

    assert not refused(message)
    assert refused(message + " La licence en informatique reste possible.")

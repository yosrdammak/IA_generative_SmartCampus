"""Lot 4 : notes utilisées, refus du mastère, langue du message et modèle de recherche."""


import re

import pytest

from app import agentic_rag, main
from app.advice_control import find_errors, profile_facts
from app.agentic_rag import AgenticRAG
from app.orientation import answer_orientation_request, decide_orientation, is_orientation_advice
from app.orientation_rules import profile_from_text, target_tracks
from tests.test_exclusions import db, nurse  # noqa: F401
from tests.test_facts import DOCS, INFO, agent

ASK = "quelle formation me conseillez-vous ?"


def user(*texts):
    return [{"sender": "user", "text": text} for text in texts]


@pytest.fixture
def rules_answer(monkeypatch):
    """Le modèle est remplacé par la décision des règles ; la langue reçue est gardée."""
    seen = {}

    def answer(question, decide, language="fr", history=None, profile=None):
        seen.update(question=question, language=language, history=history)
        if is_orientation_advice(question):
            return {"reply": decide(question)["reply"], "sources": [], "mode": "orientation"}
        return {"reply": "Réponse", "sources": [], "mode": "rag"}

    monkeypatch.setattr(main, "rag_answer", answer)
    return seen


# ── Notes données dans le chat ──────────────────────────────────────────────

def test_grades_from_the_chat_are_shown_with_the_profile_value(db, nurse, rules_answer):  # noqa: F811
    talk = user("mon note en math est 15 et physique 17, j'ai 13 en gestion")
    reply = main._answer_candidate_question(db, nurse, talk, ASK)["reply"]
    assert "Mathématiques 15/20 (donnée dans le chat ; profil : 7/20)" in reply
    assert "17/20 (donnée dans le chat ; profil : 11/20)" in reply
    assert "13/20 (donnée dans le chat)" in reply
    assert nurse.subject_grades["mathematiques"] == 7
    fallback = answer_orientation_request(db, nurse, ASK, [talk[0]["text"]])["reply"]
    assert "profil : 7/20" in fallback


def test_no_notice_without_a_new_grade(db, nurse, rules_answer):  # noqa: F811
    for talk in ([], user("j'ai 7 en maths")):
        assert "donnée dans le chat" not in main._answer_candidate_question(db, nurse, talk, ASK)["reply"]


@pytest.mark.parametrize("correction", [
    "non, en math j'ai 9", "en fait en maths c'est 9", "j'ai eu 9 en math", "pas 15 en maths mais 9", "9 et pas 15 en maths",
])
def test_corrected_grade_replaces_the_first_one(correction):
    known, _ = profile_from_text(["ma note en math est 15", correction])
    assert known.subject_grades == {"mathematiques": 9}


# ── Mastère et contrôle ─────────────────────────────────────────────────────

@pytest.mark.parametrize("question", [
    "puis-je faire un MBA à l'ISB ?", "je veux faire un mastère", "je veux un master en informatique", "I want an MBA at ISB",
])
def test_master_is_refused_with_its_reason(db, nurse, question):  # noqa: F811
    decision = decide_orientation(db, nurse, question)
    assert decision["refused"] and "licence" in decision["reason"] and "master" not in decision["choices"].values()


def test_master_stays_open_after_a_licence(db, nurse):  # noqa: F811
    nurse.academic_level = "Licence"
    assert not decide_orientation(db, nurse, "puis-je faire un MBA à l'ISB ?")["refused"]
    nurse.academic_level = "Bac"
    assert not decide_orientation(db, nurse, "je veux une licence à l'ISB puis un MBA")["refused"]


def test_reason_is_written_by_the_code(db, nurse):  # noqa: F811
    decision = decide_orientation(db, nurse, "puis-je faire un MBA à l'ISB ?")
    choice = next(iter(decision["choices"]))
    text = f"{choice} (ISB) est une première étape possible : votre moyenne de 15/20 est un atout. Consultez son programme."
    made = agent(data=[{"reflexion": "", "choix": choice, "message": text}])
    answer = made._advise({"question": "MBA", "profile": nurse, "decision": decision, "docs": []})["answer"]
    assert answer.startswith("Non, pas à ce stade") and "licence" in answer.split("\n")[0] and text in answer


def test_control_rejects_eligibility_and_hidden_unrelated_grade(nurse):  # noqa: F811
    choice = "Licences en business et management"
    decision = {"reply": "", "choices": {choice: "business"}, "institutions": {choice: "ISB"}, "refused": False, "single": False}
    base = f"{choice} (ISB) vous convient, avec une moyenne de 15/20. "
    assert find_errors(base, nurse, decision, choice) == []
    assert find_errors(base + "Vous êtes éligible.", nurse, decision, choice)
    assert find_errors(base + "Le marketing vous irait, avec une note de 14/20 en informatique.", nurse, decision, choice)


def test_model_only_receives_the_grades_of_the_proposed_programs(nurse):  # noqa: F811
    assert "notes_bac" not in profile_facts(nurse, tracks={"business"})
    assert len(profile_facts(nurse, tracks={"licence_info"})["notes_bac"]) == 1


# ── Langue ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("text", "profile_language", "expected"), [
    ("What are the fees of the computer science bachelor?", "fr", "en"),
    ("I want to work in software development", "fr", "en"),
    ("Quels sont les frais de la licence ?", "en", "fr"),
    ("ما هي مصاريف الإعلامية ؟", "en", "fr"),
    ("شنوة frais الإعلامية ؟", "en", "fr"),
    ("chnou tansa7ni na9ra ?", "en", "fr"),
    ("Do you have housing?", "fr", "en"), ("fees?", "fr", "fr"), ("IIT ?", "en", "en"), ("MBA", "fr", "fr"),
])
def test_language_of_the_message(text, profile_language, expected):
    from app.language import message_language
    assert message_language(text, profile_language) == expected


@pytest.mark.parametrize(("text", "track"), [
    ("أريد أن أدرس الإعلامية", "licence_info"), ("أريد أن أصبح ممرضا", "health"), ("أحب الهندسة المعمارية", "architecture"),
    ("أريد دراسة التسويق", "business"), ("هل يمكنني الالتحاق بالماجستير ؟", "master"), ("أريد أن أصبح مهندسا", "engineering"),
])
def test_arabic_request_is_understood(text, track):
    from app.language import to_french
    assert target_tracks(to_french(text)) == {track} and is_orientation_advice(to_french(text))


ARABIC = re.compile(r"[؀-ۿ]")


def arabic(db, profile, question, *talk):  # noqa: F811
    return main._answer_candidate_question(db, profile, user(*talk), question)["reply"]


def test_arabic_advice_is_answered_in_french(db, nurse, rules_answer):  # noqa: F811
    reply = arabic(db, nurse, "أريد أن أدرس الإعلامية")
    assert "Licence en informatique (IIT)" in reply and "14/20" in reply and not ARABIC.search(reply)
    assert "infirmières" in arabic(db, nurse, "بماذا تنصحني ؟")
    assert "infirmières" not in arabic(db, nurse, "لا أريد التمريض")
    reply = arabic(db, nurse, "أريد ماجستير")
    assert "licence" in reply.lower() and not ARABIC.search(reply)
    notes = arabic(db, nurse, "أريد الدخول إلى المرحلة التحضيرية", "عندي 15 في الرياضيات")
    assert "15/20" in notes and not ARABIC.search(notes)


def test_language_and_translated_question_reach_the_agent(db, nurse, rules_answer):  # noqa: F811
    arabic(db, nurse, "كم مدة الإجازة في الإعلامية ؟")
    assert rules_answer["language"] == "fr" and "duree" in rules_answer["question"]
    main._answer_candidate_question(db, nurse, [], "What are the fees of the computer science bachelor?")
    assert rules_answer["language"] == "en"


@pytest.mark.parametrize(("language", "expected"), [("en", "I do not know")])
def test_fixed_answers_follow_the_language(language, expected):
    from app.fact_control import missing_duration
    made = agent()
    assert made._fallback({"language": language})["answer"].startswith(expected)
    greeting = made._direct({"intent": "chitchat", "language": language})["answer"]
    assert "Bonjour" not in greeting and "SmartCampus" in greeting
    text, _ = missing_duration("duree licence informatique", DOCS, language)
    assert "omar@iit.ens.tn" in text and "La durée" not in text


def test_reply_written_in_arabic_is_refused():
    from app.advice_control import find_errors
    from app.fact_control import fact_errors
    from app.orientation_rules import profile_from_text
    question = "frais licence informatique"
    assert fact_errors("Les frais sont de 667 DT", question, [INFO]) == []
    assert "français" in fact_errors("المصاريف 667 دينار", question, [INFO])[0]
    assert "anglais" in fact_errors("المصاريف 667 دينار", question, [INFO])[0]
    decision = {"reply": "", "choices": {"Licence en informatique": "licence_info"}, "institutions": {}, "refused": False, "single": False}
    errors = find_errors("أنصحك بالإجازة", profile_from_text([])[0], decision, "Licence en informatique")
    assert any("français" in error for error in errors)


def test_citation_with_a_word_is_understood():
    from app.fact_control import cited_sources
    assert cited_sources("667 DT [FICHE IIT-024]", DOCS) == ("667 DT [IIT-024]", [INFO])


# ── Vitesse ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("setting", "expected"), [(None, 0), ("0", 0), ("", None), ("99", 99)])
def test_search_model_runs_on_the_processor_by_default(monkeypatch, setting, expected):
    monkeypatch.delenv("RAG_EMBED_NUM_GPU", raising=False)
    if setting is not None:
        monkeypatch.setenv("RAG_EMBED_NUM_GPU", setting)
    assert agentic_rag.embedding_options().get("num_gpu") == expected


def test_advice_gives_no_address_from_another_program(nurse):  # noqa: F811
    choice = "Licences en business et management"
    decision = {"reply": "", "choices": {choice: "business"}, "institutions": {choice: "ISB"}, "refused": False, "single": False}
    good = f"{choice} (ISB) vous convient, avec une moyenne de 15/20. Consultez son programme."
    made = agent(data=[{"choix": choice, "message": f"{good} Écrivez à archi@iit.ens.tn."}, {"choix": choice, "message": good}])
    architecture = type(INFO)("IIT-021", "archi", "Architecture", "Architecture. Contact : archi@iit.ens.tn")
    state = {"question": "", "profile": nurse, "decision": {**decision, "details": ""}, "docs": [architecture]}
    answer = made._advise(state)["answer"]
    assert "@" not in answer and "archi@" not in made.llm_json.prompts[0]


def test_average_is_not_presented_as_a_subject_grade(nurse):  # noqa: F811
    from app.advice_control import citable_grades
    assert "pas une note de matière" in citable_grades(nurse, "business")["moyenne du bac"]

"""Règles d'orientation : cycle accessible, notes et faits donnés dans le chat."""

from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import main
from app.database import Base
from app.models import Filiere, Program
from app.orientation import answer_orientation_request, consult_published_programs, decide_orientation, is_orientation_advice
from app.orientation_rules import evaluate_track, profile_from_text, target_tracks
from app.studies import study_level
from app.programs_sync import sync_filiere_programs
from app.services import normalize

FILIERES = [  # Catalogue réel de l'administration : aucun critère renseigné.
    ("Cycle_Preparatoire", "IIT", "Prépa"), ("Architecture_ISA", "ISA", "Licence"),
    ("Licences_Technologiques", "IIT", "Licence"), ("Departement_Informatique_TIC", "IIT", "Ingénierie"),
    ("Genie_Civil", "IIT", "Ingénierie"), ("IIT_Genie_des_Procedes", "IIT", "Ingénierie"),
    ("Mastere_Industries", "IIT", "Master"), ("2I2S_Licence_Sciences_Infirmieres", "IIT", "Licence"),
    ("ISB", "ISB", "Licence"),
]


def rules_only(question, decide, **_context):
    """Remplace le modèle : renvoie le texte des règles que l'agent recevrait."""
    assert is_orientation_advice(question), "la question doit être reconnue comme un conseil"
    return {"reply": decide(question)["reply"], "sources": [], "mode": "orientation"}


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        for name, institution, level in FILIERES:
            session.add(Filiere(slug=name.lower(), label=name, etablissement=institution, niveau=level))
        session.add(Program(name="[Démo] Génie logiciel et IA", institution="IIT",
                            category="Ingénierie", published=True))
        session.flush()
        sync_filiere_programs(session)
        session.commit()
        yield session
    engine.dispose()


def candidate(average=None, section="mathematiques", level="Bac", **grades):
    known, _ = profile_from_text([], None)
    known.academic_level, known.bac_section = level, section
    known.bac_average, known.subject_grades = average, grades
    return known


def tracks(db, profile, key="eligible"):
    return {match["track"]: match["recommendation"] for _, match in consult_published_programs(db, profile)[key]}


@pytest.mark.parametrize("level", ["Bac", "Terminale", "", "Licence 1", "L2", "1ère année prépa"])
def test_second_cycle_is_never_recommended_before_prepa_or_licence(db, level):
    profile = candidate(18, level=level, mathematiques=19, physique=19, informatique=19, svt=19)
    assert not {"engineering", "master"} & set(tracks(db, profile))
    reply = answer_orientation_request(db, profile, "Je veux faire génie civil")["reply"]
    assert reply.startswith("Non, pas à ce stade")
    assert "cycle préparatoire ou une licence" in reply
    assert "Pour y arriver, commencez par" in reply and "ISB" not in reply


def test_second_cycle_opens_with_the_right_level(db):
    assert "engineering" in tracks(db, candidate(12, level="Prépa 2"))
    assert "master" not in tracks(db, candidate(12, level="Prépa 2"))
    assert "master" in tracks(db, candidate(12, level="Licence"))
    reply = answer_orientation_request(
        db, candidate(12, level="Licence"), "Puis-je faire un cycle en génie civil ?"
    )["reply"]
    assert reply.startswith("Oui") and "Génie Civil" in reply and "Procédés" not in reply


@pytest.mark.parametrize("text,year,expected", [
    ("bac", None, 0), ("Bac science", 2025, 0), ("Bac+2", None, 2), ("Licence 3", None, 3),
    ("master", None, 5), ("Licence", 2999, 0), ("", None, None),
])
def test_study_level(text, year, expected):
    if text == "Bac science":
        year = None
    assert study_level(SimpleNamespace(academic_level=text, bac_year=year)) == expected


@pytest.mark.parametrize("track,grades,status", [
    ("licence_info", {"informatique": 13}, "recommended"),
    ("licence_info", {"informatique": 12.9}, "possible"),
    ("licence_info", {"informatique": 10}, "possible"),
    ("licence_info", {"informatique": 9.9}, "not_recommended"),
    ("licence_info", {"algo_prog": 16, "sti": 12}, "recommended"),
    ("prepa", {"mathematiques": 13, "physique": 13}, "recommended"),
    ("prepa", {"mathematiques": 18, "physique": 12}, "possible"),
    ("prepa", {"mathematiques": 18, "physique": 9}, "not_recommended"),
    ("prepa", {"mathematiques": 18}, "possible"),
    ("health", {"svt": 14}, "recommended"),
    ("health", {"svt": 9}, "not_recommended"),
])
def test_key_subject_thresholds(track, grades, status):
    assert evaluate_track(track, candidate(14, **grades)).status == status


@pytest.mark.parametrize("average,status", [
    (9.99, "not_recommended"), (10, "recommended"), (14.99, "recommended"), (15, "possible"), (None, "possible"),
])
def test_isb_average_range(average, status):
    assert evaluate_track("business", candidate(average)).status == status


def test_bac_section_limits_come_from_official_documents():
    assert evaluate_track("prepa", candidate(16, "lettres", mathematiques=16, physique=16)).status == "not_recommended"
    assert evaluate_track("health", candidate(16, "lettres", svt=16)).status == "possible"


def test_reply_matches_a_real_profile(db):
    profile = candidate(11, mathematiques=7, physique=7, svt=9, informatique=19)
    profile.city = "Campus El Ons"  # Les filières sont publiées avec la ville « Sfax ».
    assert tracks(db, profile) == {
        "licence_info": "recommended", "business": "recommended", "architecture": "possible",
    }
    reply = answer_orientation_request(db, profile, "Quelle formation correspond à mon profil ?")["reply"]
    assert "Licence en informatique (IIT) — recommandé" in reply
    assert "Mathématiques 7/20, inférieur à 10" in reply
    assert "2e cycle" in reply
    assert "[Démo]" not in reply and "_" not in reply


def test_average_below_ten_recommends_nothing(db):
    assert consult_published_programs(db, candidate(9, informatique=15))["status"] == "no_match"


def test_facts_written_in_chat_complete_the_profile():
    known, target = profile_from_text([
        "J'ai eu mon bac info avec 14,5 de moyenne, 15 en info 12 en maths et physique : 11",
        "tu me conseilles la prépa ?",
    ], candidate(8, "lettres", level="Licence"))
    assert known.academic_level.endswith("bac") or study_level(known) == 0
    assert (known.bac_section, known.bac_average) == ("informatique", 14.5)
    assert known.subject_grades == {"informatique": 15, "mathematiques": 12, "physique": 11}
    assert target_tracks(target) == {"prepa"}

    known, target = profile_from_text(["J'ai une licence en informatique, quel mastère me conseillez-vous ?"])
    assert study_level(known) == 3
    assert target_tracks(target) == {"master"}
    known, target = profile_from_text(["Je veux faire une licence après le bac"])
    assert study_level(known) is None and "licence_info" in target_tracks(target)


@pytest.mark.parametrize("question,advice", [
    ("ena bac lettre est ce que il ya des foramtion compatibe pur mon cas", True),
    ("tu recommende le cycle prepa selon mon profil et mes notes", True),
    ("Puis-je entrer en cycle ingénieur après le bac ?", True),
    ("Quels sont les frais de la formation adaptée à mon profil ?", False),
    ("Quelles formations proposez-vous ?", False),
    ("donner des info sur le science infirmière", False),
])
def test_advice_detection_keeps_factual_questions_for_rag(question, advice):
    assert is_orientation_advice(question) is advice


def test_typo_targets_nursing():
    assert target_tracks(normalize("tu recommande le parcours science inferliere")) == {"health"}


def test_guest_advice_follows_the_rules_without_llm(db, monkeypatch):
    monkeypatch.setattr(main, "rag_answer", rules_only)
    ask = lambda text, history=(): main.rag_chat_guest(  # noqa: E731
        main.RagGuestChatIn(message=text, history=list(history)), db=db
    )["reply"]
    assert "Après le bac" in ask("Quelle formation choisir ?")
    history = [{"sender": "user", "text": "J'ai mon bac sciences exp, 13 de moyenne, 16 en svt"}]
    reply = ask("Quelle formation me conseilles-tu ?", history)
    assert "Licence en sciences infirmières (2I2S) — recommandé" in reply


def test_english_reply(db):
    profile = candidate(14, mathematiques=8, physique=14, informatique=15)
    profile.preferred_language = "en"
    reply = answer_orientation_request(db, profile, "Which program would you recommend for my profile?")["reply"]
    assert "Bachelor in computer science (IIT) — recommended" in reply
    assert "Mathematics 8/20, below 10" in reply
    assert "recommandé" not in reply


def test_mixed_question_keeps_facts_and_states_the_rule(db, monkeypatch):
    monkeypatch.setattr(main, "rag_answer", lambda *a, **k: {
        "reply": "Conditions officielles.", "sources": [{"id": "IIT-036"}], "mode": "rag",
    })
    question = "Quelles sont les conditions d'admission en génie civil, et puis-je y entrer avec mon bac ?"
    reply = main._answer_candidate_question(db, candidate(15), [], question)["reply"]
    assert reply.startswith("Non, pas directement") and reply.endswith("Conditions officielles.")


@pytest.mark.parametrize("question", [
    "prposer moi un seul choix d'apres mes centre d'interet et mes notes",
    "donner moi les licence qui ça marche avec mes centre d'interets",
])
def test_reported_questions_never_reach_the_llm(db, monkeypatch, question):
    monkeypatch.setattr(main, "rag_answer", rules_only)
    profile = candidate(11, mathematiques=7, physique=7, svt=9, informatique=19)
    profile.interests = "Cybersécurité & Réseaux, Cloud & DevOps"
    reply = main._answer_candidate_question(db, profile, [], question)["reply"]
    assert "Licence en informatique (IIT) — recommandé" in reply
    assert "Génie Informatique" not in reply
    if "un seul" in question:
        assert reply.count("•") == 1


def test_fees_of_the_suitable_program_combine_rules_and_facts(db, monkeypatch):
    def rag(question, **context):
        assert "Licence en informatique" in question
        return {"reply": "667 DT.", "sources": [], "mode": "rag"}

    monkeypatch.setattr(main, "rag_answer", rag)
    reply = main._answer_candidate_question(
        db, candidate(14, informatique=16), [], "Quels sont les frais de la formation adaptée à mon profil ?"
    )["reply"]
    assert reply.startswith("• Licence en informatique") and reply.endswith("667 DT.")


SPECIALTY_QUESTIONS = [
    "il ya plusier specialiré en licene info qu'elle est la meilleur chox",
    "quelle specailté licence specifiquement",
    "donner moi les sepecialieté de licnece info",
    "quelles sont les spécialités de la licence en informatique ?",
]


@pytest.mark.parametrize("question", SPECIALTY_QUESTIONS)
def test_specialties_of_the_licence_are_listed_for_a_bachelor(db, monkeypatch, question):
    monkeypatch.setattr(main, "rag_answer", rules_only)
    profile = candidate(11, mathematiques=7, physique=7, svt=9, informatique=19)
    profile.interests = "Cybersécurité & Réseaux, Cloud & DevOps, Intelligence Artificielle & Data"
    reply = main._answer_candidate_question(db, profile, [], question)["reply"]
    assert "Licence Réseaux et Cybersécurité — conseillée pour vous" in reply
    for name in ("Génie Logiciel et Systèmes Intelligents", "Big Data et Analyse", "Systèmes Embarqués"):
        assert f"Licence {name}" in reply
    assert not any(name in reply for name in ("GLID", "ARSI", "SDIA", "ingénieur"))


def test_specialty_question_follows_the_conversation_and_the_level(db):
    ask = lambda profile, text, previous: answer_orientation_request(db, profile, text, previous)["reply"]  # noqa: E731
    marketing = ask(candidate(12, informatique=19), "quelle spécialité choisir ?", ["parle moi de l'isb"])
    assert "Marketing, Distribution" in marketing
    engineer = ask(candidate(12, level="Prépa 2"), "quelle spécialité en génie informatique ?", [])
    assert "GLID" in engineer and "Licence Réseaux" not in engineer


def test_agent_receives_every_possible_program(db):
    profile = candidate(11, mathematiques=7, physique=7, svt=9, informatique=19)
    decision = decide_orientation(db, profile, "donner moi selon mes notes les formations possible")
    assert decision["details"].startswith("Formations possibles pour vous :")
    assert decision["details"].count("•") == 3

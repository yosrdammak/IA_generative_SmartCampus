"""Lot 2 : notes présentées à tort comme atouts, et métiers cités par le candidat."""

import pytest

from app.advice_control import find_errors
from app.orientation import decide_orientation, is_orientation_advice
from app.orientation_rules import profile_from_text, read_exclusions, target_tracks
from app.services import normalize
from tests.test_exclusions import db, nurse, shown  # noqa: F401

DECISION = {
    "reply": "", "choices": {"Architecture": "architecture"}, "institutions": {"Architecture": "ISA"},
    "refused": False, "single": False,
}
BASE = "Architecture, à l'ISA, vous convient avec votre moyenne de 15/20. "


@pytest.fixture
def profile():
    known, _ = profile_from_text([])
    known.academic_level, known.bac_section, known.bac_average = "Bac", "mathematiques", 15
    known.subject_grades = {
        "mathematiques": 7, "physique": 11, "svt": 18, "informatique": 10, "anglais": 17, "sport": 20,
    }
    return known


def errors(profile, sentence, choice="Architecture", track="architecture", institution="ISA", base=BASE, **changes):
    decision = DECISION | {"choices": {choice: track}, "institutions": {choice: institution}} | changes
    return find_errors(base + sentence, profile, decision, choice)


@pytest.mark.parametrize("sentence", [
    "Vos notes de 7/20 en maths et 18/20 en SVT suggèrent une solide capacité.",
    "Vos maths (7/20) et votre SVT (18/20) sont excellentes.",
    "Vous excellez en maths (7/20).",
    "Vos 7/20 en maths suggèrent une capacité d'analyse.",
    "Vos 7/20 en mathématiques correspondent parfaitement à cette formation.",
    "Avec 7/20 en maths, vous avez une bonne base.",
    "7/20 in maths and 18/20 in SVT show a strong ability.",
])
def test_weak_grade_is_never_a_strength(profile, sentence):
    assert any("n'est pas un point fort" in error for error in errors(profile, sentence))


@pytest.mark.parametrize("sentence", [
    "Votre moyenne est solide, malgré 7/20 en maths.",
    "Votre bonne moyenne compense vos 7/20 en maths.",
    "Vos 7/20 en maths restent à renforcer.",
    "La prépa est déconseillée : 7/20 en maths, inférieur à 10/20.",
])
def test_weak_grade_can_be_cited_as_a_weakness(profile, sentence):
    assert errors(profile, sentence) == []


@pytest.mark.parametrize("sentence", [
    "Travaillez votre anglais (17/20), encore faible.", "Améliorer votre anglais serait bénéfique.",
    "Les cours sont en anglais, donc améliorer cette langue serait bénéfique.",
])
def test_strong_grade_is_not_a_weakness(profile, sentence):
    assert any("n'est pas un point faible" in error for error in errors(profile, sentence))


def test_only_the_criteria_of_the_program_are_arguments(profile):
    unrelated = "Votre note de 18/20 en SVT correspond bien à cette formation."
    assert any("critère" in error for error in errors(profile, unrelated))
    nursing = "La Licence en sciences infirmières de 2I2S vous convient. "
    assert errors(profile, unrelated, "Licence en sciences infirmières", "health", "2I2S", base=nursing) == []
    # Sans moyenne ni matière clé, n'importe quelle note réelle reste citable.
    profile.bac_average = None
    assert errors(profile, unrelated, base="Architecture, à l'ISA, vous convient. ") == []


def test_possible_program_is_not_presented_as_ideal(profile):
    choice = "Licence en informatique"
    args = (choice, "licence_info", "IIT")
    status = {"statuses": {choice: "possible"}}
    ideal = "La Licence en informatique est idéale pour vous, avec 10/20 en informatique."
    fair = "La Licence en informatique est possible, mais vos 10/20 en informatique sont à renforcer."
    assert errors(profile, ideal, *args, base="", **status)
    assert errors(profile, fair, *args, base="", **status) == []


@pytest.mark.parametrize(("question", "track"), [
    ("I want to work in software development", "licence_info"),
    ("I want to become a software engineer", "licence_info"),
    ("I want to be a developer", "licence_info"),
    ("I like data science and AI", "licence_info"),
    ("I want to work in networks", "licence_info"),
    ("je veux travailler dans le développement", "licence_info"),
    ("je veux travailler dans l'intelligence artificielle", "licence_info"),
    ("I want to become a nurse", "health"),
    ("I'm interested in healthcare", "health"),
    ("I want to work in renewable energy", "licence_tech"),
    ("robotics is my passion, what should I study?", "licence_tech"),
    ("I want to study civil engineering", "engineering"),
    ("I want to become an engineer", "engineering"),
    ("I want to work in banking", "business"),
])
def test_career_leads_to_its_program(question, track):
    assert target_tracks(normalize(question)) == {track}
    assert is_orientation_advice(question)


@pytest.mark.parametrize("question", [
    "j'ai 15 de moyenne", "je m'intéresse au développement durable", "I want to know more", "what is AI?",
    "je veux des informations sur le parcours data",
])
def test_other_sentences_are_not_career_advice(question):
    assert not is_orientation_advice(question)


def test_social_networks_are_marketing():
    assert target_tracks("je veux travailler dans les reseaux sociaux") == {"business"}


def test_software_goal_offers_computer_science_only(db, nurse):  # noqa: F811
    decision = decide_orientation(db, nurse, "I want to work in software development")
    assert list(decision["choices"]) == ["Licence en informatique"] and not decision["refused"]
    assert not {"glid", "business", "infirmieres"} & set(shown(decision).split())
    nurse.subject_grades = {"informatique": 10}
    decision = decide_orientation(db, nurse, "I want to work in software development")
    assert decision["statuses"] == {"Licence en informatique": "possible"}


def test_engineer_goal_after_the_bac_shows_the_path(db, nurse):  # noqa: F811
    decision = decide_orientation(db, nurse, "I want to become an engineer")
    assert decision["refused"] and "engineering" not in decision["choices"].values()


def test_refused_career_in_english():
    assert "logiciel" in read_exclusions("I don't want software development")[0].specialties
    assert "health" in read_exclusions("I don't want to be a nurse")[0].tracks

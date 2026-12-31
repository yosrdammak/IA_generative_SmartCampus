import itertools
import random
import re

import pytest

from app.quiz_agent import PersonalizedQuizAgent
from app.quiz_bank import BAC, DOMAIN_ITEMS, PREPA, _format, build
from app.quiz_topics import find_domain, quiz_level

ALL_ITEMS = [item for group in (*BAC.values(), PREPA, *DOMAIN_ITEMS.values()) for item in group]
LEVELS = ("Bac", "Prépa 2", "Licence", "Master")
FORMATIONS = {
    "IIT Cycle_Preparatoire": "Cycle préparatoire", "ISA Architecture_ISA": "Architecture",
    "IIT Licences_Technologiques": "Licences technologiques", "IIT Departement_Informatique_TIC": "Informatique",
    "IIT Genie_Civil": "Génie civil", "IIT IIT_Genie_des_Procedes": "Génie des procédés",
    "IIT Genie_Mecanique": "Génie mécanique", "IIT Genie_Industriel": "Génie industriel",
    "IIT Mastere_Industries": "Génie industriel", "IIT 2I2S_Licence_Sciences_Infirmieres": "Sciences infirmières",
    "ISB ISB": "Business et management",
}


def quiz(orientation="", formation=None, level="Bac", seed=1, messages=None, **profile):
    return PersonalizedQuizAgent().generate_questions(
        orientation, {"academic_level": level, **profile}, messages, formation, random.Random(seed)
    )


def templates(questions):
    """Énoncés sans leurs valeurs, pour comparer les questions entre elles."""
    return {re.sub(r"[\d,A-F]+", "#", question["question"]) for question in questions}


@pytest.mark.parametrize("item", ALL_ITEMS, ids=lambda item: item.text[:40])
def test_every_value_gives_four_distinct_options(item):
    for values in itertools.product(*item.params.values()):
        answers = item.answers(**dict(zip(item.params, values)))
        options = [_format(value, item.digits, item.unit) for value in answers]
        assert len(options) == len(set(options)) == 4, options
    question = build(item, random.Random(0))
    assert question["options"][question["answer"]] in options or item.params
    for name in (*item.params, "ans"):
        assert f"{{{name}}}" not in question["question"] + question["explanation"]


def test_no_question_about_orientation_or_the_candidate():
    banal = re.compile(r"quelle (?:formation|licence|filière)|centres? d.intérêt|votre (?:profil|avenir)|\bIIT\b|\bISB\b", re.I)
    assert not [item.text for item in ALL_ITEMS if banal.search(item.text)]


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("formation", FORMATIONS)
def test_ten_different_questions_for_every_formation_and_level(formation, level):
    for seed in range(5):
        questions = quiz(formation=formation, level=level, seed=seed)
        assert len(questions) == len({q["question"] for q in questions}) == 10
        assert set(questions[0]) == {"question", "options", "answer", "category", "difficulty", "explanation"}


@pytest.mark.parametrize(("formation", "label"), FORMATIONS.items())
def test_every_published_formation_is_recognised(formation, label):
    assert find_domain("mes centres d'intérêt", formation, []).label == label


def test_selected_formation_wins_and_free_text_only_refines_it():
    def label(orientation, formation):
        return find_domain(orientation, formation, []).label

    assert label("cybersécurité", "ISB ISB") == "Business et management"
    assert label("cycle préparatoire", "IIT Genie_Civil") == "Génie civil"
    assert label("cybersécurité", "IIT Departement_Informatique_TIC") == "Réseaux et cybersécurité"
    assert label("marketing digital", "ISB ISB") == "Marketing"
    assert label("Non, la prépa n'est pas adaptée. Choisissez la Licence en informatique.", None) == "Informatique"


def test_messages_then_profile_are_used_when_orientation_is_vague():
    questions = quiz("Compétences générales", level="Licence", messages=["je veux faire du génie civil"])
    assert templates(questions) == templates(quiz("génie civil", level="Licence"))
    assert find_domain("", None, [None, "soins infirmiers"]).label == "Sciences infirmières"


def test_questions_change_with_formation_and_level():
    sets = [templates(quiz("Data", level=level)) for level in LEVELS]
    assert all(a != b for a, b in itertools.combinations(sets, 2))
    assert templates(quiz("Data")) != templates(quiz("Cybersécurité"))


def test_difficulty_follows_the_level():
    def difficulties(level):
        return [q["difficulty"] for q in quiz("Génie logiciel", level=level)]

    assert set(difficulties("Bac")) == {"Fondamental"}
    assert "Avancé" not in difficulties("Licence") and difficulties("Licence").count("Intermédiaire") == 7
    assert difficulties("Master").count("Avancé") == 3 and "Fondamental" not in difficulties("Master")


def test_two_quizzes_differ():
    assert quiz("Data", seed=1) != quiz("Data", seed=2)


@pytest.mark.parametrize(("academic_level", "expected"), [
    ("Bac", "bac"), ("Bac science", "bac"), (None, "bac"), ("Licence 1", "bac"), ("Prépa 2", "prepa"),
    ("Licence", "licence"), ("Licence 2", "licence"), ("Master", "master"), ("Cycle ingénieur", "master"),
])
def test_level_comes_from_the_profile(academic_level, expected):
    assert quiz_level({"academic_level": academic_level}) == expected

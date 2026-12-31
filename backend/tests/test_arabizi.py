"""Arabizi (derja en lettres latines et chiffres) : même décision qu'en français."""

import pytest

from app.language import message_language, to_french
from app.orientation import asks_facts, is_orientation_advice, profile_from_text
from app.orientation_rules import read_exclusions, target_tracks
from app.preinscription import is_application_intent
from app.services import normalize


def decision(text):
    return asks_facts(text), is_orientation_advice(text), target_tracks(text), read_exclusions(text)[0]


@pytest.mark.parametrize(("arabizi", "french"), [
    ("n7eb na9ra informatique", "je veux étudier informatique"),
    ("nheb nakra informatique", "je veux étudier informatique"),
    ("n7eb nwalli infirmier", "je veux devenir infirmier"),
    ("n7eb nod5el lel prepa", "je veux faire la prépa"),
    ("n7eb nodkhel lel prépa", "je veux faire la prépa"),
    ("ma n7ebech el informatique", "je ne veux pas l'informatique"),
    ("man7ebch na9ra informatique", "je ne veux pas étudier informatique"),
    ("ma ya3jebnich el infirmier", "je ne veux pas infirmier"),
    ("9adech les frais mta3 licence info ?", "combien les frais de licence info ?"),
    ("b9adeh el prépa ?", "combien coûte la prépa ?"),
    ("9adeh teswa el prépa ?", "combien coûte la prépa ?"),
    ("9addech men 3am el prépa ?", "combien d'années la prépa ?"),
    ("chnia el wra9 mta3 el inscription ?", "quels sont les documents de l'inscription ?"),
    ("chnowa tonse7ni na9ra ba3d el bac ?", "que me conseillez-vous d'étudier après le bac ?"),
    ("chnia el formations elli tnasebni ?", "quelles formations me correspondent ?"),
    ("n7eb nkoun mohandes informatique", "je veux devenir ingénieur informatique"),
    ("winou el IIT ?", "où est l'IIT ?"),
])
def test_same_decision_as_in_french(arabizi, french):
    assert decision(to_french(arabizi)) == decision(normalize(french)), to_french(arabizi)


def test_refusal_is_not_read_as_an_interest():
    text = to_french("ma n7ebech el informatique")
    refused, rest = read_exclusions(text)
    assert "licence_info" in str(refused) and not target_tracks(rest)


@pytest.mark.parametrize("text", [
    "3andi 12 fel math w 11 fel physique", "jebt 12 fi math w 11 fi physique",
])
def test_grades_are_read(text):
    known, _target = profile_from_text([to_french(text)], None)
    assert known.subject_grades["mathematiques"] == 12 and known.subject_grades["physique"] == 11


def test_application_status_and_french_ou_are_kept():
    assert "ou en est candidature" in to_french("win wselt candidature mte3i ?")
    assert to_french("n7eb na9ra prepa ou licence") == "je veux etudier prepa ou licence"


def test_average_is_read():
    known, _target = profile_from_text([to_french("3andi bac math w mo3adel 14")], None)
    assert known.bac_average == 14 and known.bac_section == "mathematiques"


@pytest.mark.parametrize("text", [
    "je veux faire une licence en informatique", "2I2S propose une licence en 3 ans, niveau B2 en anglais.",
    "I want to study with men and win", "J'ai 12 en math et 11 en physique", "Bac+3 ou L3, 1 200 DT",
    "Data base (BD), big data, a bad grade", "Je viens de Kef, je veux un master", "The deadline is 9 am",
])
def test_french_and_english_are_left_unchanged(text):
    assert to_french(text) == text


@pytest.mark.parametrize("text", ["n7eb na3mel preinscription", "kifech na3mel inscription ?"])
def test_registration_request_is_understood(text, monkeypatch):
    from types import SimpleNamespace

    from app import preinscription

    assert is_application_intent(normalize(to_french(text)))
    monkeypatch.setattr(preinscription, "_preinscription_response", lambda *args: "formulaire")
    assert preinscription.handle_candidate_action(None, SimpleNamespace(role="candidate"), text, []) == "formulaire"


@pytest.mark.parametrize("text", ["n7eb na9ra informatique", "9adeh teswa el prépa ?", "chnowa na9ra ?"])
def test_reply_stays_in_french(text):
    assert message_language(text, "en") == "fr"

"""Après une prépa ou une licence : parcours, rangs et moyenne du bac, sans les notes par matière du bac."""

import pytest

from app.advice_control import citable_grades, find_errors, profile_facts
from app.models import Profile, Program
from app.orientation import answer_orientation_request, consult_published_programs
from app.orientation_rules import assess_program, evaluate_track, profile_from_text
from tests.test_exclusions import db  # noqa: F401

ENGINEER = "Cycle d’ingénieur — Génie Informatique"
BAC = dict(
    bac_section="mathematiques", bac_average=15, preferred_language="fr", interests="Marketing Digital & Business",
    subject_grades={"mathematiques": 7, "physique": 11, "svt": 18, "informatique": 10},
)


def decision(choice=ENGINEER, track="engineering", institution="IIT"):
    return {"reply": "", "choices": {choice: track}, "institutions": {choice: institution}, "refused": False, "single": False}


@pytest.fixture
def prepa():
    return Profile(academic_level="Cycle préparatoire", prepa_track="MP", concours_average=7.95, concours_rank=500, **BAC)


@pytest.fixture
def licence():
    return Profile(
        academic_level="Licence", degree_name="Licence en informatique", degree_average=12.5,
        degree_average_1=9, degree_rank_1=40, degree_average_2=12.5, degree_rank_2=18,
        degree_average_3=16, degree_rank_3=4, **BAC,
    )


def test_chat_profile_keeps_the_studies_done_after_the_bac(prepa, licence):
    assert profile_from_text(["bonjour"], prepa)[0].concours_average == 7.95
    assert profile_from_text(["bonjour"], licence)[0].degree_rank_3 == 4


def test_agent_receives_the_studies_and_not_the_bac_grades(prepa, licence):
    for profile, grade in ((prepa, "7.95/20"), (licence, "9/20 (rang 40, bien)"), (licence, "12.5/20 (rang 18, très bien)")):
        facts = str(profile_facts(profile, tracks={"engineering"}))
        assert grade.split(" ")[0] in facts and "notes_bac" not in facts and "'moyenne_du_bac': '15/20'" in facts
        cited = citable_grades(profile, "engineering")
        assert grade in str(cited) and cited["moyenne du bac"] == "15/20" and "Mathématiques" not in cited
    assert "rang 500, moyen" in str(citable_grades(prepa, "engineering"))
    assert "500, moyen" in str(profile_facts(prepa)) and "rang 18, très bien" in str(profile_facts(licence))


def test_bac_holder_still_uses_the_bac_grades():
    profile = Profile(academic_level="Bac", degree_average=18, **BAC)
    assert "moyenne du bac" in citable_grades(profile, "licence_info")
    assert evaluate_track("prepa", profile).status == "not_recommended"
    # Une première année n'est pas encore un parcours validé.
    assert evaluate_track("prepa", Profile(academic_level="Licence 1", **BAC)).status == "not_recommended"


def test_bac_grades_no_longer_refuse_a_program(prepa, licence):
    for profile in (prepa, licence):
        for track in ("prepa", "licence_info", "business", "health"):
            verdict = evaluate_track(track, profile)
            assert verdict.status == "possible" and "/20" not in " ".join(verdict.text())


def test_control_accepts_real_grades_and_rejects_the_others(prepa, licence):
    def errors(profile, sentence):
        return find_errors(f"{ENGINEER} (IIT) est une suite de votre parcours. {sentence}", profile, decision(), ENGINEER)

    assert errors(licence, "Votre moyenne de licence de 12,5/20 est un atout.") == []
    assert errors(licence, "Votre moyenne de 3e année de 16/20 est un atout, avec le rang 4.") == []
    assert errors(licence, "Votre 1re année à 9/20 reste faible, mais la deuxième année à 12,5/20 progresse.") == []
    assert errors(licence, "Votre moyenne de 1re année de 16/20 est un atout."), "note d'une autre année"
    assert errors(licence, "Votre moyenne de 3e année de 16/20 est un atout, avec le rang 2."), "rang inventé"
    assert errors(licence, "Votre moyenne de 1re année de 9/20 est un atout.")
    assert errors(licence, "Votre moyenne de licence de 17/20 est un atout.")
    assert errors(licence, "Votre moyenne générale de 15/20 est un atout.")
    assert errors(prepa, "Votre moyenne au concours de 7,95/20 reste faible et votre dossier est à renforcer.") == []
    assert errors(prepa, "Votre moyenne au concours de 7,95/20 correspond bien à cette formation.")
    assert errors(prepa, "Avec votre moyenne de 7.95/20, cette formation est bien adaptée.")
    for profile in (prepa, licence):
        assert errors(profile, "Votre moyenne du bac de 15/20 est un atout.") == []
        assert errors(profile, "Votre moyenne du bac de 12/20 est un atout.")
        assert errors(profile, "Votre note de 18/20 en SVT est un atout.")
        assert errors(profile, "Vos notes du bac sont un atout.")
    assert errors(prepa, "Votre rang de 500 au concours en filière MP compte dans votre dossier.") == []
    assert errors(prepa, "Votre rang de 50 au concours en filière MP compte dans votre dossier.")
    assert errors(prepa, "Votre excellent rang de 500 au concours est un atout."), "500 est un rang moyen"


def test_reply_names_the_studies_and_follows_the_degree(db, prepa, licence):  # noqa: F811
    question = "Quelle formation me recommandez-vous selon mon profil ?"
    reply = answer_orientation_request(db, prepa, question)["reply"]
    assert "prépa MP" in reply and "7.95/20" in reply and "rang au concours 500 (moyen)" in reply and "moyenne du bac 15/20" in reply
    reply = answer_orientation_request(db, licence, question)["reply"]
    assert "Licence en informatique" in reply and "1re année 9/20 (rang 40, bien)" in reply and "2e année 12.5/20 (rang 18, très bien)" in reply
    first = consult_published_programs(db, licence)["recommendations"][0][1]
    assert first["label"] == ENGINEER and "continuité" in " ".join(first["rule_reasons"])


def test_bac_subject_grades_do_not_change_the_ranking(db, licence):  # noqa: F811
    def ranking(**bac):
        for field, value in bac.items():
            setattr(licence, field, value)
        return [(m["label"], m["score"]) for _p, m in consult_published_programs(db, licence)["eligible"]]

    assert ranking(bac_average=15) == ranking(subject_grades={"mathematiques": 2})


def test_average_written_in_the_chat_belongs_to_the_studies():
    known, _ = profile_from_text(["j'ai une licence en informatique avec 14 de moyenne"], Profile(**BAC))
    assert known.degree_average == 14 and known.bac_average == 15
    known, _ = profile_from_text(["j'ai une licence, moyenne du bac 12"], Profile(**BAC))
    assert known.bac_average == 12 and known.degree_average is None


def test_catalogue_bac_threshold_applies_to_everyone(licence):
    program = Program(name="Licence Data", institution="IIT", category="Licence", min_average=16)
    bachelier = assess_program(program, Profile(academic_level="Bac", **BAC))
    assert not bachelier["eligible"] and "Moyenne 15/20" in " ".join(bachelier["ineligibility_reasons"])
    assert not assess_program(program, licence)["eligible"]


def statuses(db, **fields):  # noqa: F811
    result = consult_published_programs(db, Profile(preferred_language="fr", interests="projets", **fields))
    return {m["label"].split(" — ")[-1]: m for _p, m in result["eligible"] if m["track"] == "engineering"}


def test_prepa_track_follows_the_official_admission_pages(db):  # noqa: F811
    for track in ("MP", "PC", "PT"):
        found = statuses(db, academic_level="Cycle préparatoire", prepa_track=track)
        assert found["Génie Civil"]["recommendation"] == "recommended"
        assert f"filière {track} acceptée" in " ".join(found["Génie Civil"]["rule_reasons"])
    found = statuses(db, academic_level="Cycle préparatoire", prepa_track="BCPST")
    assert found["Génie Civil"]["recommendation"] == "possible"
    assert "à confirmer" in " ".join(found["Génie Civil"]["rule_reasons"])
    # Ces deux pages acceptent toute prépa, et la filière peut être inconnue.
    assert found["Génie Informatique"]["recommendation"] == found["Génie Industriel"]["recommendation"] == "recommended"
    found = statuses(db, academic_level="Cycle préparatoire", prepa_track="Prépa intégrée")
    assert found["Génie Civil"]["recommendation"] == "recommended"


@pytest.mark.parametrize("degree, accepted", [
    ("Licence en informatique de gestion", True), ("Licence génie logiciel", True),
    ("Licence en mathématiques appliquées", True), ("Licence en marketing", False),
])
def test_degree_follows_the_official_admission_pages(db, degree, accepted):  # noqa: F811
    found = statuses(db, academic_level="Licence", degree_name=degree)
    assert (found["Génie Informatique"]["recommendation"] == "recommended") is accepted
    assert found["Génie Civil"]["recommendation"] == "possible", "liste des licences non publiée"
    assert found["Génie Industriel"]["recommendation"] == "recommended"


def test_missing_ranks_are_requested(db):  # noqa: F811
    question = "Quelle formation me recommandez-vous selon mon profil ?"
    prepa = Profile(academic_level="Cycle préparatoire", prepa_track="PT", preferred_language="fr")
    assert "rang au concours à renseigner" in answer_orientation_request(db, prepa, question)["reply"]
    licence = Profile(academic_level="Licence", degree_name="Licence en informatique", preferred_language="fr")
    assert "résultats de 1re et 2e année à renseigner" in answer_orientation_request(db, licence, question)["reply"]


PREPA_RANKS = [
    (1, "excellent"), (50, "excellent"), (51, "très bien"), (100, "très bien"), (101, "bien"), (200, "bien"),
    (201, "assez bien"), (300, "assez bien"), (301, "moyen"), (500, "moyen"), (501, "passable"), (700, "passable"),
    (701, "faible"), (1000, "faible"), (1001, "à évaluer selon les places et le concours"),
]
LICENCE_RANKS = [
    (1, "excellent"), (10, "excellent"), (11, "très bien"), (20, "très bien"), (21, "bien"), (50, "bien"),
    (51, "assez bien"), (100, "assez bien"), (101, "moyen"), (150, "moyen"), (151, "passable"), (200, "passable"),
    (201, "faible"), (300, "faible"), (301, ""),
]


@pytest.mark.parametrize("label, rank, expected", [
    *(("moyenne au concours", *row) for row in PREPA_RANKS), *(("moyenne de licence", *row) for row in LICENCE_RANKS),
])
def test_rank_appreciation_follows_the_given_tables(label, rank, expected):
    from app.studies import rank_appreciation

    assert rank_appreciation(label, rank) == expected


@pytest.mark.parametrize("rank, sentence, accepted", [
    (40, "Votre excellent rang de 40 au concours est un atout.", True),
    (40, "Votre rang de 40 au concours reste faible.", False),
    (80, "Votre rang de 80 au concours est excellent.", False),
    (80, "Votre très bon rang de 80 au concours est un atout.", True),
    (250, "Votre bon rang de 250 au concours compte.", True),
    (250, "Votre très bon rang de 250 au concours compte.", False),
    (500, "Votre rang de 500 au concours est moyen.", True),
    (500, "Votre rang au concours (rang 500, moyen) compte.", True),
    (500, "Votre rang au concours (rang 500, très bien) compte.", False),
    (500, "Votre rang de 500 au concours est un atout.", False),
    (800, "Votre rang de 800 au concours reste faible.", True),
    (800, "Votre rang de 800 au concours est moyen.", False),
    (1500, "Votre rang de 1500 au concours reste faible.", False),
    (1500, "Votre bon rang de 1500 au concours compte.", False),
])
def test_control_only_accepts_the_right_appreciation(rank, sentence, accepted):
    profile = Profile(academic_level="Cycle préparatoire", prepa_track="MP", concours_rank=rank, **BAC)
    message = f"{ENGINEER} (IIT) est une suite de votre parcours. {sentence}"
    assert (find_errors(message, profile, decision(), ENGINEER) == []) is accepted


def test_control_reads_the_rank_of_the_right_year(licence):
    def errors(sentence):
        return find_errors(f"{ENGINEER} (IIT) est une suite de votre parcours. {sentence}", licence, decision(), ENGINEER)

    licence.degree_rank_1, licence.degree_rank_3 = 220, None
    assert errors("Votre 2e année à 12,5/20 (rang 18, très bien) est un atout.") == []
    assert errors("Votre 2e année à 12,5/20 est un atout, avec un très bon rang de 18.") == []
    assert errors("Votre 2e année à 12,5/20 est un atout ; votre rang de 220 en 1re année reste faible.") == []
    assert errors("Votre 2e année à 12,5/20 est un atout ; votre bon rang de 220 en 1re année aussi.")
    assert errors("Votre rang de 2e année (18) compte, avec 12,5/20.") == [], "« 2e » n'est pas un rang"


def test_rank_appreciation_does_not_change_the_recommendation(db):  # noqa: F811
    def advice(rank):
        found = statuses(db, academic_level="Cycle préparatoire", prepa_track="MP", concours_rank=rank)
        return {label: (match["recommendation"], match["score"]) for label, match in found.items()}

    assert advice(20) == advice(900) == advice(1500)


def test_rank_appreciation_in_english(db):  # noqa: F811
    profile = Profile(academic_level="Cycle préparatoire", prepa_track="MP", concours_rank=80, preferred_language="en")
    reply = answer_orientation_request(db, profile, "Which program do you recommend for my profile?")["reply"]
    assert "entrance exam rank 80 (very good)" in reply

"""Lot 3 : questions de suite, hors sujet, informations absentes et vérification stricte."""

import json

import pytest

from app import agentic_rag
from app.agentic_rag import FALLBACK, AgenticRAG
from app.advice_control import find_errors
from app.fact_control import fact_errors, is_off_topic, missing_duration, resolve_follow_up, same_formation

ASKED = "frais licence informatique"
FEES = "Les frais de la licence en informatique sont de 667 DT. [IIT-024]"


class Doc:
    def __init__(self, id, dept, niveau, text, titre="Titre"):
        self.page_content = text
        self.metadata = dict(id=id, dept=dept, niveau=niveau, titre=titre, categorie="", source="", document="x.pdf")


INFO = Doc("IIT-024", "tic", "Licence", "Licence Réseaux et Cybersécurité. Langue : Français ou anglais. Frais (par 9 mois) : "
           "667 DT (nationaux) / 189 € ; +5 % par an dès la 2e année. Durée : Non indiquée sur le site Contact : omar@iit.ens.tn")
PREPA = Doc("IIT-020", "prepa", "Cycle préparatoire", "Cycle préparatoire intégré. Durée : 2 ans. Contact : prepa@iit.tn")
ENGINEER = Doc("IIT-046", "tic", "Cycle ingénieur, année 1", "Plan d'études Génie Informatique. Frais 767 DT")
MECA = Doc("IIT-058", "meca", "Cycle ingénieur, année 3", "Plan d'études Génie Mécanique, année 3. Semestre 6 : stage")
NURSE = Doc("2I2S-005", "i2s", "Licence", "Licence en Sciences Infirmières. Durée : 3 ans, organisés en 6 semestres")
ISB = Doc("ISB-006", "general", "Licence & Master", "ISB. • Licence en administration des affaires (LBA) : 3 ans, enseignée en "
          "anglais, ouverte aux bacheliers. MBA : 2 ans, rentrée en octobre. • Licence nationale en droit des affaires . "
          "• Licence Marketing, Distribution & Relation Client .")
DOCS = [INFO, PREPA, ENGINEER, MECA, NURSE, ISB]


class KB:
    chunks = DOCS
    by_id = {doc.metadata["id"]: doc for doc in DOCS}

    def __init__(self, documents=()):
        self.documents, self.searches = list(documents), []

    def rankings(self, query, department):
        self.searches.append((query, department))
        return [[doc.metadata["id"] for doc in self.documents]]

    def fuse(self, rankings):
        return self.documents


class Model:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def invoke(self, prompt, **_):
        self.prompts.append(prompt)
        reply = self.replies.pop(0)
        return reply if isinstance(reply, str) else json.dumps(reply)


def agent(text=(), data=(), documents=()):
    made = AgenticRAG.__new__(AgenticRAG)
    made.llm, made.llm_json, made.kb = Model(*text), Model(*data), KB(documents)
    made.departments = agentic_rag._DEPT_BY_KEY
    return made


def history(*texts):
    return [{"sender": "bot" if i % 2 else "user", "text": text} for i, text in enumerate(texts)]


@pytest.mark.parametrize("question", [
    "et elle dure combien de temps ?", "et les débouchés ?", "la durée ?", "combien dure cette formation ?", "how long is it?",
])
def test_follow_up_takes_the_last_program_without_the_model(question):
    made = agent()
    result = made._rewrite_follow_up({"question": question, "history": history(ASKED, FEES)})
    assert result["question"].startswith("Licence en informatique") and question in result["question"]
    assert "frais" not in result["question"] and made.llm_json.prompts == []


@pytest.mark.parametrize(("question", "texts"), [
    ("et combien coûte infirmier ?", (ASKED, FEES)),
    ("où se trouve l'IIT ?", (ASKED, FEES)),
    ("combien faut-il payer pour s'inscrire à la bibliothèque du campus ?", (ASKED, FEES)),
    ("et les débouchés ?", ("bonjour", "Bonjour !")),
])
def test_complete_or_unknown_question_is_not_completed(question, texts):
    assert resolve_follow_up(question, history(*texts)) is None


def test_follow_up_after_advice_uses_the_advised_program():
    talk = history("frais infirmier", "829 DT", "quelle formation me conseillez-vous ?",
                   "Licence en informatique (IIT) : ce choix vous convient. L'architecture est aussi possible.")
    assert resolve_follow_up("et les frais ?", talk).startswith("Licence en informatique")


def test_refused_program_is_not_the_subject_of_the_follow_up():
    talk = history(ASKED, FEES, "je ne veux pas faire infirmier", "C'est noté.")
    assert "infirm" not in (resolve_follow_up("et la durée ?", talk) or "")


VOCABULARY = {"france", "international", "monde", "capacite", "semestre", "voie"}


@pytest.mark.parametrize("question", [
    "Capitale de la France ?", "Quelle est la capitale de la France ?", "Raconte-moi une blague",
    "Qui a gagné la coupe du monde ?", "What is the weather today?", "Quelle est la population du Japon ?",
])
def test_off_topic(question):
    assert is_off_topic(question, VOCABULARY)


def test_off_topic_in_arabic():
    from app.language import to_french
    assert is_off_topic(to_french("ما هي عاصمة فرنسا ؟"), VOCABULARY)
    assert not is_off_topic(to_french("مرحبا"), VOCABULARY)


@pytest.mark.parametrize("question", [
    "bonjour", "merci", "Quelle est la date de la rentrée ?", "Y a-t-il un foyer ?", "où puis-je manger ?",
    "où puis-je me garer ?", "chkoun el moudir ?", "l'ambiance est comment ?", "il y a internet ?",
    "9addesh el kharj mte3 el IIT fi sena ?", "chnou lazem najem na3mel ?", "ما هي المصاريف ؟", "c'est quoi ?",
    "est-ce que le diplôme est reconnu en France ?", "frais licence informatique", "how much does it cost?",
])
def test_doubtful_question_is_still_searched(question):
    assert not is_off_topic(question, VOCABULARY)


def test_off_topic_makes_no_search_and_shows_no_source():
    made = agent()
    state = {"question": "Capitale de la France ?"}
    state.update(made._route(state))
    assert made._after_route(state) == "direct"
    assert made._direct(state)["docs"] == []
    assert made.llm_json.prompts == [] and made.kb.searches == []


def test_missing_duration_is_said_with_the_contact():
    text, sources = missing_duration("Combien de temps dure la licence en informatique ?", DOCS, "fr")
    assert "licence en informatique" in text and "n'est pas indiquée" in text and "omar@iit.ens.tn" in text
    assert sources == [INFO]
    # Six semestres ne permettent pas d'écrire « 3 ans ».
    text, _ = missing_duration("durée du cycle ingénieur en génie mécanique", DOCS, "fr")
    assert "n'est pas indiquée" in text and "3" not in text


def test_missing_duration_of_all_engineering_programs_gives_the_school_contact():
    civil = Doc("IIT-036", "civil", "Cycle ingénieur", "Génie Civil. Contact : civil@iit.ens.tn")
    text, _ = missing_duration("durée du cycle ingénieur", [*DOCS, civil], "fr")
    assert "info@iit.tn" in text and "civil@" not in text


@pytest.mark.parametrize("question", [
    "Combien de temps dure la prépa ?", "durée de la licence infirmière", "durée de la LBA à l'ISB",
    "frais licence informatique", "Combien de temps dure le stage ?",
])
def test_published_duration_goes_through_the_search(question):
    assert missing_duration(question, DOCS, "fr") is None


def test_missing_duration_needs_no_search():
    made = agent(data=[{"intent": "kb", "dept": "tic"}])
    state = {"question": "Combien de temps dure la licence en informatique ?"}
    state.update(made._route(state))
    assert made._after_route(state) == "end" and state["docs"] == [INFO] and made.kb.searches == []


def test_only_passages_about_the_program_are_kept():
    assert same_formation("frais licence informatique", DOCS) == [INFO]
    assert same_formation("frais génie mécanique", DOCS) == [MECA]
    assert same_formation("comparer la prépa et la licence en informatique", DOCS) == [INFO, PREPA]
    assert same_formation("adresse ?", DOCS) == DOCS


def test_same_passages_stop_the_search(monkeypatch):
    monkeypatch.setattr(agentic_rag, "USE_RERANK", False)
    made = agent(documents=[INFO, PREPA])
    state = {"question": "bourses ?", "queries": ["bourses"]}
    state.update(made._retrieve(state))
    assert made._after_retrieve(state) == "grade"
    state.update(made._retrieve(state))
    assert made._after_retrieve(state) == "generate" and state["docs"] == [INFO, PREPA]


@pytest.mark.parametrize(("question", "answer"), [
    ("durée licence informatique", "La licence en informatique dure 3 ans."),
    ("durée licence informatique", "Elle dure 2 ans."),
    ("durée génie mécanique", "Le cycle dure trois ans."),
    ("frais licence informatique", "Les frais sont de 767 DT."),
    ("frais licence informatique", "Les frais sont de 667 €."),
    ("contact licence informatique", "Écrivez à prepa@iit.tn."),
    ("durée licence marketing ISB", "La licence Marketing dure 3 ans."),
    ("durée du mastère", "Le mastère dure 2 ans."),
    ("langue licence marketing ISB", "La licence Marketing est enseignée en anglais."),
])
def test_unsupported_fact_is_detected(question, answer):
    assert fact_errors(answer, question, DOCS)


@pytest.mark.parametrize(("question", "answer"), [
    ("frais licence informatique", "Les frais sont de 667 DT pour 9 mois, +5 % par an. [IIT-024]"),
    ("durée prépa", "Le cycle préparatoire dure deux ans."),
    ("durée licence infirmière", "Elle dure 3 ans, soit 6 semestres."),
    ("durée LBA ISB", "La LBA dure 3 ans et elle est enseignée en anglais."),
    ("durée du mastère", "Le MBA de l'ISB dure 2 ans."),
    ("langue licence informatique", "Les cours sont en français ou en anglais."),
    ("j'ai 12 de moyenne, bourses ?", "Avec 12 de moyenne, contactez info@iit.tn."),
])
def test_supported_fact_is_accepted(question, answer):
    assert fact_errors(answer, question, DOCS) == []


def verified(answer, *corrections, grounded=(True,), question="frais licence informatique"):
    made = agent(text=corrections, data=[{"grounded": value} for value in grounded])
    return made._verify({"question": question, "docs": [INFO, ENGINEER], "answer": answer}), made


def test_verified_answer_shows_only_the_cited_source():
    result, _ = verified("667 DT. [IIT-024] [IIT-999]")
    assert result["docs"] == [INFO] and "IIT-999" not in result["answer"]
    # Sans citation, la source est le passage qui contient le chiffre.
    assert verified("Les frais sont de 667 DT.")[0]["docs"] == [INFO]


def test_wrong_answer_is_corrected_once():
    result, made = verified("Les frais sont de 767 DT.", "Les frais sont de 667 DT. [IIT-024]")
    assert result["answer"].startswith("Les frais sont de 667 DT") and "767 DT" in made.llm.prompts[0]


def test_answer_still_wrong_is_replaced():
    for result, _ in (
        verified("767 DT.", "768 DT."),
        verified("667 DT.", "667 DT.", grounded=(False, False)),
        verified("Je ne sais pas. [IIT-024]"),
        verified("Non précisé dans les sources."),
    ):
        assert result["answer"] == FALLBACK and result["docs"] == []


def test_advice_does_not_give_english_courses_to_the_marketing_licence():
    from types import SimpleNamespace

    choice = "Licences en business et management"
    decision = {"reply": "", "choices": {choice: "business"}, "institutions": {choice: "ISB"}, "refused": False, "single": False}
    profile = SimpleNamespace(academic_level="Bac", bac_section="economie", bac_average=15, interests="", career_goal="",
                              subject_grades={}, learning_style="", specialty="", preferred_language="fr")
    base = f"{choice} (ISB) vous convient : votre moyenne de 15/20 est un atout pour la licence Marketing. "
    wrong = "Les cours sont dispensés en anglais."
    assert any("anglais" in e for e in find_errors(base + wrong, profile, decision, choice, ISB.page_content))
    assert not any("anglais" in e for e in find_errors(base, profile, decision, choice, ISB.page_content))

"""Dictée vocale : transcription locale en derja (Whisper Small, CTranslate2 INT8)."""

import re
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import speech
from app.arabizi import to_arabizi
from app.language import to_french
from app.main import app
from app.orientation import asks_facts, is_orientation_advice, profile_from_text
from app.orientation_rules import read_exclusions, target_tracks
from app.preinscription import is_application_intent
from app.security import current_user
from app.services import normalize


class FakeModel:
    def __init__(self, *texts):
        self.texts, self.french, self.options = texts, (), None

    def transcribe(self, audio, **options):
        self.options = options
        texts = self.french if options["language"] == "fr" else self.texts
        return iter(SimpleNamespace(text=text) for text in texts), None


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel(" نحب نقرا", " informatique ")
    monkeypatch.setattr(speech, "_load", lambda: fake)
    monkeypatch.setattr(speech, "_decode", lambda content: [0.0] * speech.SAMPLE_RATE * 3)
    return fake


@pytest.fixture
def client():
    app.dependency_overrides[current_user] = lambda: SimpleNamespace(id=1, role="candidate")
    yield TestClient(app)
    app.dependency_overrides.pop(current_user, None)


def send(client, content=b"audio"):
    return client.post("/api/speech/transcribe", files={"file": ("voix.webm", content, "audio/webm")})


def test_transcription_uses_the_settings_of_the_model_card(client, model):
    response = send(client)
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "n7eb na9ra informatique" and body["audio_seconds"] == 3
    assert model.options["language"] == "ar" and model.options["beam_size"] == 3
    assert model.options["condition_on_previous_text"] is False and model.options["vad_filter"] is True


def test_login_is_required(model):
    assert send(TestClient(app)).status_code in (401, 403)


def test_invalid_recordings_are_refused(client, model, monkeypatch):
    assert send(client, b"").status_code == 422
    assert send(client, b"x" * (speech.MAX_AUDIO_BYTES + 1)).status_code == 413
    monkeypatch.setattr(speech, "_decode", lambda content: [0.0] * speech.SAMPLE_RATE * (speech.MAX_AUDIO_SECONDS + 2))
    assert send(client).status_code == 413

    def broken(content):
        raise ValueError("format inconnu")

    monkeypatch.setattr(speech, "_decode", broken)
    assert send(client).status_code == 422


def test_silence_is_reported(client, model):
    model.texts = ()
    response = send(client)
    assert response.status_code == 422 and "parole" in response.json()["detail"]


def test_missing_model_gives_the_command_to_run(client, monkeypatch, tmp_path):
    monkeypatch.setattr(speech, "_model", None)
    monkeypatch.setattr(speech, "MODEL_PATH", tmp_path)
    response = send(client)
    assert response.status_code == 503 and "python -m app.speech" in response.json()["detail"]


def test_download_is_skipped_only_when_the_model_is_complete(monkeypatch, tmp_path):
    calls = []
    fake = SimpleNamespace(snapshot_download=lambda repo, **options: calls.append((repo, options)))
    monkeypatch.setitem(__import__("sys").modules, "huggingface_hub", fake)
    monkeypatch.setattr(speech, "MODEL_PATH", tmp_path)
    speech.download()
    assert calls[0][0] == speech.MODEL_REPO and calls[0][1]["revision"] == speech.MODEL_REVISION
    for name in speech.MODEL_FILES[:-1]:
        (tmp_path / name).write_bytes(b"x")
    speech.download()
    (tmp_path / speech.MODEL_FILES[-1]).write_bytes(b"x")
    speech.download()
    assert len(calls) == 2


def test_model_is_loaded_once_in_int8_on_the_processor(monkeypatch, tmp_path):
    calls = []
    fake = SimpleNamespace(WhisperModel=lambda path, **options: calls.append((path, options)) or object())
    monkeypatch.setitem(__import__("sys").modules, "faster_whisper", fake)
    monkeypatch.setattr(speech, "_model", None)
    monkeypatch.setattr(speech, "MODEL_PATH", tmp_path)
    for name in speech.MODEL_FILES:
        (tmp_path / name).write_bytes(b"x")
    assert speech._load() is speech._load()
    assert len(calls) == 1 and calls[0][1]["device"] == "cpu" and calls[0][1]["compute_type"] == "int8"


@pytest.mark.parametrize(("text", "track"), [
    ("نحب نقرا انفورماتيك", "licence_info"), ("نحب ندخل للبريبا", "prepa"), ("نحب نولي فرملي", "health"),
])
def test_spoken_derja_reaches_the_orientation_rules(text, track):
    assert target_tracks(to_french(text)) == {track} and is_orientation_advice(to_french(text))


def test_spoken_price_question_is_a_fact():
    question = to_french("قداش تتكلف الليسانس في الانفورماتيك ؟")
    assert asks_facts(question) and target_tracks(question) == {"licence_info"}


# Sorties réelles du modèle pour des phrases dites en français : (langue « ar », langue « fr »).
@pytest.mark.parametrize(("arabic", "french"), [
    ("كالسوم les frais de la licence en informatique", "Quels sont les frais de la licence en informatique ?"),
    ("bonjour أكا الفورماسيون كورسبون دامون بروفيل", "Bonjour, quelles formations correspondent à mon profil ?"),
    ("جي un bac math avec quatorze de moyenne estce que je peux faire la prépa",
     "j'ai un bac math avec quatorze de moyenne est ce que je peux faire la prépa"),
    ("كومون فرما préinscription", "comment faire ma préinscription"),
])
def test_french_speech_is_written_in_french(client, model, arabic, french):
    model.texts, model.french = (arabic,), (french,)
    assert send(client).json()["text"] == french


def test_text_already_in_latin_letters_is_kept(client, model):
    model.texts, model.french = ("je ne veux pas informatique",), ("je ne veux pas un formatique",)
    assert send(client).json()["text"] == "je ne veux pas informatique"


def test_derja_is_never_replaced_by_its_french_reading(client, model):
    model.texts, model.french = ("قداش الفري متاع la licence",), ("combien les frais de la licence",)
    assert send(client).json()["text"] == "9adech el fri mta3 la licence"


@pytest.mark.parametrize(("arabic", "arabizi"), [
    ("نحب نقرا انفورماتيك", "n7eb na9ra informatique"),
    ("قداش تتكلف الليسانس في الانفورماتيك ؟", "9adech tetkallef el licence fi el informatique ?"),
    ("نحب ندخل للبريبا", "n7eb nod5el lel prépa"),
    ("نحب نولي فرملي", "n7eb nwalli fermli"),
    ("ما نحبش الانفورماتيك، شنوة تنصحني", "ma n7ebech el informatique, chnowa tonse7ni"),
    ("نجم ندخل للماستر بالباك", "najjem nod5el lel master bel bac"),
    ("عندي باك ماط ونحب نقرا informatique", "3andi bac math w n7eb na9ra informatique"),
    ("جبت خمسطاش في الماط", "jebt 15 fi el math"),
    ("نحب نعمل préinscription", "n7eb na3mel préinscription"),
])
def test_derja_is_written_in_arabizi(arabic, arabizi):
    assert to_arabizi(arabic) == arabizi


@pytest.mark.parametrize("text", ["الحومة متاعنا برشة طلبة", "وقتاش يبدا التسجيل ؟", "ڨداش المبيت", "غدوة نمشي"])
def test_no_arabic_letter_is_left(text):
    written = to_arabizi(text)
    assert written and not re.search(r"[\u0600-\u06ff]", written)


@pytest.mark.parametrize(("arabic", "track"), [
    ("نحب نقرا انفورماتيك", "licence_info"), ("نحب ندخل للبريبا", "prepa"), ("نحب نولي فرملي", "health"),
    ("نجم ندخل للماستر بالباك", "master"),
])
def test_dictated_arabizi_reaches_the_rules(arabic, track):
    text = to_french(to_arabizi(arabic))
    assert target_tracks(text) == {track} and is_orientation_advice(text)


def test_dictated_bac_grade_refusal_and_registration_are_understood():
    known, _target = profile_from_text([to_french(to_arabizi("عندي باك ماط و جبت خمسطاش في الماط"))], None)
    assert known.bac_section == "mathematiques" and known.subject_grades["mathematiques"] == 15
    refused, _rest = read_exclusions(to_french(to_arabizi("ما نحبش الانفورماتيك شنوة تنصحني")))
    assert "licence_info" in refused.tracks
    assert is_application_intent(normalize(to_french(to_arabizi("نحب نعمل préinscription"))))

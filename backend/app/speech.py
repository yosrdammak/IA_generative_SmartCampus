"""Dictée vocale locale : Whisper Small affiné pour la derja tunisienne (CTranslate2, INT8).

L'enregistrement est transcrit en mémoire sur cette machine : il n'est ni conservé
ni envoyé à un service extérieur. Le texte est rendu au candidat, qui le relit
avant de l'envoyer au chatbot.

Le modèle (245 Mo) est téléchargé au démarrage par Docker, sinon avec ``python -m app.speech``.
"""

from __future__ import annotations

import logging
import os
import re
import time
from io import BytesIO
from pathlib import Path
from threading import Lock

from .arabizi import has_arabic, has_derja_words, to_arabizi

logger = logging.getLogger(__name__)

MODEL_REPO = "TheBiggyBang/whisper-small-tunisian-derja-ct2"
MODEL_REVISION = "4ea515fe3223e66f4a771b0c7059995e74eb5bfb"  # Version testée.
MODEL_FILES = ["config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json"]
MODEL_PATH = Path(os.getenv("STT_MODEL_PATH", str(Path(__file__).resolve().parents[1] / "models" / "whisper-tn-ct2")))
# Processeur par défaut : la carte graphique est déjà occupée par le modèle du chatbot.
DEVICE = os.getenv("STT_DEVICE", "cpu")
COMPUTE_TYPE = os.getenv("STT_COMPUTE_TYPE", "int8")
CPU_THREADS = int(os.getenv("STT_CPU_THREADS", "4"))

SAMPLE_RATE = 16_000
MAX_AUDIO_BYTES = 3 * 1024 * 1024
MAX_AUDIO_SECONDS = 60

# Petits mots qui montrent qu'une phrase est bien du français.
_FRENCH = re.compile(
    r"\b(?:je|j|tu|vous|nous|il|elle|on|le|la|les|l|un|une|des|du|de|d|est|sont|et|ou|que|qui|quoi|quels?|quelles?|"
    r"comment|combien|pourquoi|quand|pour|dans|avec|en|au|aux|mon|ma|mes|faire|bonjour|merci|oui|non)\b", re.IGNORECASE,
)

_model = None
_lock = Lock()


class SpeechError(Exception):
    """Erreur à montrer au candidat, avec son code HTTP."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _load():
    """Charge le modèle à la première dictée, une seule fois."""
    global _model
    if _model is None:
        if not _is_installed():
            raise SpeechError(503, "Le modèle vocal n'est pas encore installé. Réessayez dans quelques minutes, "
                                   "ou lancez « python -m app.speech » dans le backend.")
        try:
            from faster_whisper import WhisperModel

            _model = WhisperModel(str(MODEL_PATH), device=DEVICE, compute_type=COMPUTE_TYPE, cpu_threads=CPU_THREADS)
        except Exception as exc:
            logger.exception("Dictée : échec du chargement du modèle")
            raise SpeechError(503, "La dictée vocale est indisponible pour le moment.") from exc
    return _model


def _decode(content: bytes):
    """Audio du navigateur (WebM, MP4, OGG, WAV…) → signal mono à 16 kHz."""
    from faster_whisper.audio import decode_audio

    return decode_audio(BytesIO(content), sampling_rate=SAMPLE_RATE)


def _listen(model, audio, language: str) -> str:
    """Réglages de la fiche du modèle."""
    segments, _info = model.transcribe(
        audio, language=language, task="transcribe", beam_size=3,
        condition_on_previous_text=False, vad_filter=True,
    )
    return " ".join(part for segment in segments if (part := segment.text.strip()))


def _write(model, audio) -> str:
    """Texte en français si le candidat parle français, sinon en arabizi ; jamais en lettres arabes.

    Le modèle, entraîné en « ar », croit presque toujours entendre de l'arabe et écrit
    alors le français en lettres arabes. Le choix se fait donc sur les mots reconnus.
    """
    text = _listen(model, audio, "ar")
    if has_arabic(text) and not has_derja_words(text):
        french = _listen(model, audio, "fr")
        if _FRENCH.search(french) and not has_arabic(french):
            return french
    return to_arabizi(text)


def transcribe(content: bytes) -> dict:
    """Texte d'un enregistrement court, en français ou en arabizi."""
    if not content:
        raise SpeechError(422, "L'enregistrement est vide.")
    if len(content) > MAX_AUDIO_BYTES:
        raise SpeechError(413, "Enregistrement trop volumineux (3 Mo maximum).")
    started = time.perf_counter()
    # Une transcription à la fois : elles se partagent les mêmes cœurs du processeur.
    with _lock:
        model = _load()
        try:
            audio = _decode(content)
        except Exception as exc:
            raise SpeechError(422, "Format audio illisible.") from exc
        duration = len(audio) / SAMPLE_RATE
        if duration > MAX_AUDIO_SECONDS + 1:
            raise SpeechError(413, f"Enregistrement trop long ({MAX_AUDIO_SECONDS} secondes maximum).")
        text = _write(model, audio)
    if not text:
        raise SpeechError(422, "Aucune parole détectée. Rapprochez-vous du micro et réessayez.")
    return {
        "text": text,
        "audio_seconds": round(duration, 1),
        "transcription_seconds": round(time.perf_counter() - started, 1),
    }


def _is_installed() -> bool:
    return all((MODEL_PATH / name).is_file() for name in MODEL_FILES)


def download() -> None:
    """Installe le modèle s'il manque ; Docker l'appelle à chaque démarrage du backend."""
    if not _is_installed():
        from huggingface_hub import snapshot_download

        print("Téléchargement du modèle vocal (245 Mo)…", flush=True)
        snapshot_download(MODEL_REPO, revision=MODEL_REVISION, local_dir=MODEL_PATH, allow_patterns=MODEL_FILES)
    print(f"Modèle vocal prêt : {MODEL_PATH}")


if __name__ == "__main__":
    download()

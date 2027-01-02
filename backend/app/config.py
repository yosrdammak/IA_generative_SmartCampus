"""Shared configuration for the API, CLI and migrations."""

import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")
SHARED_VALUES = dotenv_values(BASE_DIR / ".env.example")


def setting(name: str) -> str:
    """Valeur de l'environnement ou de .env, sinon valeur commune de .env.example."""
    value = os.getenv(name, SHARED_VALUES.get(name))
    if value is None:
        raise RuntimeError(f"Réglage manquant : ajoutez {name} dans backend/.env.")
    return value.strip()


DATABASE_URL = setting("DATABASE_URL")
JWT_SECRET = setting("JWT_SECRET")
GOOGLE_CLIENT_ID = setting("GOOGLE_CLIENT_ID")
CORS_ORIGINS = [value.strip() for value in setting("CORS_ORIGINS").split(",") if value.strip()]

# Modèle Ollama de chaque développeur : à déclarer dans .env, jamais dans le code.
LLM_MODEL = setting("OLLAMA_MODEL")
OLLAMA_URL = setting("OLLAMA_URL").rstrip("/")

ORIENTATION_MAX_RECOMMENDATIONS = int(setting("ORIENTATION_MAX_RECOMMENDATIONS"))
if not 1 <= ORIENTATION_MAX_RECOMMENDATIONS <= 10:
    raise ValueError("ORIENTATION_MAX_RECOMMENDATIONS doit être compris entre 1 et 10.")

QUIZ_QUESTIONS_COUNT = int(setting("QUIZ_QUESTIONS_COUNT"))
if not 1 <= QUIZ_QUESTIONS_COUNT <= 10:
    raise ValueError("QUIZ_QUESTIONS_COUNT doit être compris entre 1 et 10.")

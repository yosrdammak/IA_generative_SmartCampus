"""Shared configuration for the API, CLI and migrations."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./smartcampus.db")
JWT_SECRET = os.getenv("JWT_SECRET", "local-dev-only-change-this-secret")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
CORS_ORIGINS = [
    value.strip()
    for value in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
    ).split(",")
    if value.strip()
]

ORIENTATION_MAX_RECOMMENDATIONS = int(os.getenv("ORIENTATION_MAX_RECOMMENDATIONS", "3"))
if not 1 <= ORIENTATION_MAX_RECOMMENDATIONS <= 10:
    raise ValueError("ORIENTATION_MAX_RECOMMENDATIONS doit être compris entre 1 et 10.")

QUIZ_AGENT_TIMEOUT_SECONDS = float(os.getenv("QUIZ_AGENT_TIMEOUT_SECONDS", "600"))
if QUIZ_AGENT_TIMEOUT_SECONDS <= 0:
    raise ValueError("QUIZ_AGENT_TIMEOUT_SECONDS doit être supérieur à 0.")

QUIZ_QUESTIONS_COUNT = int(os.getenv("QUIZ_QUESTIONS_COUNT", "7"))
if not 1 <= QUIZ_QUESTIONS_COUNT <= 10:
    raise ValueError("QUIZ_QUESTIONS_COUNT doit être compris entre 1 et 10.")

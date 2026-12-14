"""Lazy lifecycle for the integrated local agentic RAG service."""

import logging
import time
from threading import Lock
from typing import Optional
from urllib.parse import quote

from .agentic_rag import (
    AgenticRAG,
    HistoryMessage,
    CHROMA_PATH,
    DATA_DIR,
    DEPARTMENTS,
    EMBED_MODEL,
    LLM_MODEL,
    OLLAMA_URL,
    list_documents,
)

from .orientation import ProgramCompatibility

logger = logging.getLogger(__name__)
_lock = Lock()
_agent = None
_retry_after = 0.0
_init_error = None
_index_report = {}


def _initialize(force: bool = False) -> None:
    global _agent, _retry_after, _init_error, _index_report
    with _lock:
        if _agent is not None or (not force and time.monotonic() < _retry_after):
            return
        try:
            AgenticRAG.check_models()
            agent = AgenticRAG()
            report = agent.reload()
            _agent = agent
            _index_report = report
            _init_error = None
        except Exception as exc:
            _init_error = str(exc)
            _retry_after = time.monotonic() + 10
            logger.exception("RAG: échec de l'initialisation")


def rag_answer(question: str, language: str = "fr",
               candidate_profile: Optional[str] = None,
               compatible_programs: Optional[list[ProgramCompatibility]] = None,
               history: Optional[list[HistoryMessage]] = None) -> dict:
    """Answer with the RAG when its index and local models are available."""
    _initialize()
    if _agent is None:
        return {
            "reply": (
                "Le service RAG n'est pas disponible : "
                f"{_init_error or 'initialisation impossible'}"
            ),
            "sources": [],
            "mode": "rag_error",
        }
    try:
        return _agent.ask(
            question,
            language=language,
            candidate_profile=candidate_profile,
            compatible_programs=compatible_programs,
            history=history,
        )
    except Exception as exc:
        logger.exception("RAG: erreur pendant la réponse")
        return {
            "reply": f"Le service RAG n'a pas pu répondre : {exc}",
            "sources": [],
            "mode": "rag_error",
        }


# ── SA-47 : Fonctions d'indexation incrémentale et de suppression ──────────

def rag_index_document(pdf_path: str, dept_key: str, file_name: str) -> dict:
    """SA-47 Lacune 1 — Indexe un seul PDF sans reconstruire tout l'index."""
    _initialize()
    if _agent is None:
        return {"success": False, "error": _init_error or "Agent non initialisé"}
    try:
        result = _agent.index_document(pdf_path, dept_key, file_name)
        return {"success": True, **result}
    except Exception as exc:
        logger.exception("RAG: erreur indexation document")
        return {"success": False, "error": str(exc)}


def rag_index_text(doc_id: int, titre: str, contenu: str,
                   categorie: str = "", dept_key: str = "general",
                   source_url: str = "") -> dict:
    """SA-47 Lacune 2 — Indexe un document texte libre dans ChromaDB."""
    _initialize()
    if _agent is None:
        return {"success": False, "error": _init_error or "Agent non initialisé"}
    try:
        result = _agent.index_text(doc_id, titre, contenu, categorie, dept_key, source_url)
        return {"success": True, **result}
    except Exception as exc:
        logger.exception("RAG: erreur indexation texte")
        return {"success": False, "error": str(exc)}


def rag_remove_document(
    doc_id: int,
    doc_type: str = "fichier",
    document_name: Optional[str] = None,
) -> dict:
    """SA-47 Lacune 3 — Supprime les vecteurs d'un document de ChromaDB."""
    _initialize()
    if _agent is None:
        return {"success": False, "removed": 0, "error": _init_error or "Agent non initialisé"}
    try:
        removed = _agent.remove_document(doc_id, doc_type, document_name)
        return {"success": True, "removed": removed}
    except Exception as exc:
        logger.exception("RAG: erreur suppression vecteurs")
        return {"success": False, "removed": 0, "error": str(exc)}


def is_rag_available() -> bool:
    _initialize()
    return _agent is not None and _init_error is None


def rag_status() -> dict:
    available = is_rag_available()
    error = _init_error
    if available:
        try:
            _agent.check_models()
        except RuntimeError as exc:
            available = False
            error = str(exc)
    report = _index_report if available else {}
    return {
        "available": available,
        "error": error,
        "embed_model": EMBED_MODEL,
        "llm_model": LLM_MODEL,
        "ollama_url": OLLAMA_URL,
        "data_dir": str(DATA_DIR),
        "chroma_path": CHROMA_PATH,
        "departments": report.get("departments", len(DEPARTMENTS)),
        "documents": report.get("documents", len(list_documents())),
        "chunks": report.get("chunks", 0),
    }


def rebuild_index() -> dict:
    global _init_error, _index_report
    if _agent is None:
        _initialize(force=True)
        if _agent is None:
            return {"success": False, "error": _init_error or "Agent RAG non initialisé."}
        return {"success": True, **_index_report}
    try:
        report = _agent.reload()
    except Exception as exc:
        logger.exception("RAG: échec du rechargement de l'index")
        return {"success": False, "error": str(exc)}
    with _lock:
        _index_report = report
        _init_error = None
    return {"success": True, **report}


def list_rag_documents() -> list[dict]:
    departments_by_key = {department["key"]: department["name"] for department in DEPARTMENTS}
    return [
        {
            "id": document["id"],
            "document_key": document["file_name"],
            "file_name": document["file_name"],
            "dept_key": document["dept_key"],
            "department": departments_by_key[document["dept_key"]],
            "updated_at": document["updated_at"],
            "download_url": (
                f"/api/rag/documents/{quote(document['file_name'], safe='')}/file"
            ),
        }
        for document in list_documents()
    ]


def rag_document_path(document_id: int):
    return next(
        (
            document["path"]
            for document in list_documents()
            if document["id"] == document_id
        ),
        None,
    )


def rag_document_path_by_name(file_name: str):
    return next(
        (
            document["path"]
            for document in list_documents()
            if document["file_name"] == file_name
        ),
        None,
    )

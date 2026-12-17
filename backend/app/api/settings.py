"""Secure settings management endpoints (never exposes raw API keys to the frontend)."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas import SettingsUpdateRequest
from app.services.bigdata_pipeline import bigdata_pipeline
from app.services.embeddings import embedding_service
from app.services.knowledge_graph import kg_store
from app.services.llm_provider import gemini_provider
from app.services.vector_store import vector_store

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("")
def get_settings() -> dict:
    return {
        "gemini_api_key_configured": settings.has_gemini_key,
        "gemini_api_key_masked": settings.masked_api_key(),
        "gemini_model": settings.gemini_model,
        "available_models": ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"],
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "max_upload_size_mb": settings.max_upload_size_mb,
        "embedding_model": settings.embedding_model,
        "bigdata_pipeline": bigdata_pipeline.status(),
        "vector_store": vector_store.stats(),
        "knowledge_graph": kg_store.stats(),
        "embeddings": embedding_service.status(),
    }


@router.put("")
def update_settings(payload: SettingsUpdateRequest) -> dict:
    updates: dict[str, str] = {}
    if payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        updates["GEMINI_API_KEY"] = payload.gemini_api_key.strip()
    if payload.gemini_model is not None and payload.gemini_model.strip():
        updates["GEMINI_MODEL"] = payload.gemini_model.strip()
    if payload.chunk_size is not None:
        updates["CHUNK_SIZE"] = str(payload.chunk_size)
    if payload.chunk_overlap is not None:
        updates["CHUNK_OVERLAP"] = str(payload.chunk_overlap)
    if payload.max_upload_size_mb is not None:
        updates["MAX_UPLOAD_SIZE_MB"] = str(payload.max_upload_size_mb)
    if payload.spark_enabled is not None:
        updates["SPARK_ENABLED"] = "true" if payload.spark_enabled else "false"

    if updates:
        settings.update_env(updates)

    return {"message": "Settings updated securely on backend.", "settings": get_settings()}


@router.post("/test-gemini")
def test_gemini_connection() -> dict:
    return gemini_provider.check_connection()

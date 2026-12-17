"""Pydantic schemas for request validation and typed API responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: int
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    page_count: int
    char_count: int
    status: str
    error_message: str | None = None
    summary: str = ""
    chunk_count: int = 0
    fact_count: int = 0
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    extracted_text: str = ""
    pages: list[dict[str, Any]] = Field(default_factory=list)
    facts: list[dict[str, Any]] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    document_ids: list[int] | None = None
    run_verification: bool = True
    use_spark: bool = False


class VerifyClaimRequest(BaseModel):
    claim: str = Field(..., min_length=5, max_length=2000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    session_id: str = Field(default="default", max_length=64)
    document_ids: list[int] | None = None


class ReportCreateRequest(BaseModel):
    title: str = Field(
        default="Intelligent Knowledge Discovery & Fact Verification Report",
        min_length=3,
        max_length=200,
    )
    document_ids: list[int] | None = None
    include_ai_summary: bool = True


class SettingsUpdateRequest(BaseModel):
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    chunk_size: int | None = Field(default=None, ge=200, le=3000)
    chunk_overlap: int | None = Field(default=None, ge=0, le=800)
    max_upload_size_mb: int | None = Field(default=None, ge=1, le=200)
    spark_enabled: bool | None = None

"""FastAPI entrypoint for Intelligent Knowledge Discovery & Fact Verification System."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import assistant, dashboard, documents, graph, reports, settings as settings_api, verification
from app.config import settings
from app.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Intelligent Knowledge Discovery & Fact Verification API",
    description="Agentic AI, RAG, Big Data, and Knowledge Graph platform for cross-document research & verification.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(documents.router)
app.include_router(graph.router)
app.include_router(verification.router)
app.include_router(assistant.router)
app.include_router(reports.router)
app.include_router(settings_api.router)


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "gemini_configured": settings.has_gemini_key,
        "gemini_model": settings.gemini_model,
    }

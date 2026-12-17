"""Tests for cross-document contradiction detection, RAG retrieval, and optional live Gemini."""

from __future__ import annotations

import pytest

from app.agents.research_agent import research_assistant_agent
from app.agents.verification_agent import fact_verification_agent
from app.config import settings
from app.database import SessionLocal
from app.models import Document, Fact
from app.services.embeddings import embedding_service
from app.services.llm_provider import gemini_provider
from app.services.vector_store import vector_store


def test_cross_document_contradiction_and_support_offline():
    db = SessionLocal()
    try:
        doc_a = Document(
            filename="a.txt",
            original_filename="DocA.pdf",
            file_type="pdf",
            file_size=120,
            file_hash="hash_a",
            storage_path="a.txt",
            status="completed",
        )
        doc_b = Document(
            filename="b.txt",
            original_filename="DocB.docx",
            file_type="docx",
            file_size=120,
            file_hash="hash_b",
            storage_path="b.txt",
            status="completed",
        )
        db.add_all([doc_a, doc_b])
        db.flush()

        # Contradicting claims (2010 vs 2012)
        f1 = Fact(
            document_id=doc_a.id,
            page_number=1,
            subject="Helios Solar Corp",
            attribute="established",
            value="2010",
            statement="Helios Solar Corp was established in 2010 in Phoenix.",
            confidence=0.9,
        )
        f2 = Fact(
            document_id=doc_b.id,
            page_number=2,
            subject="Helios Solar Corp",
            attribute="established",
            value="2012",
            statement="Helios Solar Corp was established in 2012 in Austin.",
            confidence=0.9,
        )
        # Supported claims (matching 850 MW)
        f3 = Fact(
            document_id=doc_a.id,
            page_number=1,
            subject="Nevada Solar Corridor",
            attribute="capacity",
            value="850 MW",
            statement="The Nevada Solar Corridor project delivers 850 MW of clean grid capacity.",
            confidence=0.9,
        )
        f4 = Fact(
            document_id=doc_b.id,
            page_number=1,
            subject="Nevada Solar Corridor",
            attribute="capacity",
            value="850 MW",
            statement="The Nevada Solar Corridor project delivers 850 MW of clean grid capacity.",
            confidence=0.9,
        )
        db.add_all([f1, f2, f3, f4])
        db.commit()

        # Run deterministic comparison regardless of whether key is set
        orig_key = settings.gemini_api_key
        settings.gemini_api_key = ""
        try:
            summary = fact_verification_agent.run_cross_document_verification(db)
            assert summary["conflicts"] >= 1
            assert summary["supported"] >= 1
        finally:
            settings.gemini_api_key = orig_key
    finally:
        db.close()


def test_rag_insufficient_evidence_refusal():
    db = SessionLocal()
    try:
        # Index unrelated passage and query for a completely absent topic
        vec = embedding_service.embed_texts(["Solar photovoltaic panels convert sunlight into electricity."])
        vector_store.add_items(
            ids=[9001],
            vectors=vec,
            metadatas=[
                {
                    "document_id": 1,
                    "document_name": "Solar.txt",
                    "page_number": 1,
                    "content": "Solar photovoltaic panels convert sunlight into electricity.",
                }
            ],
        )

        reply = research_assistant_agent.answer_question(
            db,
            question="What was the 1998 quarterly banana export volume of Antarctica?",
            session_id="test_refusal",
        )
        assert reply["verdict_status"] == "insufficient_evidence"
        assert reply["citations"] == []
    finally:
        db.close()


@pytest.mark.skipif(not settings.has_gemini_key, reason="Requires live GEMINI_API_KEY in .env")
def test_live_gemini_connectivity():
    res = gemini_provider.check_connection()
    assert res["connected"] is True

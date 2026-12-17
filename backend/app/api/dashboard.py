"""Dashboard metrics, visual summaries, and system status endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    AnalysisRun,
    Document,
    DocumentChunk,
    Entity,
    Fact,
    FactVerification,
    Relationship,
)
from app.services.bigdata_pipeline import bigdata_pipeline
from app.services.embeddings import embedding_service
from app.services.knowledge_graph import kg_store
from app.services.vector_store import vector_store

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(db: Session = Depends(get_db)) -> dict:
    total_documents = db.query(Document).count()
    processed_documents = db.query(Document).filter(Document.status == "completed").count()
    failed_documents = db.query(Document).filter(Document.status == "failed").count()
    total_chunks = db.query(DocumentChunk).count()
    total_facts = db.query(Fact).count()
    total_entities = db.query(Entity).count()
    total_relationships = db.query(Relationship).count()

    verifications = db.query(FactVerification).all()
    conflicting_claims = sum(1 for v in verifications if v.verdict == "Contradicting")
    supported_claims = sum(1 for v in verifications if v.verdict == "Supported")
    insufficient_claims = sum(1 for v in verifications if v.verdict == "Insufficient Evidence")

    # Documents by type
    type_rows = db.query(Document.file_type, func.count(Document.id)).group_by(Document.file_type).all()
    documents_by_type = [{"name": t.upper(), "value": c} for t, c in type_rows]

    # Entity distribution
    ent_rows = db.query(Entity.entity_type, func.count(Entity.id)).group_by(Entity.entity_type).all()
    entity_breakdown = [{"name": t, "value": c} for t, c in ent_rows]

    # Recent analysis runs
    docs_map = {d.id: d.original_filename for d in db.query(Document).all()}
    runs = db.query(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(10).all()
    recent_activities = [
        {
            "id": r.id,
            "document_id": r.document_id,
            "document_name": docs_map.get(r.document_id, "Batch Run") if r.document_id else "Batch Run",
            "pipeline_mode": r.pipeline_mode,
            "status": r.status,
            "facts_extracted": r.facts_extracted,
            "entities_extracted": r.entities_extracted,
            "relationships_extracted": r.relationships_extracted,
            "conflicts_detected": r.conflicts_detected,
            "duration_ms": r.duration_ms,
            "steps": json.loads(r.agent_steps_json or "[]"),
            "error_message": r.error_message,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]

    return {
        "metrics": {
            "total_documents": total_documents,
            "processed_documents": processed_documents,
            "failed_documents": failed_documents,
            "total_chunks": total_chunks,
            "total_facts": total_facts,
            "total_entities": total_entities,
            "total_relationships": total_relationships,
            "conflicting_claims": conflicting_claims,
            "supported_claims": supported_claims,
            "insufficient_claims": insufficient_claims,
        },
        "charts": {
            "documents_by_type": documents_by_type,
            "verification_breakdown": [
                {"name": "Supported", "value": supported_claims},
                {"name": "Contradicting", "value": conflicting_claims},
                {"name": "Insufficient", "value": insufficient_claims},
            ],
            "entity_breakdown": entity_breakdown,
        },
        "recent_activities": recent_activities,
        "system_status": {
            "gemini_configured": settings.has_gemini_key,
            "gemini_model": settings.gemini_model,
            "embeddings": embedding_service.status(),
            "vector_store": vector_store.stats(),
            "knowledge_graph": kg_store.stats(),
            "bigdata_pipeline": bigdata_pipeline.status(),
        },
    }

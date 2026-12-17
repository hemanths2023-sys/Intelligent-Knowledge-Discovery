"""Fact extraction browser, cross-document conflict detection, and claim verification APIs."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.verification_agent import fact_verification_agent
from app.database import get_db
from app.models import Document, Fact, FactVerification
from app.schemas import VerifyClaimRequest

router = APIRouter(prefix="/api", tags=["Fact Verification & Analysis"])


def _serialize_verification(v: FactVerification, docs: dict[int, str]) -> dict[str, Any]:
    return {
        "id": v.id,
        "claim_text": v.claim_text,
        "subject": v.subject,
        "attribute": v.attribute,
        "verdict": v.verdict,
        "confidence": v.confidence,
        "methodology": v.methodology,
        "explanation": v.explanation,
        "primary_document_id": v.primary_document_id,
        "primary_document_name": docs.get(v.primary_document_id) if v.primary_document_id else None,
        "primary_page": v.primary_page,
        "supporting_evidence": json.loads(v.supporting_evidence_json or "[]"),
        "conflicting_evidence": json.loads(v.conflicting_evidence_json or "[]"),
        "trace": json.loads(v.trace_json or "{}"),
        "is_custom_claim": v.is_custom_claim,
        "created_at": v.created_at.isoformat() if v.created_at else None,
    }


@router.get("/facts")
def list_facts(
    document_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=150, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    docs = {d.id: d.original_filename for d in db.query(Document).all()}
    query = db.query(Fact)
    if document_id is not None:
        query = query.filter(Fact.document_id == document_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Fact.statement.ilike(term)) | (Fact.subject.ilike(term)) | (Fact.attribute.ilike(term))
        )
    rows = query.order_by(Fact.confidence.desc(), Fact.id.desc()).limit(limit).all()
    return {
        "facts": [
            {
                "id": f.id,
                "document_id": f.document_id,
                "document_name": docs.get(f.document_id, f"Doc #{f.document_id}"),
                "page_number": f.page_number,
                "subject": f.subject,
                "attribute": f.attribute,
                "value": f.value,
                "statement": f.statement,
                "entities": json.loads(f.entities_json or "[]"),
                "confidence": f.confidence,
                "extraction_method": f.extraction_method,
            }
            for f in rows
        ]
    }


@router.get("/verification")
def list_verifications(
    verdict: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    docs = {d.id: d.original_filename for d in db.query(Document).all()}
    query = db.query(FactVerification)
    if verdict and verdict != "ALL":
        query = query.filter(FactVerification.verdict == verdict)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (FactVerification.claim_text.ilike(term)) | (FactVerification.explanation.ilike(term))
        )
    rows = query.order_by(FactVerification.created_at.desc(), FactVerification.id.desc()).all()
    return {"verifications": [_serialize_verification(v, docs) for v in rows]}


@router.post("/verification/run")
def run_cross_document_verification(db: Session = Depends(get_db)) -> dict[str, Any]:
    summary = fact_verification_agent.run_cross_document_verification(db)
    docs = {d.id: d.original_filename for d in db.query(Document).all()}
    rows = db.query(FactVerification).order_by(FactVerification.created_at.desc()).all()
    return {
        "summary": summary,
        "verifications": [_serialize_verification(v, docs) for v in rows],
    }


@router.post("/verification/claim")
def verify_custom_claim(payload: VerifyClaimRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    docs = {d.id: d.original_filename for d in db.query(Document).all()}
    record = fact_verification_agent.verify_custom_claim(db, payload.claim)
    return {"verification": _serialize_verification(record, docs)}

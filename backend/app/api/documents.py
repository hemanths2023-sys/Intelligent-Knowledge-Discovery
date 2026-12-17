"""Document management, validation, upload, analysis trigger, and safe deletion endpoints."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.orchestrator import orchestrator
from app.config import settings
from app.database import get_db
from app.models import (
    Document,
    DocumentChunk,
    DocumentPage,
    Entity,
    EntityMention,
    Fact,
    FactVerification,
    Relationship,
)
from app.schemas import AnalyzeRequest
from app.services.document_parser import (
    ALLOWED_EXTENSIONS,
    compute_sha256,
    parse_document,
    sanitize_filename,
)
from app.services.knowledge_graph import kg_store
from app.services.vector_store import vector_store

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def _serialize_doc(doc: Document, db: Session) -> dict[str, Any]:
    chunk_count = db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).count()
    fact_count = db.query(Fact).filter(Fact.document_id == doc.id).count()
    return {
        "id": doc.id,
        "filename": doc.filename,
        "original_filename": doc.original_filename,
        "file_type": doc.file_type,
        "file_size": doc.file_size,
        "page_count": doc.page_count,
        "char_count": doc.char_count,
        "status": doc.status,
        "error_message": doc.error_message,
        "summary": doc.summary,
        "chunk_count": chunk_count,
        "fact_count": fact_count,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
    }


def _store_bytes_as_document(
    db: Session,
    original_name: str,
    raw_bytes: bytes,
) -> Document:
    safe_name = sanitize_filename(original_name)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{suffix}' for '{original_name}'. Allowed: PDF, DOCX, TXT.")
    if len(raw_bytes) == 0:
        raise ValueError(f"File '{original_name}' is empty (0 bytes).")
    if len(raw_bytes) > settings.max_upload_size_bytes:
        raise ValueError(
            f"File '{original_name}' exceeds maximum size of {settings.max_upload_size_mb} MB."
        )

    file_hash = compute_sha256(raw_bytes)
    unique_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
    dest_path = settings.upload_dir / unique_name
    dest_path.write_bytes(raw_bytes)

    try:
        parsed = parse_document(dest_path)
    except Exception:
        dest_path.unlink(missing_ok=True)
        raise

    doc = Document(
        filename=unique_name,
        original_filename=safe_name,
        file_type=suffix.lstrip("."),
        file_size=len(raw_bytes),
        file_hash=file_hash,
        storage_path=str(dest_path),
        page_count=parsed.page_count,
        char_count=parsed.char_count,
        status="uploaded",
        extracted_text=parsed.full_text,
    )
    db.add(doc)
    db.flush()

    for page in parsed.pages:
        db.add(DocumentPage(document_id=doc.id, page_number=page.page_number, text=page.text))

    db.commit()
    db.refresh(doc)
    return doc


@router.post("/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    auto_analyze: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    uploaded: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    created_ids: list[int] = []

    for f in files:
        try:
            raw = await f.read()
            doc = _store_bytes_as_document(db, f.filename or "untitled.txt", raw)
            created_ids.append(doc.id)
            uploaded.append(_serialize_doc(doc, db))
        except Exception as exc:
            errors.append({"filename": f.filename or "unknown", "error": str(exc)})

    if not uploaded and errors:
        raise HTTPException(status_code=400, detail={"message": "All uploads failed validation.", "errors": errors})

    analysis_result = None
    if auto_analyze and created_ids:
        analysis_result = orchestrator.analyze_documents(db, document_ids=created_ids, run_verification=True)
        uploaded = [_serialize_doc(db.query(Document).get(doc_id), db) for doc_id in created_ids]

    return {
        "uploaded": uploaded,
        "errors": errors,
        "analysis": analysis_result,
    }


@router.post("/load-sample")
def load_sample_dataset(
    auto_analyze: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Load the built-in synthetic sample dataset for quick demonstration."""
    if not settings.sample_dir.exists():
        raise HTTPException(status_code=404, detail="Sample dataset folder not found.")

    sample_files = sorted(
        p for p in settings.sample_dir.iterdir()
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS
    )
    if not sample_files:
        raise HTTPException(status_code=404, detail="No sample documents found in sample_dataset/.")

    loaded_ids: list[int] = []
    skipped: list[str] = []
    for path in sample_files:
        raw = path.read_bytes()
        fhash = compute_sha256(raw)
        existing = db.query(Document).filter(Document.file_hash == fhash).first()
        if existing:
            skipped.append(existing.original_filename)
            loaded_ids.append(existing.id)
            continue
        doc = _store_bytes_as_document(db, path.name, raw)
        loaded_ids.append(doc.id)

    analysis_result = None
    if auto_analyze and loaded_ids:
        analysis_result = orchestrator.analyze_documents(db, document_ids=loaded_ids, run_verification=True)

    docs = [_serialize_doc(d, db) for d in db.query(Document).filter(Document.id.in_(loaded_ids)).all()]
    return {
        "loaded_documents": docs,
        "skipped_existing": skipped,
        "analysis": analysis_result,
    }


@router.get("")
def list_documents(
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    file_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = db.query(Document)
    if status and status != "ALL":
        query = query.filter(Document.status == status)
    if file_type and file_type != "ALL":
        query = query.filter(Document.file_type == file_type.lower())
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            (Document.original_filename.ilike(term)) | (Document.extracted_text.ilike(term))
        )
    docs = query.order_by(Document.created_at.desc()).all()
    return {"documents": [_serialize_doc(d, db) for d in docs]}


@router.get("/{doc_id}")
def get_document_detail(doc_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == doc.id)
        .order_by(DocumentPage.page_number.asc())
        .all()
    )
    facts = (
        db.query(Fact)
        .filter(Fact.document_id == doc.id)
        .order_by(Fact.page_number.asc(), Fact.id.asc())
        .all()
    )
    data = _serialize_doc(doc, db)
    data["extracted_text"] = doc.extracted_text
    data["pages"] = [{"page_number": p.page_number, "text": p.text} for p in pages]
    data["facts"] = [
        {
            "id": f.id,
            "page_number": f.page_number,
            "subject": f.subject,
            "attribute": f.attribute,
            "value": f.value,
            "statement": f.statement,
            "entities": json.loads(f.entities_json or "[]"),
            "confidence": f.confidence,
            "extraction_method": f.extraction_method,
        }
        for f in facts
    ]
    return data


@router.get("/{doc_id}/file")
def download_original_document(doc_id: int, db: Session = Depends(get_db)) -> FileResponse:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = Path(doc.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file missing from disk.")
    return FileResponse(path=str(path), filename=doc.original_filename)


@router.post("/analyze")
def analyze_documents(payload: AnalyzeRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    return orchestrator.analyze_documents(
        db=db,
        document_ids=payload.document_ids,
        run_verification=payload.run_verification,
        use_spark=payload.use_spark,
    )


@router.delete("/{doc_id}")
def delete_document(doc_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    # Remove vector embeddings & disk file
    removed_vectors = vector_store.delete_document(doc.id)
    Path(doc.storage_path).unlink(missing_ok=True)

    # Remove verification rows tied primarily to this document
    db.query(FactVerification).filter(FactVerification.primary_document_id == doc.id).delete()

    # Delete document (cascades pages, chunks, facts) + explicit mentions/relationships cleanup
    db.query(EntityMention).filter(EntityMention.document_id == doc.id).delete()
    db.query(Relationship).filter(Relationship.document_id == doc.id).delete()
    db.delete(doc)
    db.commit()

    # Prune entities with zero remaining mentions
    active_entity_ids = {row[0] for row in db.query(EntityMention.entity_id).distinct().all()}
    if active_entity_ids:
        db.query(Entity).filter(~Entity.id.in_(active_entity_ids)).delete(synchronize_session=False)
    else:
        db.query(Entity).delete()
    db.commit()

    kg_stats = kg_store.rebuild_from_db(db)
    return {
        "deleted_document_id": doc_id,
        "removed_vectors": removed_vectors,
        "knowledge_graph": kg_stats,
    }

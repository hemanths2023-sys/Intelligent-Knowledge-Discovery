"""Report Generation Agent endpoints for downloadable PDF reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ReportRecord
from app.schemas import ReportCreateRequest
from app.services.report_generator import generate_pdf_report

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _serialize_report(r: ReportRecord) -> dict[str, Any]:
    return {
        "id": r.id,
        "title": r.title,
        "filename": r.filename,
        "document_ids": json.loads(r.document_ids_json or "[]"),
        "summary_text": r.summary_text,
        "file_exists": Path(r.file_path).exists(),
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.get("")
def list_reports(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.query(ReportRecord).order_by(ReportRecord.created_at.desc()).all()
    return {"reports": [_serialize_report(r) for r in rows]}


@router.post("/generate")
def create_report(payload: ReportCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    result = generate_pdf_report(
        db=db,
        title=payload.title,
        document_ids=payload.document_ids,
        include_ai_summary=payload.include_ai_summary,
    )
    record = ReportRecord(
        title=result["title"],
        filename=result["filename"],
        file_path=result["file_path"],
        document_ids_json=json.dumps(result["document_ids"]),
        summary_text=result["summary_text"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"report": _serialize_report(record)}


@router.get("/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)) -> FileResponse:
    record = db.query(ReportRecord).filter(ReportRecord.id == report_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(record.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Generated PDF file no longer exists on disk.")
    return FileResponse(path=str(path), media_type="application/pdf", filename=record.filename)


@router.delete("/{report_id}")
def delete_report(report_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    record = db.query(ReportRecord).filter(ReportRecord.id == report_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Report not found.")
    Path(record.file_path).unlink(missing_ok=True)
    db.delete(record)
    db.commit()
    return {"deleted_report_id": report_id}

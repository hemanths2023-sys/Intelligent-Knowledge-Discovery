"""Knowledge Graph explorer and entity neighborhood API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.knowledge_graph import kg_store

router = APIRouter(prefix="/api/graph", tags=["Knowledge Graph"])


@router.get("")
def get_knowledge_graph(
    entity_type: str | None = Query(default=None),
    document_id: int | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=150, ge=10, le=500),
) -> dict:
    return kg_store.query_graph(
        entity_type=entity_type,
        document_id=document_id,
        search=search,
        limit=limit,
    )


@router.get("/entity/{entity_id}")
def get_entity_details(entity_id: int) -> dict:
    details = kg_store.get_entity_neighborhood(entity_id)
    if not details:
        raise HTTPException(status_code=404, detail="Entity not found in Knowledge Graph.")
    return details


@router.post("/rebuild")
def rebuild_knowledge_graph(db: Session = Depends(get_db)) -> dict:
    stats = kg_store.rebuild_from_db(db)
    return {"message": "Knowledge graph synchronized from database.", **stats}

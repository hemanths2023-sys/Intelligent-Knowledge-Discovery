"""Conversational AI Research Assistant (Grounded RAG + XAI) endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.research_agent import research_assistant_agent, serialize_chat_message
from app.database import get_db
from app.models import ChatMessage
from app.schemas import ChatRequest

router = APIRouter(prefix="/api/assistant", tags=["AI Research Assistant"])


@router.get("/history")
def get_chat_history(
    session_id: str = Query(default="default"),
    db: Session = Depends(get_db),
) -> dict:
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    return {"messages": [serialize_chat_message(m) for m in msgs]}


@router.post("/ask")
def ask_research_assistant(payload: ChatRequest, db: Session = Depends(get_db)) -> dict:
    reply = research_assistant_agent.answer_question(
        db=db,
        question=payload.question,
        session_id=payload.session_id,
        document_ids=payload.document_ids,
    )
    return {"reply": reply}


@router.delete("/history")
def clear_chat_history(
    session_id: str = Query(default="default"),
    db: Session = Depends(get_db),
) -> dict:
    deleted = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    db.commit()
    return {"cleared": deleted}

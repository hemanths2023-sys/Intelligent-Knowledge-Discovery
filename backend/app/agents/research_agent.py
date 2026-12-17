"""Grounded Agentic RAG Research Assistant with Explainable AI (XAI) trace."""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.models import ChatMessage, Document, FactVerification
from app.services.embeddings import embedding_service
from app.services.knowledge_graph import kg_store
from app.services.llm_provider import GeminiAPIError, GeminiNotConfiguredError, gemini_provider
from app.services.vector_store import vector_store


class ResearchAssistantAgent:
    """
    Autonomous Research Assistant Agent:
    1. Retrieves relevant passages across uploaded documents via FAISS.
    2. Inspects related Knowledge Graph entities and detected FactVerification conflicts.
    3. Refuses to fabricate citations or answer if retrieved evidence is insufficient.
    4. Produces an evidence-grounded response with inline citations & XAI trace.
    """

    name = "Research Assistant Agent"

    def answer_question(
        self,
        db: Session,
        question: str,
        session_id: str = "default",
        document_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        # Save user message
        user_msg = ChatMessage(session_id=session_id, role="user", content=question)
        db.add(user_msg)
        db.commit()

        docs_total = db.query(Document).count()
        if docs_total == 0:
            return self._save_assistant_reply(
                db=db,
                session_id=session_id,
                content="No documents have been uploaded yet. Please upload and analyze PDF, DOCX, or TXT files first.",
                verdict_status="insufficient_evidence",
                confidence=0.0,
                citations=[],
                supporting=[],
                conflicting=[],
                trace={"steps": ["Checked document library: 0 documents available."]},
            )

        q_vec = embedding_service.embed_query(question)
        passages = vector_store.search(q_vec, top_k=6, document_ids=document_ids, min_score=0.20)

        if not passages:
            return self._save_assistant_reply(
                db=db,
                session_id=session_id,
                content=(
                    "Insufficient evidence: I searched all analyzed documents, and no passages matched your "
                    "question with sufficient relevance. Try rephrasing or uploading documents covering this topic."
                ),
                verdict_status="insufficient_evidence",
                confidence=0.12,
                citations=[],
                supporting=[],
                conflicting=[],
                trace={
                    "steps": [
                        "Embedded research question with Sentence-Transformers.",
                        "Searched FAISS vector index across uploaded chunks.",
                        "0 passages met the minimum relevance threshold (0.20).",
                    ],
                    "passages_retrieved": 0,
                },
            )

        # Gather related conflicts from FactVerification table
        q_tokens = {w for w in re.findall(r"[a-z0-9]+", question.lower()) if len(w) > 3}
        all_conflicts = (
            db.query(FactVerification)
            .filter(FactVerification.verdict == "Contradicting")
            .all()
        )
        related_conflicts: list[dict[str, Any]] = []
        for c in all_conflicts:
            c_tokens = set(re.findall(r"[a-z0-9]+", c.claim_text.lower()))
            if len(q_tokens & c_tokens) >= 2:
                related_conflicts.append(
                    {
                        "claim": c.claim_text,
                        "explanation": c.explanation,
                        "supporting": json.loads(c.supporting_evidence_json or "[]"),
                        "conflicting": json.loads(c.conflicting_evidence_json or "[]"),
                    }
                )

        # Find related KG entities mentioned in question or retrieved passages
        kg_snapshot = kg_store.query_graph(limit=60)
        matched_entities = [
            {"id": n["id"], "label": n["label"], "type": n["entity_type"]}
            for n in kg_snapshot["nodes"]
            if n["label"].lower() in question.lower()
            or any(n["label"].lower() in p["content"].lower() for p in passages[:3])
        ][:8]

        supporting_evidence = [
            {
                "document_id": p["document_id"],
                "document_name": p["document_name"],
                "page_number": p["page_number"],
                "excerpt": p["content"][:380],
                "score": p["score"],
            }
            for p in passages
        ]
        citations = []
        seen_cites: set[tuple[int, int]] = set()
        for p in passages:
            key = (p["document_id"], p["page_number"])
            if key not in seen_cites:
                seen_cites.add(key)
                citations.append(
                    {
                        "document_id": p["document_id"],
                        "document_name": p["document_name"],
                        "page_number": p["page_number"],
                        "score": p["score"],
                    }
                )

        if not settings.has_gemini_key:
            top = passages[0]
            content = (
                "Google Gemini API key is not configured, so full natural-language synthesis is paused. "
                f"However, semantic RAG retrieval found {len(passages)} relevant passage(s). "
                f"Top match from [{top['document_name']}, p.{top['page_number']}] (similarity {top['score']}):\n\n"
                f"\"{top['content'][:450]}\"\n\n"
                "Add your GEMINI_API_KEY in `.env` or Settings to enable complete AI answer synthesis."
            )
            return self._save_assistant_reply(
                db=db,
                session_id=session_id,
                content=content,
                verdict_status="api_not_configured",
                confidence=round(float(top["score"]), 2),
                citations=citations,
                supporting=supporting_evidence,
                conflicting=related_conflicts,
                trace={
                    "steps": [
                        "Embedded user question.",
                        f"Retrieved {len(passages)} passage(s) from FAISS.",
                        f"Linked {len(matched_entities)} Knowledge Graph entity node(s).",
                        f"Checked {len(related_conflicts)} cross-document conflict(s).",
                        "Skipped LLM synthesis because GEMINI_API_KEY is not configured.",
                    ],
                    "kg_entities": matched_entities,
                    "top_similarity": top["score"],
                },
            )

        context_block = "\n\n".join(
            f"[Source: {p['document_name']} | Page {p['page_number']} | Relevance: {p['score']}]\n{p['content']}"
            for p in passages
        )
        conflict_block = (
            "\n".join(f"- CONFLICT: {rc['claim']} ({rc['explanation']})" for rc in related_conflicts[:3])
            or "None detected for this topic."
        )
        prompt = (
            f"USER QUESTION: {question}\n\n"
            f"RETRIEVED DOCUMENT PASSAGES:\n{context_block}\n\n"
            f"DETECTED CROSS-DOCUMENT CONFLICTS:\n{conflict_block}\n\n"
            "Return JSON with schema:\n"
            "{\n"
            '  "sufficient_evidence": true or false,\n'
            '  "answer": "Clear, well-structured answer citing sources inline like [DocName, p. X]. If conflicts exist, explicitly present both conflicting claims with their sources. If evidence is insufficient, clearly state so.",\n'
            '  "confidence": 0.0 to 1.0,\n'
            '  "reasoning_summary": "2-3 concise sentences explaining how the retrieved evidence supports the answer."\n'
            "}\n"
            "STRICT RULES:\n"
            "- Use ONLY the retrieved passages above.\n"
            "- NEVER invent citations, document names, numbers, or page numbers.\n"
            "- If the passages do not answer the question, set sufficient_evidence=false."
        )
        try:
            parsed, model_used = gemini_provider.generate_json(
                prompt=prompt,
                system_instruction="You are an evidence-grounded AI Research Assistant.",
                temperature=0.1,
            )
            sufficient = bool(parsed.get("sufficient_evidence", True))
            answer = str(parsed.get("answer", "")).strip()
            confidence = min(1.0, max(0.05, float(parsed.get("confidence", passages[0]["score"]))))
            reasoning = str(parsed.get("reasoning_summary", "")).strip()

            return self._save_assistant_reply(
                db=db,
                session_id=session_id,
                content=answer,
                verdict_status="grounded" if sufficient else "insufficient_evidence",
                confidence=round(confidence, 2),
                citations=citations,
                supporting=supporting_evidence,
                conflicting=related_conflicts,
                trace={
                    "steps": [
                        "Embedded user question with Sentence-Transformers.",
                        f"Retrieved {len(passages)} relevant chunk(s) from FAISS.",
                        f"Linked {len(matched_entities)} Knowledge Graph entity node(s).",
                        f"Checked {len(related_conflicts)} cross-document conflict(s).",
                        f"Generated grounded answer using {model_used}.",
                    ],
                    "model_used": model_used,
                    "reasoning_summary": reasoning,
                    "kg_entities": matched_entities,
                },
            )
        except (GeminiNotConfiguredError, GeminiAPIError) as exc:
            return self._save_assistant_reply(
                db=db,
                session_id=session_id,
                content=(
                    f"Gemini API error: {exc}\n\n"
                    f"Retrieved top evidence from [{passages[0]['document_name']}, p.{passages[0]['page_number']}]: "
                    f"\"{passages[0]['content'][:380]}\""
                ),
                verdict_status="error",
                confidence=round(float(passages[0]["score"]), 2),
                citations=citations,
                supporting=supporting_evidence,
                conflicting=related_conflicts,
                trace={
                    "steps": [
                        f"Retrieved {len(passages)} passage(s) from FAISS.",
                        f"Gemini API call failed: {exc}",
                    ],
                    "kg_entities": matched_entities,
                },
            )

    def _save_assistant_reply(
        self,
        db: Session,
        session_id: str,
        content: str,
        verdict_status: str,
        confidence: float,
        citations: list[dict[str, Any]],
        supporting: list[dict[str, Any]],
        conflicting: list[dict[str, Any]],
        trace: dict[str, Any],
    ) -> dict[str, Any]:
        msg = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=content,
            verdict_status=verdict_status,
            confidence=confidence,
            citations_json=json.dumps(citations),
            supporting_evidence_json=json.dumps(supporting),
            conflicting_evidence_json=json.dumps(conflicting),
            xai_trace_json=json.dumps(trace),
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return serialize_chat_message(msg)


def serialize_chat_message(msg: ChatMessage) -> dict[str, Any]:
    return {
        "id": msg.id,
        "session_id": msg.session_id,
        "role": msg.role,
        "content": msg.content,
        "verdict_status": msg.verdict_status,
        "confidence": msg.confidence,
        "citations": json.loads(msg.citations_json or "[]"),
        "supporting_evidence": json.loads(msg.supporting_evidence_json or "[]"),
        "conflicting_evidence": json.loads(msg.conflicting_evidence_json or "[]"),
        "xai_trace": json.loads(msg.xai_trace_json or "{}"),
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


research_assistant_agent = ResearchAssistantAgent()

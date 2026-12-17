"""Cross-Document Fact Verification Agent with Explainable AI (Supported / Contradicting / Insufficient)."""

from __future__ import annotations

import json
import re
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document, Fact, FactVerification
from app.services.embeddings import embedding_service
from app.services.llm_provider import GeminiAPIError, GeminiNotConfiguredError, gemini_provider
from app.services.vector_store import vector_store


_NUMBER_OR_YEAR_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")
_STOPWORDS = {
    "the", "a", "an", "is", "was", "are", "were", "in", "on", "at", "of", "to", "for",
    "and", "or", "by", "with", "that", "this", "from", "as", "it", "be", "has", "have",
}


def _token_overlap(a: str, b: str) -> float:
    ta = {w for w in re.findall(r"[a-z0-9]+", a.lower()) if w not in _STOPWORDS and len(w) > 2}
    tb = {w for w in re.findall(r"[a-z0-9]+", b.lower()) if w not in _STOPWORDS and len(w) > 2}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, min(len(ta), len(tb)))


def _cosine_matrix(vectors: np.ndarray) -> np.ndarray:
    if len(vectors) == 0:
        return np.zeros((0, 0), dtype=np.float32)
    return np.matmul(vectors, vectors.T)


class FactVerificationAgent:
    """
    Compares claims across different documents to identify:
    - Supported
    - Contradicting
    - Insufficient Evidence
    Never assumes one statement is correct just because another document disagrees.
    """

    name = "Fact Verification Agent"

    def run_cross_document_verification(self, db: Session) -> dict[str, Any]:
        """Compare facts across all uploaded documents and persist verification records."""
        docs = {d.id: d.original_filename for d in db.query(Document).all()}
        facts = db.query(Fact).order_by(Fact.id.asc()).all()

        # Clear previous automatic cross-document verifications while keeping user custom claims
        db.query(FactVerification).filter(FactVerification.is_custom_claim == False).delete()  # noqa: E712
        db.commit()

        if len(facts) < 2:
            return {"verifications_created": 0, "conflicts": 0, "supported": 0, "insufficient": 0}

        statements = [f.statement for f in facts]
        embeddings = embedding_service.embed_texts(statements)
        sim_matrix = _cosine_matrix(embeddings)

        processed_pairs: set[tuple[int, int]] = set()
        candidate_groups: list[tuple[Fact, list[tuple[Fact, float]]]] = []

        for idx, primary in enumerate(facts):
            related: list[tuple[Fact, float]] = []
            for jdx, other in enumerate(facts):
                if idx == jdx or primary.document_id == other.document_id:
                    continue
                pair_key = (min(primary.id, other.id), max(primary.id, other.id))
                if pair_key in processed_pairs:
                    continue

                sem_sim = float(sim_matrix[idx, jdx])
                subj_sim = _token_overlap(primary.subject, other.subject)
                stmt_overlap = _token_overlap(primary.statement, other.statement)

                if sem_sim >= 0.56 or (subj_sim >= 0.5 and stmt_overlap >= 0.35):
                    related.append((other, sem_sim))

            if related:
                related.sort(key=lambda x: x[1], reverse=True)
                top_related = related[:3]
                for other, _ in top_related:
                    processed_pairs.add((min(primary.id, other.id), max(primary.id, other.id)))
                candidate_groups.append((primary, top_related))

        created_count = 0
        conflicts = 0
        supported = 0
        insufficient = 0

        # Limit batch size so verification remains fast and predictable
        for primary, peers in candidate_groups[:25]:
            verdict_data = self._compare_fact_with_peers(primary, peers, docs)
            record = FactVerification(
                claim_text=primary.statement,
                subject=primary.subject,
                attribute=primary.attribute,
                verdict=verdict_data["verdict"],
                confidence=verdict_data["confidence"],
                methodology=verdict_data["methodology"],
                explanation=verdict_data["explanation"],
                primary_fact_id=primary.id,
                primary_document_id=primary.document_id,
                primary_page=primary.page_number,
                supporting_evidence_json=json.dumps(verdict_data["supporting_evidence"]),
                conflicting_evidence_json=json.dumps(verdict_data["conflicting_evidence"]),
                trace_json=json.dumps(verdict_data["trace"]),
                is_custom_claim=False,
            )
            db.add(record)
            created_count += 1
            if verdict_data["verdict"] == "Contradicting":
                conflicts += 1
            elif verdict_data["verdict"] == "Supported":
                supported += 1
            else:
                insufficient += 1

        # Also flag single-source high-importance facts if no cross-doc match exists (up to 5)
        matched_ids = {p.id for p, _ in candidate_groups}
        for fact in facts:
            if fact.id in matched_ids:
                continue
            if created_count >= 30:
                break
            if len({f.document_id for f in facts}) <= 1:
                break
            primary_ev = {
                "document_id": fact.document_id,
                "document_name": docs.get(fact.document_id, f"Doc #{fact.document_id}"),
                "page_number": fact.page_number,
                "statement": fact.statement,
                "similarity": 1.0,
            }
            record = FactVerification(
                claim_text=fact.statement,
                subject=fact.subject,
                attribute=fact.attribute,
                verdict="Insufficient Evidence",
                confidence=0.35,
                methodology="Cross-Document Corroboration Check (No matching secondary source found)",
                explanation=(
                    f"Only one document ({primary_ev['document_name']}, p.{fact.page_number}) mentions this claim. "
                    "No corroborating or contradicting evidence was found in other uploaded documents."
                ),
                primary_fact_id=fact.id,
                primary_document_id=fact.document_id,
                primary_page=fact.page_number,
                supporting_evidence_json=json.dumps([primary_ev]),
                conflicting_evidence_json=json.dumps([]),
                trace_json=json.dumps(
                    {
                        "steps": [
                            "Embedded primary fact statement.",
                            "Compared semantic similarity and subject/attribute overlap against facts in other documents.",
                            "No cross-document match exceeded verification threshold.",
                        ]
                    }
                ),
                is_custom_claim=False,
            )
            db.add(record)
            created_count += 1
            insufficient += 1

        db.commit()
        return {
            "verifications_created": created_count,
            "conflicts": conflicts,
            "supported": supported,
            "insufficient": insufficient,
        }

    def verify_custom_claim(self, db: Session, claim: str) -> FactVerification:
        """Verify an arbitrary user-entered claim against all uploaded document chunks & facts."""
        docs = {d.id: d.original_filename for d in db.query(Document).all()}
        q_vec = embedding_service.embed_query(claim)
        passages = vector_store.search(q_vec, top_k=6, min_score=0.22)

        if not passages:
            record = FactVerification(
                claim_text=claim,
                subject="User Claim",
                attribute="verification",
                verdict="Insufficient Evidence",
                confidence=0.15,
                methodology="RAG Semantic Retrieval + Evidence Grounding Check",
                explanation=(
                    "No relevant passages in the uploaded document library matched this claim above the "
                    "similarity threshold (0.22). Cannot verify or refute."
                ),
                supporting_evidence_json="[]",
                conflicting_evidence_json="[]",
                trace_json=json.dumps(
                    {
                        "steps": [
                            "Generated embedding for user claim.",
                            "Searched FAISS vector index across uploaded documents.",
                            "Found 0 passages meeting minimum relevance threshold.",
                        ],
                        "passages_inspected": 0,
                    }
                ),
                is_custom_claim=True,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            return record

        if settings.has_gemini_key:
            try:
                verdict_data = self._verify_claim_with_gemini(claim, passages)
            except (GeminiNotConfiguredError, GeminiAPIError) as exc:
                verdict_data = self._verify_claim_offline(claim, passages)
                verdict_data["explanation"] += f" (Note: Gemini unavailable: {exc})"
        else:
            verdict_data = self._verify_claim_offline(claim, passages)

        # Ensure document names are cleanly populated
        for ev in verdict_data["supporting_evidence"] + verdict_data["conflicting_evidence"]:
            if not ev.get("document_name") and ev.get("document_id") in docs:
                ev["document_name"] = docs[ev["document_id"]]

        record = FactVerification(
            claim_text=claim,
            subject="User Claim",
            attribute="custom_verification",
            verdict=verdict_data["verdict"],
            confidence=verdict_data["confidence"],
            methodology=verdict_data["methodology"],
            explanation=verdict_data["explanation"],
            supporting_evidence_json=json.dumps(verdict_data["supporting_evidence"]),
            conflicting_evidence_json=json.dumps(verdict_data["conflicting_evidence"]),
            trace_json=json.dumps(verdict_data["trace"]),
            is_custom_claim=True,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def _compare_fact_with_peers(
        self,
        primary: Fact,
        peers: list[tuple[Fact, float]],
        docs: dict[int, str],
    ) -> dict[str, Any]:
        primary_doc = docs.get(primary.document_id, f"Doc #{primary.document_id}")
        primary_ev = {
            "document_id": primary.document_id,
            "document_name": primary_doc,
            "page_number": primary.page_number,
            "statement": primary.statement,
            "similarity": 1.0,
        }

        if settings.has_gemini_key:
            try:
                return self._compare_with_gemini(primary, primary_ev, peers, docs)
            except (GeminiNotConfiguredError, GeminiAPIError):
                pass

        return self._compare_offline(primary, primary_ev, peers, docs)

    def _compare_with_gemini(
        self,
        primary: Fact,
        primary_ev: dict[str, Any],
        peers: list[tuple[Fact, float]],
        docs: dict[int, str],
    ) -> dict[str, Any]:
        peer_lines = []
        peer_map: dict[int, dict[str, Any]] = {}
        for idx, (peer, sim) in enumerate(peers, start=1):
            p_doc = docs.get(peer.document_id, f"Doc #{peer.document_id}")
            ev_obj = {
                "document_id": peer.document_id,
                "document_name": p_doc,
                "page_number": peer.page_number,
                "statement": peer.statement,
                "similarity": round(sim, 3),
            }
            peer_map[idx] = ev_obj
            peer_lines.append(f"[Peer {idx} | {p_doc}, p.{peer.page_number} | sim={sim:.2f}]: {peer.statement}")

        prompt = (
            "Compare the Primary Claim against the Peer Statements from other documents.\n"
            f"Primary Claim [{primary_ev['document_name']}, p.{primary.page_number}]: {primary.statement}\n\n"
            "Peer Statements:\n" + "\n".join(peer_lines) + "\n\n"
            "Return JSON:\n"
            "{\n"
            '  "verdict": "Supported | Contradicting | Insufficient Evidence",\n'
            '  "confidence": 0.0 to 1.0,\n'
            '  "explanation": "Concise neutral comparison explaining agreement, numeric/date/factual conflict, or lack of evidence. Do NOT declare one document automatically right.",\n'
            '  "supporting_peer_indices": [1],\n'
            '  "conflicting_peer_indices": [2]\n'
            "}\n"
            "Rules:\n"
            "- If two documents state different dates, numbers, locations, or mutually exclusive outcomes for the same subject, verdict MUST be 'Contradicting'.\n"
            "- If peer statements corroborate the same fact without conflict, verdict is 'Supported'.\n"
            "- If peer statements are only tangentially related and neither confirm nor refute, verdict is 'Insufficient Evidence'."
        )
        parsed, model_used = gemini_provider.generate_json(
            prompt=prompt,
            system_instruction="You are an objective Fact Verification Agent. Compare evidence neutrally.",
            temperature=0.0,
        )
        verdict = str(parsed.get("verdict", "Insufficient Evidence")).strip()
        if verdict not in {"Supported", "Contradicting", "Insufficient Evidence"}:
            verdict = "Insufficient Evidence"

        supporting = [primary_ev]
        conflicting = []
        for idx in parsed.get("supporting_peer_indices", []):
            if idx in peer_map:
                supporting.append(peer_map[idx])
        for idx in parsed.get("conflicting_peer_indices", []):
            if idx in peer_map:
                conflicting.append(peer_map[idx])

        return {
            "verdict": verdict,
            "confidence": min(1.0, max(0.05, float(parsed.get("confidence", 0.78)))),
            "methodology": f"Cross-Document Semantic Retrieval + Gemini Verification ({model_used})",
            "explanation": str(parsed.get("explanation", "")).strip(),
            "supporting_evidence": supporting,
            "conflicting_evidence": conflicting,
            "trace": {
                "steps": [
                    f"Selected primary claim from {primary_ev['document_name']} (p.{primary.page_number}).",
                    f"Matched {len(peers)} semantically related statement(s) from other documents.",
                    f"Evaluated cross-document agreement/conflict via {model_used}.",
                ],
                "candidate_similarities": [round(s, 3) for _, s in peers],
            },
        }

    def _compare_offline(
        self,
        primary: Fact,
        primary_ev: dict[str, Any],
        peers: list[tuple[Fact, float]],
        docs: dict[int, str],
    ) -> dict[str, Any]:
        """Deterministic cross-document comparison (detects numeric/date conflicts & corroborations)."""
        primary_nums = set(_NUMBER_OR_YEAR_RE.findall(primary.statement))
        supporting = [primary_ev]
        conflicting = []

        for peer, sim in peers:
            p_doc = docs.get(peer.document_id, f"Doc #{peer.document_id}")
            ev_obj = {
                "document_id": peer.document_id,
                "document_name": p_doc,
                "page_number": peer.page_number,
                "statement": peer.statement,
                "similarity": round(sim, 3),
            }
            peer_nums = set(_NUMBER_OR_YEAR_RE.findall(peer.statement))
            overlap = _token_overlap(primary.statement, peer.statement)

            # Contradiction heuristic: high topic/word overlap + differing numeric/year values OR explicit negation mismatch
            neg_primary = bool(re.search(r"\b(not|never|no|failed|cannot|denied|rejected)\b", primary.statement, re.I))
            neg_peer = bool(re.search(r"\b(not|never|no|failed|cannot|denied|rejected)\b", peer.statement, re.I))

            if (primary_nums and peer_nums and primary_nums != peer_nums and (sim >= 0.62 or overlap >= 0.4)) or (
                neg_primary != neg_peer and (sim >= 0.68 or overlap >= 0.45)
            ):
                conflicting.append(ev_obj)
            elif sim >= 0.68 or overlap >= 0.5:
                supporting.append(ev_obj)

        if conflicting:
            c_doc = conflicting[0]
            verdict = "Contradicting"
            confidence = round(min(0.92, 0.72 + 0.2 * c_doc["similarity"]), 2)
            explanation = (
                f"Potential conflict detected between {primary_ev['document_name']} (p.{primary.page_number}) "
                f"and {c_doc['document_name']} (p.{c_doc['page_number']}): differing values or polarity on the same topic. "
                "Both statements are shown side-by-side without assuming either is correct."
            )
        elif len(supporting) > 1:
            verdict = "Supported"
            avg_sim = sum(item["similarity"] for item in supporting[1:]) / (len(supporting) - 1)
            confidence = round(min(0.95, 0.65 + 0.3 * avg_sim), 2)
            explanation = (
                f"Corroborated across {len(supporting)} document(s) with consistent figures and wording "
                f"(mean similarity {avg_sim:.2f})."
            )
        else:
            verdict = "Insufficient Evidence"
            confidence = 0.4
            explanation = (
                "Related passages were found in other documents, but deterministic comparison could not "
                "confirm agreement or direct contradiction."
            )

        return {
            "verdict": verdict,
            "confidence": confidence,
            "methodology": "Sentence-Transformer Similarity + Deterministic Value & Polarity Comparison",
            "explanation": explanation,
            "supporting_evidence": supporting,
            "conflicting_evidence": conflicting,
            "trace": {
                "steps": [
                    f"Compared primary statement from {primary_ev['document_name']} (p.{primary.page_number}).",
                    f"Inspected {len(peers)} candidate cross-document statements.",
                    f"Compared extracted numbers/dates ({sorted(primary_nums)}) and lexical polarity.",
                ],
                "mode": "offline_deterministic",
            },
        }

    def _verify_claim_with_gemini(self, claim: str, passages: list[dict[str, Any]]) -> dict[str, Any]:
        passages_text = "\n\n".join(
            f"[Passage {i} | {p['document_name']}, p.{p['page_number']} | sim={p['score']}]\n{p['content']}"
            for i, p in enumerate(passages, start=1)
        )
        prompt = (
            f"Verify this claim strictly against the retrieved document passages:\nCLAIM: {claim}\n\n"
            f"PASSAGES:\n{passages_text}\n\n"
            "Return JSON:\n"
            "{\n"
            '  "verdict": "Supported | Contradicting | Insufficient Evidence",\n'
            '  "confidence": 0.0 to 1.0,\n'
            '  "explanation": "Concise evidence-grounded explanation citing [Document, p.X]",\n'
            '  "supporting_indices": [1],\n'
            '  "conflicting_indices": []\n'
            "}\n"
            "Never assume a claim is true just because an AI model recognizes it; rely ONLY on the passages."
        )
        parsed, model_used = gemini_provider.generate_json(
            prompt=prompt,
            system_instruction="You are a grounded Fact Verification Agent. Cite only provided passages.",
            temperature=0.0,
        )
        verdict = str(parsed.get("verdict", "Insufficient Evidence")).strip()
        if verdict not in {"Supported", "Contradicting", "Insufficient Evidence"}:
            verdict = "Insufficient Evidence"

        supporting = []
        conflicting = []
        for idx in parsed.get("supporting_indices", []):
            if isinstance(idx, int) and 1 <= idx <= len(passages):
                p = passages[idx - 1]
                supporting.append(
                    {
                        "document_id": p["document_id"],
                        "document_name": p["document_name"],
                        "page_number": p["page_number"],
                        "statement": p["content"][:350],
                        "similarity": p["score"],
                    }
                )
        for idx in parsed.get("conflicting_indices", []):
            if isinstance(idx, int) and 1 <= idx <= len(passages):
                p = passages[idx - 1]
                conflicting.append(
                    {
                        "document_id": p["document_id"],
                        "document_name": p["document_name"],
                        "page_number": p["page_number"],
                        "statement": p["content"][:350],
                        "similarity": p["score"],
                    }
                )

        return {
            "verdict": verdict,
            "confidence": min(1.0, max(0.05, float(parsed.get("confidence", 0.75)))),
            "methodology": f"RAG FAISS Retrieval + Gemini Grounded Verification ({model_used})",
            "explanation": str(parsed.get("explanation", "")).strip(),
            "supporting_evidence": supporting,
            "conflicting_evidence": conflicting,
            "trace": {
                "steps": [
                    "Embedded user claim with Sentence-Transformers.",
                    f"Retrieved top {len(passages)} matching passages via FAISS.",
                    f"Verified claim against retrieved passages using {model_used}.",
                ],
                "passages_inspected": len(passages),
            },
        }

    def _verify_claim_offline(self, claim: str, passages: list[dict[str, Any]]) -> dict[str, Any]:
        claim_nums = set(_NUMBER_OR_YEAR_RE.findall(claim))
        supporting = []
        conflicting = []

        for p in passages[:4]:
            p_nums = set(_NUMBER_OR_YEAR_RE.findall(p["content"]))
            ev = {
                "document_id": p["document_id"],
                "document_name": p["document_name"],
                "page_number": p["page_number"],
                "statement": p["content"][:350],
                "similarity": p["score"],
            }
            if claim_nums and p_nums and not (claim_nums & p_nums) and p["score"] >= 0.45:
                conflicting.append(ev)
            elif p["score"] >= 0.45:
                supporting.append(ev)

        if conflicting and supporting:
            verdict = "Contradicting"
            confidence = 0.72
            explanation = (
                "Retrieved documents contain both matching and conflicting numerical/factual evidence for this claim. "
                "Configure GEMINI_API_KEY for full semantic synthesis."
            )
        elif conflicting:
            verdict = "Contradicting"
            confidence = 0.74
            explanation = (
                f"Retrieved evidence from {conflicting[0]['document_name']} (p.{conflicting[0]['page_number']}) "
                "contains differing numeric/year values compared to the claim."
            )
        elif supporting:
            verdict = "Supported"
            confidence = round(min(0.85, supporting[0]["similarity"]), 2)
            explanation = (
                f"Retrieved high-similarity passage(s) from {supporting[0]['document_name']} "
                f"(p.{supporting[0]['page_number']}, sim={supporting[0]['similarity']})."
            )
        else:
            verdict = "Insufficient Evidence"
            confidence = 0.35
            explanation = (
                "Passages were retrieved with low-to-moderate similarity, and no Gemini API key is configured "
                "for deeper semantic verification."
            )

        return {
            "verdict": verdict,
            "confidence": confidence,
            "methodology": "FAISS Semantic Retrieval + Deterministic Number/Overlap Check (Offline Mode)",
            "explanation": explanation,
            "supporting_evidence": supporting,
            "conflicting_evidence": conflicting,
            "trace": {
                "steps": [
                    "Embedded user claim with Sentence-Transformers.",
                    f"Retrieved {len(passages)} passages via FAISS.",
                    "Compared numeric figures and similarity scores (offline mode).",
                ],
                "passages_inspected": len(passages),
            },
        }


fact_verification_agent = FactVerificationAgent()

"""Fact Extraction Agent & Entity Recognition Agent (Gemini-powered with offline NLP fallback)."""

from __future__ import annotations

import json
import re
from typing import Any

from app.config import settings
from app.services.llm_provider import GeminiAPIError, GeminiNotConfiguredError, gemini_provider


_DATE_PATTERN = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|"
    r"Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2},?\s+\d{4}\b|\b(?:19|20)\d{2}\b"
)
_METRIC_PATTERN = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|percent|GW|MW|kW|MWh|GWh|TWh|million|billion|trillion|USD|\$|tons|km|kg)\b",
    re.IGNORECASE,
)
_ORG_PATTERN = re.compile(
    r"\b([A-Z][A-Za-z0-9&.\-]+(?:\s+[A-Z][A-Za-z0-9&.\-]+){0,4}\s+"
    r"(?:Corporation|Corp\.|Inc\.|Ltd\.|LLC|University|Institute|Authority|Agency|Ministry|"
    r"Commission|Association|Alliance|Energy|Labs|Laboratory|Council|Group|Bank|Foundation))\b"
)
_CAP_PHRASE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b")
_STOP_TITLES = {
    "The", "This", "That", "These", "Those", "Page", "Table", "Figure", "Section",
    "Summary", "Introduction", "Conclusion", "Report", "Document", "Synthetic",
    "However", "Therefore", "Furthermore", "Meanwhile", "Additionally", "January",
    "February", "March", "April", "June", "July", "August", "September", "October",
    "November", "December",
}


class FactExtractionAgent:
    """Extracts structured factual claims and document summaries from real chunk text."""

    name = "Fact Extraction Agent"

    def extract(
        self,
        document_name: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if settings.has_gemini_key:
            try:
                return self._extract_with_gemini(document_name, chunks)
            except (GeminiNotConfiguredError, GeminiAPIError) as exc:
                fallback = self._extract_offline(document_name, chunks)
                fallback["warning"] = f"Gemini unavailable ({exc}); used offline deterministic NLP extraction."
                return fallback
        return self._extract_offline(document_name, chunks)

    def _extract_with_gemini(
        self,
        document_name: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        all_facts: list[dict[str, Any]] = []
        batch_size = 5
        model_used = settings.gemini_model

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            formatted_chunks = "\n\n".join(
                f"[Chunk ID: {c['id']} | Page: {c['page_number']}]\n{c['content']}"
                for c in batch
            )
            prompt = (
                f"Analyze these excerpts from '{document_name}' and extract verifiable factual claims.\n"
                "Return JSON with schema:\n"
                '{"facts": [{"subject": "...", "attribute": "...", "value": "...", '
                '"statement": "complete self-contained factual sentence", "page_number": 1, '
                '"chunk_id": 1, "confidence": 0.9, "entities": ["Entity1", "Entity2"]}]}\n'
                "Rules:\n"
                "- Extract ONLY facts explicitly stated in the excerpts.\n"
                "- Preserve exact numbers, dates, locations, organizations, and names.\n"
                "- Use exact page_number and chunk_id from the excerpt headers.\n"
                "- Keep up to 12 most informative facts per batch.\n\n"
                f"EXCERPTS:\n{formatted_chunks}"
            )
            parsed, model_used = gemini_provider.generate_json(
                prompt=prompt,
                system_instruction="You are a precise Fact Extraction Agent. Never fabricate facts.",
                temperature=0.0,
            )
            raw_facts = parsed.get("facts", []) if isinstance(parsed, dict) else []
            for item in raw_facts:
                if not isinstance(item, dict) or not item.get("statement"):
                    continue
                all_facts.append(
                    {
                        "subject": str(item.get("subject", "")).strip()[:240],
                        "attribute": str(item.get("attribute", "claim")).strip()[:240],
                        "value": str(item.get("value", "")).strip()[:500],
                        "statement": str(item.get("statement", "")).strip(),
                        "page_number": int(item.get("page_number") or batch[0]["page_number"]),
                        "chunk_id": item.get("chunk_id") or batch[0]["id"],
                        "confidence": min(1.0, max(0.1, float(item.get("confidence", 0.85)))),
                        "entities": [str(e).strip() for e in item.get("entities", []) if str(e).strip()],
                        "method": f"gemini:{model_used}",
                    }
                )

        # Generate concise document summary from top chunks
        sample_text = "\n".join(c["content"] for c in chunks[:4])[:3500]
        summary_prompt = (
            f"Summarize the key findings of '{document_name}' in 2-3 concise sentences based ONLY on:\n{sample_text}"
        )
        summary, _ = gemini_provider.generate_text(
            prompt=summary_prompt,
            system_instruction="Summarize strictly from the provided text without extrapolating.",
            temperature=0.1,
        )

        return {
            "summary": summary,
            "facts": all_facts,
            "method": f"gemini:{model_used}",
        }

    def _extract_offline(
        self,
        document_name: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Deterministic sentence-level fact extraction when Gemini key is not yet configured."""
        facts: list[dict[str, Any]] = []
        seen_statements: set[str] = set()

        for c in chunks:
            sentences = re.split(r"(?<=[.!?])\s+", c["content"].strip())
            for sent in sentences:
                s = " ".join(sent.split())
                if len(s) < 35 or len(s) > 420:
                    continue
                if s in seen_statements:
                    continue
                has_signal = bool(
                    _DATE_PATTERN.search(s)
                    or _METRIC_PATTERN.search(s)
                    or re.search(
                        r"\b(established|founded|launched|reported|recorded|reached|located|headquartered|"
                        r"increased|decreased|achieved|deployed|generated|invested|cost|capacity|efficiency)\b",
                        s,
                        re.IGNORECASE,
                    )
                )
                if not has_signal:
                    continue
                seen_statements.add(s)

                subject, attribute, value = _parse_svo_heuristic(s)
                entities = [m.group(1) for m in _ORG_PATTERN.finditer(s)]
                entities += [m.group(0) for m in _DATE_PATTERN.finditer(s)]
                facts.append(
                    {
                        "subject": subject[:240],
                        "attribute": attribute[:240],
                        "value": value[:400],
                        "statement": s,
                        "page_number": c["page_number"],
                        "chunk_id": c["id"],
                        "confidence": 0.72,
                        "entities": list(dict.fromkeys(entities)),
                        "method": "nlp_heuristic",
                    }
                )
                if len(facts) >= 25:
                    break
            if len(facts) >= 25:
                break

        first_sentences = " ".join(c["content"] for c in chunks[:2])
        summary_sents = re.split(r"(?<=[.!?])\s+", first_sentences.strip())[:3]
        summary = " ".join(summary_sents).strip() or f"Processed {document_name} ({len(chunks)} chunks)."

        return {
            "summary": summary,
            "facts": facts,
            "method": "nlp_heuristic",
        }


class EntityRecognitionAgent:
    """Identifies People, Organizations, Locations, Dates, Metrics, and Relationships."""

    name = "Entity Recognition Agent"

    VALID_TYPES = {"PERSON", "ORGANIZATION", "LOCATION", "DATE", "METRIC", "CONCEPT", "EVENT"}

    def extract(
        self,
        document_name: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if settings.has_gemini_key:
            try:
                return self._extract_with_gemini(document_name, chunks)
            except (GeminiNotConfiguredError, GeminiAPIError) as exc:
                fallback = self._extract_offline(document_name, chunks)
                fallback["warning"] = f"Gemini unavailable ({exc}); used offline entity extraction."
                return fallback
        return self._extract_offline(document_name, chunks)

    def _extract_with_gemini(
        self,
        document_name: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        entities_map: dict[str, dict[str, Any]] = {}
        relationships: list[dict[str, Any]] = []
        batch_size = 5
        model_used = settings.gemini_model

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            excerpts = "\n\n".join(f"[Page: {c['page_number']}]\n{c['content']}" for c in batch)
            prompt = (
                f"Extract key named entities and semantic relationships from '{document_name}'.\n"
                "Return JSON:\n"
                "{\n"
                '  "entities": [{"name": "...", "type": "PERSON|ORGANIZATION|LOCATION|DATE|METRIC|CONCEPT|EVENT", '
                '"description": "short role/context", "page_number": 1, "context": "short quote"}],\n'
                '  "relationships": [{"source": "EntityA", "relation": "FOUNDED_IN|LOCATED_IN|REPORTED|PARTNERED_WITH|OPERATES|ACHIEVED|AFFECTS|MEASURED_AT", '
                '"target": "EntityB", "description": "concise relationship fact", "page_number": 1, "confidence": 0.9}]\n'
                "}\n"
                "Rules: Only extract entities and relationships directly supported by the text.\n\n"
                f"TEXT:\n{excerpts}"
            )
            parsed, model_used = gemini_provider.generate_json(
                prompt=prompt,
                system_instruction="You are an Entity Recognition & Knowledge Graph Extraction Agent.",
                temperature=0.0,
            )
            if not isinstance(parsed, dict):
                continue

            for ent in parsed.get("entities", []):
                if not isinstance(ent, dict) or not ent.get("name"):
                    continue
                name = str(ent["name"]).strip()
                etype = str(ent.get("type", "CONCEPT")).upper().strip()
                if etype not in self.VALID_TYPES:
                    etype = "CONCEPT"
                key = name.lower()
                if key not in entities_map:
                    entities_map[key] = {
                        "name": name,
                        "type": etype,
                        "description": str(ent.get("description", "")).strip()[:300],
                        "page_number": int(ent.get("page_number") or batch[0]["page_number"]),
                        "context": str(ent.get("context", "")).strip()[:240],
                    }

            for rel in parsed.get("relationships", []):
                if not isinstance(rel, dict):
                    continue
                src = str(rel.get("source", "")).strip()
                tgt = str(rel.get("target", "")).strip()
                rtype = str(rel.get("relation", "RELATED_TO")).upper().strip().replace(" ", "_")
                if not src or not tgt or src.lower() == tgt.lower():
                    continue
                relationships.append(
                    {
                        "source": src,
                        "target": tgt,
                        "relation_type": rtype[:80],
                        "description": str(rel.get("description", "")).strip()[:300],
                        "page_number": int(rel.get("page_number") or batch[0]["page_number"]),
                        "confidence": min(1.0, max(0.2, float(rel.get("confidence", 0.85)))),
                    }
                )

        return {
            "entities": list(entities_map.values()),
            "relationships": relationships,
            "method": f"gemini:{model_used}",
        }

    def _extract_offline(
        self,
        document_name: str,
        chunks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Deterministic entity & co-occurrence relationship extraction for offline testing."""
        entities_map: dict[str, dict[str, Any]] = {}
        relationships: list[dict[str, Any]] = []
        seen_rels: set[tuple[str, str, str]] = set()

        def _add_entity(name: str, etype: str, page: int, ctx: str) -> None:
            clean = " ".join(name.strip().split())
            if len(clean) < 2 or clean in _STOP_TITLES:
                return
            key = clean.lower()
            if key not in entities_map:
                entities_map[key] = {
                    "name": clean[:200],
                    "type": etype,
                    "description": f"Extracted from {document_name} (p.{page})",
                    "page_number": page,
                    "context": ctx[:220],
                }

        for c in chunks:
            text = c["content"]
            page = c["page_number"]
            sentences = re.split(r"(?<=[.!?])\s+", text)

            for sent in sentences:
                sent_entities: list[str] = []
                for m in _ORG_PATTERN.finditer(sent):
                    val = m.group(1)
                    _add_entity(val, "ORGANIZATION", page, sent)
                    sent_entities.append(val)

                for m in _DATE_PATTERN.finditer(sent):
                    val = m.group(0)
                    _add_entity(val, "DATE", page, sent)
                    sent_entities.append(val)

                for m in _METRIC_PATTERN.finditer(sent):
                    val = m.group(0)
                    _add_entity(val, "METRIC", page, sent)
                    sent_entities.append(val)

                for m in _CAP_PHRASE.finditer(sent):
                    val = m.group(1)
                    first_word = val.split()[0]
                    if first_word in _STOP_TITLES or val.lower() in entities_map:
                        continue
                    etype = "LOCATION" if any(
                        loc in val for loc in ("City", "Valley", "State", "Region", "India", "Europe", "America", "Basin")
                    ) else "CONCEPT"
                    _add_entity(val, etype, page, sent)
                    sent_entities.append(val)

                # Create co-occurrence relationships within the same sentence
                unique_sent_ents = list(dict.fromkeys(sent_entities))
                if len(unique_sent_ents) >= 2:
                    primary = unique_sent_ents[0]
                    for other in unique_sent_ents[1:4]:
                        if primary.lower() == other.lower():
                            continue
                        rel_key = (primary.lower(), "ASSOCIATED_WITH", other.lower())
                        if rel_key not in seen_rels:
                            seen_rels.add(rel_key)
                            relationships.append(
                                {
                                    "source": primary,
                                    "target": other,
                                    "relation_type": "ASSOCIATED_WITH",
                                    "description": sent[:240],
                                    "page_number": page,
                                    "confidence": 0.68,
                                }
                            )

        return {
            "entities": list(entities_map.values())[:60],
            "relationships": relationships[:80],
            "method": "nlp_heuristic",
        }


def _parse_svo_heuristic(sentence: str) -> tuple[str, str, str]:
    """Extract an approximate (subject, attribute, value) tuple from a sentence."""
    verb_match = re.search(
        r"\b(is|was|are|were|reached|recorded|achieved|established|founded|launched|"
        r"reported|increased|decreased|generates|generated|costs|cost|holds|employs)\b",
        sentence,
        re.IGNORECASE,
    )
    if verb_match:
        subj = sentence[: verb_match.start()].strip(" ,;:")
        attr = verb_match.group(1).lower()
        val = sentence[verb_match.end() :].strip(" .,:;")
        return subj or "Document Claim", attr, val or sentence

    tokens = sentence.split()
    subj = " ".join(tokens[:4])
    return subj, "statement", sentence


fact_extraction_agent = FactExtractionAgent()
entity_recognition_agent = EntityRecognitionAgent()

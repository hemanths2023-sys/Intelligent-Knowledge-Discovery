"""Agentic AI Workflow Orchestrator coordinating all 7 specialized agents."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.agents.extraction_agent import entity_recognition_agent, fact_extraction_agent
from app.agents.verification_agent import fact_verification_agent
from app.config import settings
from app.models import (
    AnalysisRun,
    Document,
    DocumentChunk,
    DocumentPage,
    Entity,
    EntityMention,
    Fact,
    Relationship,
)
from app.services.bigdata_pipeline import bigdata_pipeline
from app.services.embeddings import embedding_service
from app.services.knowledge_graph import kg_store, normalize_entity_name
from app.services.vector_store import vector_store


class AgentOrchestrator:
    """
    Coordinates the end-to-end multi-agent workflow:
    1. Document Ingestion Agent (parse + chunk + embed + vector index)
    2. Fact Extraction Agent
    3. Entity Recognition Agent
    4. Knowledge Graph Agent
    5. Fact Verification Agent
    (Research Assistant Agent & Report Generation Agent run on-demand via their endpoints)
    """

    def analyze_documents(
        self,
        db: Session,
        document_ids: list[int] | None = None,
        run_verification: bool = True,
        use_spark: bool = False,
    ) -> dict[str, Any]:
        query = db.query(Document)
        if document_ids:
            query = query.filter(Document.id.in_(document_ids))
        documents = query.all()

        if not documents:
            return {"runs": [], "verification_summary": None, "message": "No documents selected."}

        # Step 1: Big Data Batch Ingestion (parse + chunk in parallel / optional PySpark)
        path_to_doc = {Path(d.storage_path): d for d in documents if Path(d.storage_path).exists()}
        parsed_cache: dict[int, tuple[Any, list[Any]]] = {}

        def _on_parsed(path: Path, parsed: Any, chunks: list[Any]) -> None:
            doc_obj = path_to_doc.get(path)
            if doc_obj:
                parsed_cache[doc_obj.id] = (parsed, chunks)

        pipeline_results = bigdata_pipeline.process_batch_files(
            list(path_to_doc.keys()),
            use_spark=use_spark or settings.spark_enabled,
            on_item_complete=_on_parsed,
        )

        runs_out: list[dict[str, Any]] = []
        total_facts = 0
        total_entities = 0
        total_rels = 0

        for doc in documents:
            t0 = time.perf_counter()
            steps: list[dict[str, Any]] = []
            run = AnalysisRun(
                document_id=doc.id,
                pipeline_mode="pyspark" if (use_spark and bigdata_pipeline.status()["pyspark_installed"]) else "standard",
                status="running",
            )
            db.add(run)
            db.commit()
            db.refresh(run)

            try:
                doc.status = "processing"
                doc.error_message = None
                db.commit()

                # Clear previous derived artifacts for re-analysis idempotency
                vector_store.delete_document(doc.id)
                db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).delete()
                db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
                db.query(Fact).filter(Fact.document_id == doc.id).delete()
                db.query(EntityMention).filter(EntityMention.document_id == doc.id).delete()
                db.query(Relationship).filter(Relationship.document_id == doc.id).delete()
                db.commit()

                # Agent 1: Document Ingestion Agent
                if doc.id not in parsed_cache:
                    raise ValueError(f"Document file could not be parsed: {doc.original_filename}")
                parsed, raw_chunks = parsed_cache[doc.id]

                doc.extracted_text = parsed.full_text
                doc.page_count = parsed.page_count
                doc.char_count = parsed.char_count

                for p in parsed.pages:
                    db.add(DocumentPage(document_id=doc.id, page_number=p.page_number, text=p.text))

                chunk_models: list[DocumentChunk] = []
                for ch in raw_chunks:
                    cm = DocumentChunk(
                        document_id=doc.id,
                        page_number=ch.page_number,
                        chunk_index=ch.chunk_index,
                        content=ch.content,
                        char_start=ch.char_start,
                        char_end=ch.char_end,
                    )
                    db.add(cm)
                    chunk_models.append(cm)
                db.flush()

                for cm in chunk_models:
                    cm.vector_id = cm.id

                if chunk_models:
                    vectors = embedding_service.embed_texts([c.content for c in chunk_models])
                    vector_store.add_items(
                        ids=[c.id for c in chunk_models],
                        vectors=vectors,
                        metadatas=[
                            {
                                "document_id": doc.id,
                                "document_name": doc.original_filename,
                                "page_number": c.page_number,
                                "chunk_index": c.chunk_index,
                                "content": c.content,
                            }
                            for c in chunk_models
                        ],
                    )

                steps.append(
                    {
                        "agent": "Document Ingestion Agent",
                        "status": "completed",
                        "detail": f"Parsed {parsed.page_count} page(s), indexed {len(chunk_models)} chunk(s) into FAISS.",
                    }
                )

                chunk_dicts = [
                    {"id": c.id, "page_number": c.page_number, "content": c.content}
                    for c in chunk_models
                ]

                # Agent 2: Fact Extraction Agent
                fact_res = fact_extraction_agent.extract(doc.original_filename, chunk_dicts)
                doc.summary = fact_res["summary"]
                for f_item in fact_res["facts"]:
                    db.add(
                        Fact(
                            document_id=doc.id,
                            page_number=f_item["page_number"],
                            chunk_id=f_item.get("chunk_id"),
                            subject=f_item["subject"],
                            attribute=f_item["attribute"],
                            value=f_item["value"],
                            statement=f_item["statement"],
                            entities_json=json.dumps(f_item.get("entities", [])),
                            confidence=f_item["confidence"],
                            extraction_method=f_item["method"],
                        )
                    )
                facts_count = len(fact_res["facts"])
                total_facts += facts_count
                steps.append(
                    {
                        "agent": "Fact Extraction Agent",
                        "status": "completed",
                        "detail": f"Extracted {facts_count} fact(s) using {fact_res['method']}.",
                    }
                )

                # Agent 3: Entity Recognition Agent
                ent_res = entity_recognition_agent.extract(doc.original_filename, chunk_dicts)
                entity_lookup: dict[str, Entity] = {}

                for e_item in ent_res["entities"]:
                    norm = normalize_entity_name(e_item["name"])
                    if not norm:
                        continue
                    ent_obj = db.query(Entity).filter(Entity.normalized_name == norm).first()
                    if ent_obj is None:
                        ent_obj = Entity(
                            name=e_item["name"],
                            normalized_name=norm,
                            entity_type=e_item["type"],
                            description=e_item.get("description", ""),
                            mention_count=1,
                        )
                        db.add(ent_obj)
                        db.flush()
                    else:
                        ent_obj.mention_count += 1
                    entity_lookup[norm] = ent_obj
                    db.add(
                        EntityMention(
                            entity_id=ent_obj.id,
                            document_id=doc.id,
                            page_number=e_item.get("page_number", 1),
                            context_snippet=e_item.get("context", ""),
                        )
                    )

                rels_count = 0
                for r_item in ent_res["relationships"]:
                    s_norm = normalize_entity_name(r_item["source"])
                    t_norm = normalize_entity_name(r_item["target"])
                    if not s_norm or not t_norm or s_norm == t_norm:
                        continue
                    s_ent = entity_lookup.get(s_norm) or db.query(Entity).filter(Entity.normalized_name == s_norm).first()
                    if s_ent is None:
                        s_ent = Entity(name=r_item["source"], normalized_name=s_norm, entity_type="CONCEPT")
                        db.add(s_ent)
                        db.flush()
                        entity_lookup[s_norm] = s_ent

                    t_ent = entity_lookup.get(t_norm) or db.query(Entity).filter(Entity.normalized_name == t_norm).first()
                    if t_ent is None:
                        t_ent = Entity(name=r_item["target"], normalized_name=t_norm, entity_type="CONCEPT")
                        db.add(t_ent)
                        db.flush()
                        entity_lookup[t_norm] = t_ent

                    db.add(
                        Relationship(
                            source_entity_id=s_ent.id,
                            target_entity_id=t_ent.id,
                            relation_type=r_item["relation_type"],
                            description=r_item.get("description", ""),
                            document_id=doc.id,
                            page_number=r_item.get("page_number", 1),
                            confidence=r_item.get("confidence", 0.75),
                        )
                    )
                    rels_count += 1

                entities_count = len(ent_res["entities"])
                total_entities += entities_count
                total_rels += rels_count
                steps.append(
                    {
                        "agent": "Entity Recognition Agent",
                        "status": "completed",
                        "detail": f"Identified {entities_count} entity(ies) and {rels_count} relationship(s).",
                    }
                )

                # Agent 4: Knowledge Graph Agent
                db.commit()
                kg_stats = kg_store.rebuild_from_db(db)
                steps.append(
                    {
                        "agent": "Knowledge Graph Agent",
                        "status": "completed",
                        "detail": f"Synchronized NetworkX graph ({kg_stats['nodes']} nodes, {kg_stats['edges']} edges).",
                    }
                )

                doc.status = "completed"
                run.status = "completed"
                run.facts_extracted = facts_count
                run.entities_extracted = entities_count
                run.relationships_extracted = rels_count
                run.agent_steps_json = json.dumps(steps)
                run.duration_ms = int((time.perf_counter() - t0) * 1000)
                db.commit()

                runs_out.append(
                    {
                        "run_id": run.id,
                        "document_id": doc.id,
                        "document_name": doc.original_filename,
                        "status": "completed",
                        "facts_extracted": facts_count,
                        "entities_extracted": entities_count,
                        "relationships_extracted": rels_count,
                        "duration_ms": run.duration_ms,
                        "steps": steps,
                    }
                )
            except Exception as exc:
                doc.status = "failed"
                doc.error_message = str(exc)
                run.status = "failed"
                run.error_message = str(exc)
                steps.append({"agent": "Orchestrator", "status": "failed", "detail": str(exc)})
                run.agent_steps_json = json.dumps(steps)
                run.duration_ms = int((time.perf_counter() - t0) * 1000)
                db.commit()
                runs_out.append(
                    {
                        "run_id": run.id,
                        "document_id": doc.id,
                        "document_name": doc.original_filename,
                        "status": "failed",
                        "error": str(exc),
                        "steps": steps,
                    }
                )

        # Agent 5: Cross-Document Fact Verification Agent
        verification_summary = None
        if run_verification and db.query(Fact).count() >= 2:
            verification_summary = fact_verification_agent.run_cross_document_verification(db)
            if runs_out and runs_out[-1]["status"] == "completed":
                last_run = db.query(AnalysisRun).filter(AnalysisRun.id == runs_out[-1]["run_id"]).first()
                if last_run:
                    last_run.conflicts_detected = verification_summary["conflicts"]
                    steps_list = json.loads(last_run.agent_steps_json or "[]")
                    steps_list.append(
                        {
                            "agent": "Fact Verification Agent",
                            "status": "completed",
                            "detail": (
                                f"Verified {verification_summary['verifications_created']} claim(s): "
                                f"{verification_summary['supported']} supported, "
                                f"{verification_summary['conflicts']} contradicting, "
                                f"{verification_summary['insufficient']} insufficient."
                            ),
                        }
                    )
                    last_run.agent_steps_json = json.dumps(steps_list)
                    db.commit()
                    runs_out[-1]["steps"] = steps_list

        return {
            "runs": runs_out,
            "pipeline_results": pipeline_results,
            "verification_summary": verification_summary,
            "totals": {
                "facts": total_facts,
                "entities": total_entities,
                "relationships": total_rels,
            },
        }


orchestrator = AgentOrchestrator()

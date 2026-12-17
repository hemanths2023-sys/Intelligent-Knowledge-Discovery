"""Offline unit tests for Sentence-Transformer embeddings, FAISS vector store, and NetworkX KG."""

from __future__ import annotations

from pathlib import Path

from app.database import SessionLocal
from app.models import Document, Entity, EntityMention, Relationship
from app.services.embeddings import embedding_service
from app.services.knowledge_graph import KnowledgeGraphStore
from app.services.vector_store import VectorStore


def test_embeddings_and_faiss_search_and_delete(tmp_path: Path):
    store = VectorStore(store_dir=tmp_path / "vec_test")
    texts = [
        "Helios Solar Corp was founded in 2010 in Phoenix, Arizona.",
        "VoltCore Storage Systems achieved 91.5% battery round-trip efficiency.",
    ]
    vecs = embedding_service.embed_texts(texts)
    assert vecs.shape[0] == 2
    assert vecs.shape[1] >= 128

    store.add_items(
        ids=[101, 102],
        vectors=vecs,
        metadatas=[
            {"document_id": 1, "document_name": "docA.pdf", "page_number": 1, "content": texts[0]},
            {"document_id": 2, "document_name": "docB.txt", "page_number": 1, "content": texts[1]},
        ],
    )

    q = embedding_service.embed_query("When was Helios Solar Corp founded?")
    hits = store.search(q, top_k=2, min_score=0.1)
    assert len(hits) >= 1
    assert hits[0]["document_name"] == "docA.pdf"

    removed = store.delete_document(1)
    assert removed == 1
    hits_after = store.search(q, top_k=2, min_score=0.1)
    assert all(h["document_id"] != 1 for h in hits_after)


def test_knowledge_graph_creation_and_neighborhood(tmp_path: Path):
    db = SessionLocal()
    try:
        doc = Document(
            filename="kg_test.txt",
            original_filename="kg_test.txt",
            file_type="txt",
            file_size=100,
            file_hash="abc123",
            storage_path=str(tmp_path / "kg_test.txt"),
            status="completed",
        )
        db.add(doc)
        db.flush()

        e1 = Entity(name="Apex Grid Labs", normalized_name="apex grid labs", entity_type="ORGANIZATION")
        e2 = Entity(name="Dr. Elena Vance", normalized_name="dr. elena vance", entity_type="PERSON")
        db.add_all([e1, e2])
        db.flush()

        db.add(EntityMention(entity_id=e1.id, document_id=doc.id, page_number=1, context_snippet="Apex Grid Labs"))
        db.add(EntityMention(entity_id=e2.id, document_id=doc.id, page_number=1, context_snippet="Dr. Elena Vance"))
        db.add(
            Relationship(
                source_entity_id=e2.id,
                target_entity_id=e1.id,
                relation_type="LEADS",
                description="Chief Grid Architect at Apex Grid Labs",
                document_id=doc.id,
                page_number=1,
                confidence=0.9,
            )
        )
        db.commit()

        kg = KnowledgeGraphStore(graph_path=tmp_path / "kg.json")
        stats = kg.rebuild_from_db(db)
        assert stats["nodes"] >= 2
        assert stats["edges"] >= 1

        detail = kg.get_entity_neighborhood(e2.id)
        assert detail is not None
        assert any(n["entity_name"] == "Apex Grid Labs" and n["relation_type"] == "LEADS" for n in detail["neighbors"])
    finally:
        db.close()

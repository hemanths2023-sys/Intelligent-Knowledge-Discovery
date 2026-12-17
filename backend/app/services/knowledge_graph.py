"""NetworkX Knowledge Graph service designed with a clean interface for future Neo4j migration."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import networkx as nx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document, Entity, EntityMention, Relationship


def normalize_entity_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


class KnowledgeGraphStore:
    """Thread-safe NetworkX MultiDiGraph synchronized with SQLite entities & relationships."""

    def __init__(self, graph_path: Path | None = None) -> None:
        self._lock = threading.RLock()
        self.graph_path = graph_path or settings.graph_path
        self.graph: nx.MultiDiGraph = nx.MultiDiGraph()
        self._load()

    def _load(self) -> None:
        with self._lock:
            if self.graph_path.exists():
                try:
                    data = json.loads(self.graph_path.read_text(encoding="utf-8"))
                    self.graph = nx.node_link_graph(data, directed=True, multigraph=True)
                    return
                except Exception:
                    pass
            self.graph = nx.MultiDiGraph()

    def _save(self) -> None:
        with self._lock:
            data = nx.node_link_data(self.graph)
            self.graph_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def rebuild_from_db(self, db: Session) -> dict[str, int]:
        """Synchronize the NetworkX graph completely from SQLite relational tables."""
        with self._lock:
            new_graph = nx.MultiDiGraph()
            docs = {d.id: d.original_filename for d in db.query(Document).all()}

            mentions_by_entity: dict[int, list[dict[str, Any]]] = {}
            for m in db.query(EntityMention).all():
                mentions_by_entity.setdefault(m.entity_id, []).append(
                    {
                        "document_id": m.document_id,
                        "document_name": docs.get(m.document_id, f"Doc #{m.document_id}"),
                        "page_number": m.page_number,
                        "context": m.context_snippet,
                    }
                )

            entities = db.query(Entity).all()
            for ent in entities:
                ent_mentions = mentions_by_entity.get(ent.id, [])
                doc_refs = sorted({m["document_name"] for m in ent_mentions})
                new_graph.add_node(
                    ent.id,
                    label=ent.name,
                    normalized_name=ent.normalized_name,
                    entity_type=ent.entity_type,
                    description=ent.description,
                    mention_count=ent.mention_count,
                    documents=doc_refs,
                    mentions=ent_mentions[:15],
                )

            relationships = db.query(Relationship).all()
            for rel in relationships:
                if rel.source_entity_id in new_graph and rel.target_entity_id in new_graph:
                    new_graph.add_edge(
                        rel.source_entity_id,
                        rel.target_entity_id,
                        key=rel.id,
                        id=rel.id,
                        relation_type=rel.relation_type,
                        description=rel.description,
                        document_id=rel.document_id,
                        document_name=docs.get(rel.document_id, f"Doc #{rel.document_id}"),
                        page_number=rel.page_number,
                        confidence=rel.confidence,
                    )

            self.graph = new_graph
            self._save()
            return {
                "nodes": self.graph.number_of_nodes(),
                "edges": self.graph.number_of_edges(),
            }

    def query_graph(
        self,
        entity_type: str | None = None,
        document_id: int | None = None,
        search: str | None = None,
        limit: int = 150,
    ) -> dict[str, Any]:
        """Return filtered nodes and edges for interactive frontend visualization."""
        with self._lock:
            search_lower = search.strip().lower() if search else None
            selected_nodes: list[dict[str, Any]] = []
            selected_ids: set[int] = set()

            for node_id, attrs in self.graph.nodes(data=True):
                if entity_type and entity_type != "ALL" and attrs.get("entity_type") != entity_type:
                    continue
                if document_id is not None:
                    doc_ids = {m.get("document_id") for m in attrs.get("mentions", [])}
                    if document_id not in doc_ids:
                        continue
                if search_lower:
                    haystack = f"{attrs.get('label', '')} {attrs.get('description', '')}".lower()
                    if search_lower not in haystack:
                        continue

                degree = self.graph.degree(node_id)
                selected_nodes.append(
                    {
                        "id": node_id,
                        "label": attrs.get("label", str(node_id)),
                        "entity_type": attrs.get("entity_type", "CONCEPT"),
                        "description": attrs.get("description", ""),
                        "mention_count": attrs.get("mention_count", 1),
                        "degree": degree,
                        "documents": attrs.get("documents", []),
                        "mentions": attrs.get("mentions", []),
                    }
                )
                selected_ids.add(node_id)

            # Prioritize well-connected nodes if exceeding limit
            selected_nodes.sort(key=lambda n: (n["degree"], n["mention_count"]), reverse=True)
            selected_nodes = selected_nodes[:limit]
            selected_ids = {n["id"] for n in selected_nodes}

            edges: list[dict[str, Any]] = []
            for u, v, _key, attrs in self.graph.edges(keys=True, data=True):
                if u in selected_ids and v in selected_ids:
                    if document_id is not None and attrs.get("document_id") != document_id:
                        continue
                    edges.append(
                        {
                            "id": attrs.get("id"),
                            "source": u,
                            "target": v,
                            "relation_type": attrs.get("relation_type", "RELATED_TO"),
                            "description": attrs.get("description", ""),
                            "document_id": attrs.get("document_id"),
                            "document_name": attrs.get("document_name", ""),
                            "page_number": attrs.get("page_number", 1),
                            "confidence": attrs.get("confidence", 0.75),
                        }
                    )

            return {
                "nodes": selected_nodes,
                "edges": edges,
                "stats": self.stats(),
            }

    def get_entity_neighborhood(self, entity_id: int) -> dict[str, Any] | None:
        """Return a specific entity, its mentions, and 1-hop connected entities."""
        with self._lock:
            if entity_id not in self.graph:
                return None
            attrs = self.graph.nodes[entity_id]
            neighbors: list[dict[str, Any]] = []

            for _, target, _k, edge in self.graph.out_edges(entity_id, keys=True, data=True):
                t_attrs = self.graph.nodes[target]
                neighbors.append(
                    {
                        "direction": "outgoing",
                        "relation_type": edge.get("relation_type", "RELATED_TO"),
                        "entity_id": target,
                        "entity_name": t_attrs.get("label", ""),
                        "entity_type": t_attrs.get("entity_type", "CONCEPT"),
                        "document_name": edge.get("document_name", ""),
                        "page_number": edge.get("page_number", 1),
                        "description": edge.get("description", ""),
                    }
                )

            for source, _, _k, edge in self.graph.in_edges(entity_id, keys=True, data=True):
                s_attrs = self.graph.nodes[source]
                neighbors.append(
                    {
                        "direction": "incoming",
                        "relation_type": edge.get("relation_type", "RELATED_TO"),
                        "entity_id": source,
                        "entity_name": s_attrs.get("label", ""),
                        "entity_type": s_attrs.get("entity_type", "CONCEPT"),
                        "document_name": edge.get("document_name", ""),
                        "page_number": edge.get("page_number", 1),
                        "description": edge.get("description", ""),
                    }
                )

            return {
                "id": entity_id,
                "label": attrs.get("label", ""),
                "entity_type": attrs.get("entity_type", "CONCEPT"),
                "description": attrs.get("description", ""),
                "mention_count": attrs.get("mention_count", 1),
                "documents": attrs.get("documents", []),
                "mentions": attrs.get("mentions", []),
                "neighbors": neighbors,
            }

    def stats(self) -> dict[str, Any]:
        with self._lock:
            type_counts: dict[str, int] = {}
            for _, attrs in self.graph.nodes(data=True):
                etype = attrs.get("entity_type", "CONCEPT")
                type_counts[etype] = type_counts.get(etype, 0) + 1

            return {
                "engine": "NetworkX MultiDiGraph (Neo4j-ready adapter)",
                "total_nodes": self.graph.number_of_nodes(),
                "total_edges": self.graph.number_of_edges(),
                "entity_types": type_counts,
            }


kg_store = KnowledgeGraphStore()

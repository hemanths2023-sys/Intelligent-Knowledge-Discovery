"""Persistent vector store using FAISS (with automatic NumPy cosine index fallback if FAISS DLL fails)."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import numpy as np

try:
    import faiss  # type: ignore

    _FAISS_AVAILABLE = True
    _FAISS_ERROR = None
except Exception as exc:
    faiss = None  # type: ignore
    _FAISS_AVAILABLE = False
    _FAISS_ERROR = str(exc)

from app.config import settings


class VectorStore:
    """
    Persistent vector index storing chunk embeddings and metadata on disk.
    Uses FAISS IndexFlatIP + IndexIDMap2 when available, and seamlessly falls back
    to an exact NumPy L2-normalized inner-product index if FAISS DLL initialization fails.
    """

    def __init__(self, store_dir: Path | None = None) -> None:
        self._lock = threading.RLock()
        self.store_dir = store_dir or settings.vector_dir
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.store_dir / "faiss.index"
        self.npy_vectors_path = self.store_dir / "vectors.npy"
        self.npy_ids_path = self.store_dir / "ids.npy"
        self.meta_path = self.store_dir / "metadata.json"

        self._use_faiss = _FAISS_AVAILABLE
        self._index = None
        self._vectors = np.zeros((0, 384), dtype=np.float32)
        self._ids = np.zeros((0,), dtype=np.int64)
        self._meta: dict[str, dict[str, Any]] = {}
        self._dimension: int = 384
        self._load()

    def _create_empty_faiss(self, dimension: int):
        self._dimension = dimension
        base = faiss.IndexFlatIP(dimension)
        return faiss.IndexIDMap2(base)

    def _load(self) -> None:
        with self._lock:
            if self.meta_path.exists():
                try:
                    raw = json.loads(self.meta_path.read_text(encoding="utf-8"))
                    self._dimension = int(raw.get("dimension", 384))
                    self._meta = raw.get("items", {})
                except Exception:
                    self._meta = {}

            if self._use_faiss:
                if self.index_path.exists():
                    try:
                        self._index = faiss.read_index(str(self.index_path))
                        self._dimension = int(self._index.d)
                        return
                    except Exception:
                        pass
                self._index = self._create_empty_faiss(self._dimension)
            else:
                if self.npy_vectors_path.exists() and self.npy_ids_path.exists():
                    try:
                        self._vectors = np.load(self.npy_vectors_path)
                        self._ids = np.load(self.npy_ids_path)
                        if len(self._vectors) > 0:
                            self._dimension = int(self._vectors.shape[1])
                        return
                    except Exception:
                        pass
                self._vectors = np.zeros((0, self._dimension), dtype=np.float32)
                self._ids = np.zeros((0,), dtype=np.int64)

    def _save(self) -> None:
        if self._use_faiss and self._index is not None:
            faiss.write_index(self._index, str(self.index_path))
        elif not self._use_faiss:
            np.save(self.npy_vectors_path, self._vectors)
            np.save(self.npy_ids_path, self._ids)
        payload = {"dimension": self._dimension, "items": self._meta}
        self.meta_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_items(
        self,
        ids: list[int],
        vectors: np.ndarray,
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not ids or len(vectors) == 0:
            return
        with self._lock:
            dim = int(vectors.shape[1])
            id_array = np.asarray(ids, dtype=np.int64)
            vec_array = np.asarray(vectors, dtype=np.float32)

            if self._use_faiss:
                if self._index is None or (self._index.ntotal == 0 and self._dimension != dim):
                    self._index = self._create_empty_faiss(dim)
                existing = [cid for cid in ids if str(cid) in self._meta]
                if existing and self._index.ntotal > 0:
                    self._index.remove_ids(np.asarray(existing, dtype=np.int64))
                self._index.add_with_ids(vec_array, id_array)
            else:
                if len(self._vectors) == 0 and self._dimension != dim:
                    self._dimension = dim
                    self._vectors = np.zeros((0, dim), dtype=np.float32)
                # Remove existing duplicates
                if len(self._ids) > 0:
                    mask = ~np.isin(self._ids, id_array)
                    self._ids = self._ids[mask]
                    self._vectors = self._vectors[mask]
                self._ids = np.concatenate([self._ids, id_array]) if len(self._ids) else id_array
                self._vectors = np.vstack([self._vectors, vec_array]) if len(self._vectors) else vec_array

            for cid, meta in zip(ids, metadatas):
                self._meta[str(cid)] = meta
            self._save()

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 6,
        document_ids: list[int] | None = None,
        min_score: float = 0.15,
    ) -> list[dict[str, Any]]:
        with self._lock:
            allowed = set(document_ids) if document_ids else None
            results: list[dict[str, Any]] = []

            if self._use_faiss:
                if self._index is None or self._index.ntotal == 0:
                    return []
                total = int(self._index.ntotal)
                search_k = min(total, max(top_k * 4, 20) if document_ids else top_k)
                q = np.asarray([query_vector], dtype=np.float32)
                scores, id_matrix = self._index.search(q, search_k)
                pairs = zip(scores[0], id_matrix[0])
            else:
                if len(self._vectors) == 0:
                    return []
                q = np.asarray(query_vector, dtype=np.float32)
                sims = np.matmul(self._vectors, q)
                order = np.argsort(-sims)
                pairs = ((float(sims[idx]), int(self._ids[idx])) for idx in order)

            for score, raw_id in pairs:
                if int(raw_id) == -1 or float(score) < min_score:
                    continue
                meta = self._meta.get(str(int(raw_id)))
                if not meta:
                    continue
                if allowed is not None and meta.get("document_id") not in allowed:
                    continue
                results.append(
                    {
                        "chunk_id": int(raw_id),
                        "score": round(float(score), 4),
                        **meta,
                    }
                )
                if len(results) >= top_k:
                    break
            return results

    def delete_document(self, document_id: int) -> int:
        with self._lock:
            to_remove = [
                int(cid)
                for cid, meta in self._meta.items()
                if meta.get("document_id") == document_id
            ]
            if not to_remove:
                return 0
            rem_arr = np.asarray(to_remove, dtype=np.int64)
            if self._use_faiss:
                if self._index is not None and self._index.ntotal > 0:
                    self._index.remove_ids(rem_arr)
            else:
                if len(self._ids) > 0:
                    mask = ~np.isin(self._ids, rem_arr)
                    self._ids = self._ids[mask]
                    self._vectors = self._vectors[mask]
            for cid in to_remove:
                self._meta.pop(str(cid), None)
            self._save()
            return len(to_remove)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = (
                int(self._index.ntotal)
                if (self._use_faiss and self._index is not None)
                else int(len(self._ids))
            )
            return {
                "engine": "FAISS (IndexFlatIP + IndexIDMap2)" if self._use_faiss else "NumPy Cosine Vector Index",
                "faiss_active": self._use_faiss,
                "faiss_fallback_reason": _FAISS_ERROR if not self._use_faiss else None,
                "total_vectors": total,
                "dimension": self._dimension,
            }


vector_store = VectorStore()

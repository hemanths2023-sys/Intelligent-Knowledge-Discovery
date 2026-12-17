"""Local Sentence-Transformers semantic embedding service."""

from __future__ import annotations

import threading
from typing import Sequence
import numpy as np

from app.config import settings


class EmbeddingService:
    """Thread-safe wrapper around SentenceTransformers for CPU/GPU vector generation."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._model_name: str | None = None
        self._load_error: str | None = None

    def _ensure_model(self):
        with self._lock:
            if self._model is not None and self._model_name == settings.embedding_model:
                return self._model
            try:
                from sentence_transformers import SentenceTransformer

                try:
                    self._model = SentenceTransformer(settings.embedding_model, local_files_only=True)
                except Exception:
                    self._model = SentenceTransformer(settings.embedding_model)
                self._model_name = settings.embedding_model
                self._load_error = None
                return self._model
            except Exception as exc:
                self._load_error = str(exc)
                raise RuntimeError(f"Failed to load SentenceTransformer '{settings.embedding_model}': {exc}") from exc

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def dimension(self) -> int:
        model = self._ensure_model()
        if hasattr(model, "get_embedding_dimension"):
            return int(model.get_embedding_dimension())
        return int(model.get_sentence_embedding_dimension())

    def embed_texts(self, texts: Sequence[str]) -> np.ndarray:
        """Return L2-normalized float32 embeddings so dot product equals cosine similarity."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)

        model = self._ensure_model()
        vectors = model.encode(
            list(texts),
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query])[0]

    def status(self) -> dict:
        return {
            "model": settings.embedding_model,
            "loaded": self._model is not None,
            "error": self._load_error,
        }


embedding_service = EmbeddingService()

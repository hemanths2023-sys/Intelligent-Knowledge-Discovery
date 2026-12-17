"""Modular Big Data batch processing pipeline with optional Apache Spark integration."""

from __future__ import annotations

import importlib.util
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable

from app.config import settings
from app.services.chunker import TextChunk, chunk_pages
from app.services.document_parser import ParsedDocument, parse_document


def is_pyspark_available() -> bool:
    return importlib.util.find_spec("pyspark") is not None


class BigDataPipeline:
    """
    Scalable batch document processing engine.
    - Default mode: Concurrent multi-worker Python pipeline (no cluster required).
    - Optional extension: Apache Spark (PySpark) local/cluster execution when enabled & installed.
    """

    def __init__(self, max_workers: int = 4) -> None:
        self.max_workers = max_workers

    def status(self) -> dict[str, Any]:
        pyspark_installed = is_pyspark_available()
        active_engine = (
            "Apache Spark (PySpark)"
            if settings.spark_enabled and pyspark_installed
            else "Modular Concurrent Batch Engine"
        )
        return {
            "active_engine": active_engine,
            "spark_enabled": settings.spark_enabled,
            "pyspark_installed": pyspark_installed,
            "max_workers": self.max_workers,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
        }

    def process_batch_files(
        self,
        file_paths: list[Path],
        use_spark: bool = False,
        on_item_complete: Callable[[Path, ParsedDocument, list[TextChunk]], None] | None = None,
    ) -> list[dict[str, Any]]:
        """Parse and chunk multiple documents using either PySpark or concurrent worker pool."""
        if use_spark and is_pyspark_available():
            return self._process_with_spark(file_paths, on_item_complete)
        return self._process_concurrent(file_paths, on_item_complete)

    def _process_concurrent(
        self,
        file_paths: list[Path],
        on_item_complete: Callable[[Path, ParsedDocument, list[TextChunk]], None] | None = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []

        def _work(path: Path) -> tuple[Path, ParsedDocument, list[TextChunk]]:
            parsed = parse_document(path)
            chunks = chunk_pages(
                parsed.pages,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )
            return path, parsed, chunks

        with ThreadPoolExecutor(max_workers=min(self.max_workers, max(1, len(file_paths)))) as pool:
            future_map = {pool.submit(_work, p): p for p in file_paths}
            for fut in as_completed(future_map):
                path = future_map[fut]
                try:
                    p, parsed, chunks = fut.result()
                    if on_item_complete:
                        on_item_complete(p, parsed, chunks)
                    results.append(
                        {
                            "file": p.name,
                            "status": "ok",
                            "pages": parsed.page_count,
                            "chunks": len(chunks),
                            "engine": "concurrent_batch",
                        }
                    )
                except Exception as exc:
                    results.append({"file": path.name, "status": "error", "error": str(exc)})
        return results

    def _process_with_spark(
        self,
        file_paths: list[Path],
        on_item_complete: Callable[[Path, ParsedDocument, list[TextChunk]], None] | None = None,
    ) -> list[dict[str, Any]]:
        """Optional Apache Spark distributed batch partitioning adapter."""
        from pyspark.sql import SparkSession

        spark = (
            SparkSession.builder.appName("IKD-Document-Batch-Pipeline")
            .master("local[*]")
            .config("spark.ui.enabled", "false")
            .getOrCreate()
        )
        try:
            sc = spark.sparkContext
            rdd = sc.parallelize([str(p) for p in file_paths], numSlices=max(1, min(len(file_paths), 4)))
            chunk_sz = settings.chunk_size
            chunk_ov = settings.chunk_overlap

            def _spark_map(path_str: str) -> dict[str, Any]:
                p = Path(path_str)
                try:
                    parsed = parse_document(p)
                    chunks = chunk_pages(parsed.pages, chunk_size=chunk_sz, chunk_overlap=chunk_ov)
                    return {
                        "path": path_str,
                        "status": "ok",
                        "parsed": parsed,
                        "chunks": chunks,
                    }
                except Exception as exc:
                    return {"path": path_str, "status": "error", "error": str(exc)}

            collected = rdd.map(_spark_map).collect()
            results: list[dict[str, Any]] = []
            for item in collected:
                p = Path(item["path"])
                if item["status"] == "ok":
                    if on_item_complete:
                        on_item_complete(p, item["parsed"], item["chunks"])
                    results.append(
                        {
                            "file": p.name,
                            "status": "ok",
                            "pages": item["parsed"].page_count,
                            "chunks": len(item["chunks"]),
                            "engine": "pyspark",
                        }
                    )
                else:
                    results.append({"file": p.name, "status": "error", "error": item["error"]})
            return results
        finally:
            spark.stop()


bigdata_pipeline = BigDataPipeline()

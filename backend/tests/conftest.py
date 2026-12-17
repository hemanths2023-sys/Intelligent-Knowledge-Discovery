"""Pytest fixtures isolating test database, uploads, FAISS index, graph, and reports."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings
from app.database import Base, engine
from app.services.knowledge_graph import KnowledgeGraphStore, kg_store
from app.services.vector_store import VectorStore, vector_store


@pytest.fixture(scope="session", autouse=True)
def isolated_test_storage(tmp_path_factory):
    """Redirect storage directories into a temporary folder for clean test runs."""
    tmp_root = tmp_path_factory.mktemp("ikd_test_data")
    orig_data = settings.data_dir
    orig_upload = settings.upload_dir
    orig_vector = settings.vector_dir
    orig_report = settings.report_dir
    orig_graph = settings.graph_path

    settings.data_dir = tmp_root
    settings.upload_dir = tmp_root / "uploads"
    settings.vector_dir = tmp_root / "vectors"
    settings.report_dir = tmp_root / "reports"
    settings.graph_path = tmp_root / "knowledge_graph.json"
    for d in (settings.upload_dir, settings.vector_dir, settings.report_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Point singletons to isolated test paths
    vector_store.__init__(store_dir=settings.vector_dir)
    kg_store.__init__(graph_path=settings.graph_path)

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    yield tmp_root

    settings.data_dir = orig_data
    settings.upload_dir = orig_upload
    settings.vector_dir = orig_vector
    settings.report_dir = orig_report
    settings.graph_path = orig_graph
    shutil.rmtree(tmp_root, ignore_errors=True)


@pytest.fixture()
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c

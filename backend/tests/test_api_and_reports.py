"""Integration tests for FastAPI endpoints, end-to-end upload/analyze, and PDF reports."""

from __future__ import annotations

from app.config import settings


def test_api_end_to_end_upload_analyze_graph_verify_report_delete(client):
    # 1. Health & Settings (API key must never be exposed raw)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    settings_res = client.get("/api/settings")
    assert settings_res.status_code == 200
    assert "gemini_api_key" not in settings_res.json()

    # Temporarily force offline mode during deterministic API test if key is empty
    orig_key = settings.gemini_api_key
    if not orig_key:
        settings.gemini_api_key = ""

    # 2. Upload two conflicting TXT documents
    doc1_bytes = (
        b"Helios Solar Corp was established in 2010 in Phoenix, Arizona. "
        b"Dr. Elena Vance serves as Chief Grid Architect at Apex Grid Labs. "
        b"The Nevada Solar Corridor project delivers 850 MW of clean grid capacity."
    )
    doc2_bytes = (
        b"Helios Solar Corp was established in 2012 in Austin, Texas. "
        b"Dr. Elena Vance serves as Chief Grid Architect at Apex Grid Labs. "
        b"The Nevada Solar Corridor project delivers 850 MW of clean grid capacity."
    )

    upload_res = client.post(
        "/api/documents/upload?auto_analyze=true",
        files=[
            ("files", ("report_alpha.txt", doc1_bytes, "text/plain")),
            ("files", ("brief_beta.txt", doc2_bytes, "text/plain")),
        ],
    )
    assert upload_res.status_code == 200
    payload = upload_res.json()
    assert len(payload["uploaded"]) == 2
    doc_ids = [d["id"] for d in payload["uploaded"]]

    # 3. Dashboard reflects real stored records
    dash = client.get("/api/dashboard/summary")
    assert dash.status_code == 200
    assert dash.json()["metrics"]["total_documents"] >= 2

    # 4. Knowledge graph has nodes & edges
    graph_res = client.get("/api/graph")
    assert graph_res.status_code == 200
    assert len(graph_res.json()["nodes"]) >= 1

    # 5. Verification detects the 2010 vs 2012 contradiction
    ver_res = client.get("/api/verification")
    assert ver_res.status_code == 200
    verdicts = [v["verdict"] for v in ver_res.json()["verifications"]]
    assert "Contradicting" in verdicts

    # 6. Research assistant returns citations without crashing
    chat_res = client.post(
        "/api/assistant/ask",
        json={"question": "When was Helios Solar Corp established?", "session_id": "api_test"},
    )
    assert chat_res.status_code == 200
    assert len(chat_res.json()["reply"]["citations"]) >= 1

    # 7. Generate & download valid PDF report
    rep_res = client.post(
        "/api/reports/generate",
        json={"title": "Pytest Verification Report", "include_ai_summary": False},
    )
    assert rep_res.status_code == 200
    rep_id = rep_res.json()["report"]["id"]
    pdf_dl = client.get(f"/api/reports/{rep_id}/download")
    assert pdf_dl.status_code == 200
    assert pdf_dl.content[:4] == b"%PDF"

    # 8. Delete uploaded documents cleanly
    for did in doc_ids:
        del_res = client.delete(f"/api/documents/{did}")
        assert del_res.status_code == 200

"""Offline unit tests for PDF, DOCX, TXT extraction and page-preserving chunking."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document as DocxDocument
from reportlab.lib.pagesizes import LETTER
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate
from reportlab.lib.styles import getSampleStyleSheet

from app.services.chunker import chunk_pages
from app.services.document_parser import parse_document


def test_pdf_extraction_preserves_pages(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=LETTER)
    styles = getSampleStyleSheet()
    doc.build(
        [
            Paragraph("Helios Solar Corp was established in 2010 in Phoenix.", styles["BodyText"]),
            PageBreak(),
            Paragraph("Page two reports 24.8% peak solar conversion efficiency.", styles["BodyText"]),
        ]
    )

    parsed = parse_document(pdf_path)
    assert parsed.page_count == 2
    assert len(parsed.pages) == 2
    assert "2010" in parsed.pages[0].text
    assert "24.8%" in parsed.pages[1].text


def test_docx_extraction_reads_paragraphs_and_tables(tmp_path: Path):
    docx_path = tmp_path / "brief.docx"
    doc = DocxDocument()
    doc.add_paragraph("Helios Solar Corp was established in 2012 in Austin.")
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Company"
    table.rows[0].cells[1].text = "Capacity"
    table.rows[1].cells[0].text = "Nevada Corridor"
    table.rows[1].cells[1].text = "850 MW"
    doc.save(str(docx_path))

    parsed = parse_document(docx_path)
    assert parsed.page_count >= 1
    assert "2012" in parsed.full_text
    assert "850 MW" in parsed.full_text


def test_txt_extraction_and_chunking(tmp_path: Path):
    txt_path = tmp_path / "notes.txt"
    long_text = (
        "Dr. Elena Vance leads Apex Grid Labs. " * 25
        + "\n\n"
        + "VoltCore Storage Systems achieved 91.5% round-trip efficiency. " * 20
    )
    txt_path.write_text(long_text, encoding="utf-8")

    parsed = parse_document(txt_path)
    chunks = chunk_pages(parsed.pages, chunk_size=300, chunk_overlap=60)
    assert len(chunks) >= 3
    assert all(c.page_number >= 1 for c in chunks)
    assert any("Elena Vance" in c.content for c in chunks)


def test_unsupported_extension_raises_error(tmp_path: Path):
    bad_file = tmp_path / "script.exe"
    bad_file.write_text("not allowed", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported file type"):
        parse_document(bad_file)

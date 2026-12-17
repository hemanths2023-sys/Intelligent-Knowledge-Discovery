"""Real document extraction for PDF (PyMuPDF), DOCX (python-docx), and TXT files."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import pymupdf
from docx import Document as DocxDocument

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass
class ParsedPage:
    page_number: int
    text: str


@dataclass
class ParsedDocument:
    pages: list[ParsedPage]
    full_text: str
    page_count: int
    char_count: int


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal and unsafe characters from an uploaded filename."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return cleaned or "document.txt"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _paginate_paragraphs(paragraphs: Sequence[str], chars_per_page: int = 2200) -> list[ParsedPage]:
    """Group paragraphs into logical pages when format lacks native page boundaries."""
    pages: list[ParsedPage] = []
    buffer: list[str] = []
    current_len = 0
    page_num = 1

    for para in paragraphs:
        p = para.strip()
        if not p:
            continue
        if current_len + len(p) > chars_per_page and buffer:
            pages.append(ParsedPage(page_number=page_num, text="\n\n".join(buffer)))
            page_num += 1
            buffer = [p]
            current_len = len(p)
        else:
            buffer.append(p)
            current_len += len(p) + 2

    if buffer:
        pages.append(ParsedPage(page_number=page_num, text="\n\n".join(buffer)))

    return pages


def parse_pdf(file_path: Path) -> ParsedDocument:
    """Extract text page-by-page from a PDF using PyMuPDF."""
    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        raise ValueError(f"Unable to open PDF file '{file_path.name}': {exc}") from exc

    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise ValueError(f"PDF '{file_path.name}' is password-protected and cannot be read.")

        pages: list[ParsedPage] = []
        for idx in range(len(doc)):
            raw = doc[idx].get_text("text") or ""
            cleaned = re.sub(r"\n{3,}", "\n\n", raw).strip()
            if cleaned:
                pages.append(ParsedPage(page_number=idx + 1, text=cleaned))

        if not pages:
            raise ValueError(
                f"No extractable text found in PDF '{file_path.name}'. It may be an image-only scanned PDF."
            )

        full_text = "\n\n".join(f"[Page {p.page_number}]\n{p.text}" for p in pages)
        return ParsedDocument(
            pages=pages,
            full_text=full_text,
            page_count=len(doc),
            char_count=sum(len(p.text) for p in pages),
        )
    finally:
        doc.close()


def parse_docx(file_path: Path) -> ParsedDocument:
    """Extract paragraphs and tables from a DOCX file with page tracking."""
    try:
        doc = DocxDocument(str(file_path))
    except Exception as exc:
        raise ValueError(f"Unable to open DOCX file '{file_path.name}': {exc}") from exc

    blocks: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)

    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            row_text = " | ".join(c for c in cells if c)
            if row_text:
                blocks.append(row_text)

    if not blocks:
        raise ValueError(f"No readable text found in DOCX file '{file_path.name}'.")

    pages = _paginate_paragraphs(blocks)
    full_text = "\n\n".join(f"[Page {p.page_number}]\n{p.text}" for p in pages)
    return ParsedDocument(
        pages=pages,
        full_text=full_text,
        page_count=len(pages),
        char_count=sum(len(p.text) for p in pages),
    )


def parse_txt(file_path: Path) -> ParsedDocument:
    """Extract text from a TXT file using safe encoding fallbacks."""
    raw_bytes = file_path.read_bytes()
    if not raw_bytes.strip():
        raise ValueError(f"TXT file '{file_path.name}' is empty.")

    text = ""
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if not text.strip():
        raise ValueError(f"Could not decode text in '{file_path.name}'.")

    paragraphs = [p.strip() for p in re.split(r"\r?\n\s*\r?\n", text) if p.strip()]
    if not paragraphs:
        paragraphs = [line.strip() for line in text.splitlines() if line.strip()]

    pages = _paginate_paragraphs(paragraphs)
    full_text = "\n\n".join(f"[Page {p.page_number}]\n{p.text}" for p in pages)
    return ParsedDocument(
        pages=pages,
        full_text=full_text,
        page_count=len(pages),
        char_count=sum(len(p.text) for p in pages),
    )


def parse_document(file_path: Path) -> ParsedDocument:
    """Dispatch document extraction based on validated file suffix."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(file_path)
    if suffix == ".docx":
        return parse_docx(file_path)
    if suffix == ".txt":
        return parse_txt(file_path)
    raise ValueError(f"Unsupported file type '{suffix}'. Allowed: PDF, DOCX, TXT.")

"""Page-preserving overlapping text chunker."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.services.document_parser import ParsedPage


@dataclass
class TextChunk:
    page_number: int
    chunk_index: int
    content: str
    char_start: int
    char_end: int


def chunk_pages(
    pages: Sequence[ParsedPage],
    chunk_size: int = 750,
    chunk_overlap: int = 150,
) -> list[TextChunk]:
    """Split document pages into overlapping semantic chunks while preserving page numbers."""
    chunk_size = max(200, chunk_size)
    chunk_overlap = max(0, min(chunk_overlap, chunk_size // 2))

    chunks: list[TextChunk] = []
    global_idx = 0

    for page in pages:
        text = page.text.strip()
        if not text:
            continue

        start = 0
        text_len = len(text)
        while start < text_len:
            end = min(start + chunk_size, text_len)
            if end < text_len:
                # Prefer breaking at sentence boundary or whitespace for cleaner semantic chunks
                window = text[start:end]
                last_period = max(window.rfind(". "), window.rfind(".\n"), window.rfind("\n\n"))
                if last_period > chunk_size * 0.45:
                    end = start + last_period + 1
                else:
                    last_space = window.rfind(" ")
                    if last_space > chunk_size * 0.5:
                        end = start + last_space

            snippet = text[start:end].strip()
            if snippet:
                chunks.append(
                    TextChunk(
                        page_number=page.page_number,
                        chunk_index=global_idx,
                        content=snippet,
                        char_start=start,
                        char_end=end,
                    )
                )
                global_idx += 1

            if end >= text_len:
                break
            next_start = max(start + 1, end - chunk_overlap)
            start = next_start

    return chunks

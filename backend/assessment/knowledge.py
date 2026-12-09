"""Conhecimento por trilha, dividido em blocos menores para recuperação."""

import re
from pathlib import Path
import unicodedata

MAX_CHUNK_CHARS = 1_200
MIN_CHUNK_CHARS = 280
OVERLAP_CHARS = 120


def _terms(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text.lower())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.findall(r"[a-z0-9#+.-]+", normalized)


def _item(title: str, text: str, section: str) -> dict[str, str]:
    normalized = " ".join(text.split())
    return {
        "title": title,
        "text": normalized,
        "section": section,
        "keywords": list(dict.fromkeys(_terms(normalized))),
    }


def _from_markdown(filename: str) -> list[dict[str, str]]:
    raw = (Path(__file__).resolve().parent / "corpus" / filename).read_text(encoding="utf-8")
    chunks = []
    section = ""
    paragraphs: list[str] = []

    def flush() -> None:
        nonlocal paragraphs
        if not paragraphs:
            return
        paragraph = " ".join(paragraphs).strip()
        paragraphs = []
        if not section or not paragraph:
            return
        # Preserve paragraph boundaries while merging short adjacent paragraphs.
        pending = ""
        for part in re.split(r"(?<=[.!?])\s+", paragraph):
            if len(part) > MAX_CHUNK_CHARS:
                if pending:
                    chunks.append(_item(section, pending, section))
                    pending = ""
                start = 0
                while start < len(part):
                    end = min(start + MAX_CHUNK_CHARS, len(part))
                    if end < len(part):
                        boundary = part.rfind(" ", start, end)
                        if boundary > start + MAX_CHUNK_CHARS // 2:
                            end = boundary
                    piece = part[start:end].strip()
                    if piece:
                        chunks.append(_item(section, piece, section))
                    start = end if end >= len(part) else max(end - OVERLAP_CHARS, start + 1)
            elif len(pending) + len(part) + 1 <= MAX_CHUNK_CHARS:
                pending = f"{pending} {part}".strip()
            else:
                if pending:
                    chunks.append(_item(section, pending, section))
                pending = part
        if pending:
            if len(pending) < MIN_CHUNK_CHARS and chunks and chunks[-1]["section"] == section:
                previous = chunks[-1]
                merged = f"{previous['text']} {pending}"
                if len(merged) <= MAX_CHUNK_CHARS:
                    chunks[-1] = _item(section, merged, section)
                else:
                    chunks.append(_item(section, pending, section))
            else:
                chunks.append(_item(section, pending, section))

    for line in raw.splitlines():
        if line.startswith("## "):
            flush()
            section = line[3:].strip()
        elif line.startswith("# "):
            continue
        elif line.strip():
            paragraphs.append(line.strip())
        else:
            flush()
    flush()
    return chunks


def _split_long(section: str, text: str) -> list[dict[str, str]]:
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + MAX_CHUNK_CHARS, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + MAX_CHUNK_CHARS // 2:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            chunks.append(_item(section, piece, section))
        start = end if end >= len(text) else max(end - OVERLAP_CHARS, start + 1)
    return chunks


CATALOG: dict[str, list[dict[str, str]]] = {
    "ai-engineer": _from_markdown("ai-engineer.md"),
    "data": _from_markdown("data.md"),
    "fullstack": _from_markdown("fullstack.md"),
}

CHUNKS = CATALOG["ai-engineer"]
LABELS = {
    "ai-engineer": "AI Engineer",
    "data": "Data",
    "fullstack": "Full Stack",
}

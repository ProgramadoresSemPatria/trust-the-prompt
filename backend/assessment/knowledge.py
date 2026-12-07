"""Conhecimento por área. Cada bloco ## dos markdowns vira um pedaço da coleção."""

import re
from pathlib import Path


def _item(title: str, text: str) -> dict[str, str]:
    return {"title": title, "text": " ".join(text.split())}


def _from_markdown(filename: str) -> list[dict[str, str]]:
    raw = (Path(__file__).resolve().parent / "corpus" / filename).read_text(encoding="utf-8")
    chunks = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines or not lines[0].startswith("## "):
            continue
        body = " ".join(lines[1:]).strip()
        if not body:
            continue
        chunks.append(_item(lines[0][3:].strip(), body))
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

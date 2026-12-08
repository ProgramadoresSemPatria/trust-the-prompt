"""Grok escolhe módulos só entre slugs do catálogo. Sem chave, a montagem determinística vale."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path


def _api_key() -> str:
    if os.environ.get("GROK_API_KEY"):
        return os.environ["GROK_API_KEY"]
    env = Path(__file__).resolve().parents[4] / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GROK_API_KEY" and value.strip():
                return value.strip().strip('"').strip("'")
    return ""


def refine_trail(areas: list[dict], catalog: list[dict], weekly_hours: int) -> str | None:
    key = _api_key()
    if not key:
        return None
    system = (
        "Você monta uma trilha de estudos em PT-BR. Responda só JSON. "
        "Só use resource slugs da lista. Não invente título, link ou material. "
        "Módulos de aprendizado para temas abaixo de 70, do mais fraco ao mais forte, "
        "respeitando pré-requisitos se fizer sentido. Temas fortes viram revisão opcional."
    )
    user = json.dumps(
        {"areas": areas, "weekly_hours": weekly_hours, "catalog": catalog[:180]},
        ensure_ascii=False,
    )
    body = {
        "model": "grok-3",
        "temperature": 0.2,
        "max_tokens": 2500,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    request = urllib.request.Request(
        "https://api.x.ai/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            data = json.load(response)
        return str(data["choices"][0]["message"].get("content") or "").strip() or None
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, TimeoutError, json.JSONDecodeError):
        return None

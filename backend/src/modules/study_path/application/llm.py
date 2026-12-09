"""O LLM escolhe módulos só entre slugs do catálogo. Sem chave, vale a montagem determinística."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from src.config.llm import LLM_USER_AGENT, load_llm_config, sanitize_llm_error_body

logger = logging.getLogger(__name__)


def _api_key() -> str:
    return load_llm_config().api_key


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
    config = load_llm_config()
    body = {
        "model": config.study_path_model,
        "temperature": 0.2,
        "max_tokens": 2500,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    request = urllib.request.Request(
        config.chat_completions_url,
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
            "User-Agent": LLM_USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            data = json.load(response)
        return str(data["choices"][0]["message"].get("content") or "").strip() or None
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        safe_detail = sanitize_llm_error_body(detail, key, body.get("messages"))
        logger.warning("LLM provider HTTP error status=%s body=%s", error.code, safe_detail)
        return None
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError):
        return None

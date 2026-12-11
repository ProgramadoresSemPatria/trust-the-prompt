"""Configuração compartilhada do provedor compatível com a API Chat Completions."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_LLM_BASE_URL = "https://api.x.ai/v1"
DEFAULT_LLM_MODEL = "grok-4"
DEFAULT_STUDY_PATH_MODEL = "grok-3"
DEFAULT_LLM_MODELS = ("grok-4", "grok-3")
LLM_USER_AGENT = "trust-the-prompt/1.0"


def sanitize_llm_error_body(body: str, api_key: str, messages: object) -> str:
    """Remove credentials and request message content before logging provider errors."""
    try:
        parsed = json.loads(body)
    except (TypeError, json.JSONDecodeError):
        sanitized = body
    else:
        def redact_content(value):
            if isinstance(value, dict):
                return {
                    key: "[redigido]" if key.lower() in {"authorization", "api_key"}
                    else "[conteúdo omitido]" if key.lower() in {"messages", "prompt", "content"}
                    else redact_content(item)
                    for key, item in value.items()
                }
            if isinstance(value, list):
                return [redact_content(item) for item in value]
            return value

        sanitized = json.dumps(redact_content(parsed), ensure_ascii=False)

    if api_key:
        sanitized = sanitized.replace(api_key, "[chave redigida]")
    sanitized = re.sub(
        r"(?i)(authorization\s*[:=]\s*(?:bearer\s+)?)[^\s,;\"']+",
        r"\1[redigido]",
        sanitized,
    )
    sanitized = re.sub(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [redigido]", sanitized)

    if isinstance(messages, list):
        for item in messages:
            if not isinstance(item, dict) or item.get("role") != "user":
                continue
            content = item.get("content")
            if isinstance(content, str) and content:
                sanitized = sanitized.replace(content, "[mensagem do usuário omitida]")
    return sanitized[:300]


@dataclass(frozen=True)
class LLMConfig:
    api_key: str = field(repr=False)
    base_url: str
    model: str
    helper_model: str
    study_path_model: str
    models: tuple[str, ...]

    @property
    def chat_completions_url(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return f"{base}/chat/completions"


def _backend_root(anchor: str | Path | None) -> Path:
    if anchor is None:
        return Path(__file__).resolve().parents[2]
    path = Path(anchor).resolve()
    # Mantém a leitura do .env relativa ao main.py da avaliação, útil também no CLI.
    if path.name == "main.py" and path.parent.name == "assessment":
        return path.parent.parent
    return Path(__file__).resolve().parents[2]


def _read_dotenv(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if not separator or not name.strip() or name.lstrip().startswith("#"):
            continue
        cleaned = value.strip().strip('"').strip("'")
        if cleaned:
            values[name.strip()] = cleaned
    return values


def load_llm_config(anchor: str | Path | None = None) -> LLMConfig:
    backend_root = _backend_root(anchor)
    dotenv_values: dict[str, str] = {}
    # O .env do backend tem precedência sobre o .env legado da raiz.
    for env_path in (backend_root.parent / ".env", backend_root / ".env"):
        dotenv_values.update(_read_dotenv(env_path))

    def configured(name: str) -> str:
        return os.environ.get(name, "").strip() or dotenv_values.get(name, "").strip()

    configured_model = configured("LLM_MODEL")
    model = configured_model or DEFAULT_LLM_MODEL
    configured_helper_model = configured("LLM_HELPER_MODEL")
    helper_model = configured_helper_model or model
    study_path_model = configured_helper_model or configured_model or DEFAULT_STUDY_PATH_MODEL

    # Não tenta modelos Grok de fallback em outro provedor configurado.
    models = DEFAULT_LLM_MODELS if not configured_model else (model,)

    # Variáveis do processo têm precedência sobre valores do .env; a chave nova
    # tem precedência sobre a variável legada dentro da mesma origem.
    process_key = os.environ.get("LLM_API_KEY", "").strip() or os.environ.get("GROK_API_KEY", "").strip()
    file_key = dotenv_values.get("LLM_API_KEY", "").strip() or dotenv_values.get("GROK_API_KEY", "").strip()
    api_key = process_key or file_key

    return LLMConfig(
        api_key=api_key,
        base_url=configured("LLM_BASE_URL") or DEFAULT_LLM_BASE_URL,
        model=model,
        helper_model=helper_model,
        study_path_model=study_path_model,
        models=models,
    )


def require_llm_api_key(anchor: str | Path | None = None) -> str:
    key = load_llm_config(anchor).api_key
    if not key:
        raise RuntimeError("Configure LLM_API_KEY ou GROK_API_KEY no ambiente do servidor.")
    return key

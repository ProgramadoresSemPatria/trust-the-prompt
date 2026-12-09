"""Ferramenta local da prova. A interface chama a FastAPI, não este arquivo."""

import json
import re
import sys

from main import (
    run_debug,
    run_debug_check,
    run_defense,
    run_draft,
    run_fixes,
    run_grade,
    run_progress,
    run_project,
    run_project_chat,
    run_project_save,
    run_quiz,
    run_score,
)
from runner import run_code, run_files


def _quota_label(quota_id: str) -> str:
    name = quota_id.lower()
    if "token" in name and "perday" in name:
        return "limite diário de tokens"
    if "token" in name and "perminute" in name:
        return "limite de tokens por minuto"
    if "request" in name and "perday" in name:
        return "limite diário de requisições"
    if "request" in name and "perminute" in name:
        return "limite de requisições por minuto"
    return quota_id


def explain_model_error(text: str) -> str:
    code = ""
    match = re.search(r"(?:Gemini|Modelo) HTTP (\d+)", text)
    if match:
        code = match.group(1)
    if "LLM_API_KEY" in text or "GROK_API_KEY" in text:
        return "Configure LLM_API_KEY ou GROK_API_KEY no ambiente do servidor."
    quotas = re.findall(r'"quotaId"\s*:\s*"([^"]+)"', text)
    if not quotas:
        quotas = re.findall(r'"quotaMetric"\s*:\s*"([^"]+)"', text)
    if quotas:
        details = ", ".join(f"{_quota_label(item)} ({item})" for item in dict.fromkeys(quotas))
        return f"O modelo recusou a chamada ({code or 'limite'}): {details}."
    if code == "429":
        return "O modelo recusou a chamada: limite de uso atingido (429), sem dizer se foi dia, minuto ou token."
    if code == "503":
        return "O modelo está indisponível agora (503)."
    if code in ("401", "403"):
        return f"O modelo recusou a chave de acesso ({code})."
    message = ""
    try:
        parsed = json.loads(text.split(": ", 1)[1])
        message = str(parsed.get("error", {}).get("message") or "")
    except (json.JSONDecodeError, IndexError, AttributeError):
        message = ""
    if message:
        return f"O modelo recusou a chamada{f' ({code})' if code else ''}: {message[:280]}"
    if "ilegível" in text.lower():
        return "O modelo respondeu, mas o JSON veio ilegível."
    if "ausente" in text.lower():
        return "A chave DA API não está no .env."
    return "Não foi possível falar com o modelo agora. Tente de novo."


def main() -> None:
    try:
        command = sys.argv[1]
        if command == "quiz":
            raw = sys.stdin.read() or "{}"
            payload = run_quiz(json.loads(raw))
        elif command == "grade":
            payload = run_grade(json.loads(sys.stdin.read() or "{}"))
        elif command == "debug":
            payload = run_debug(json.loads(sys.stdin.read() or "{}"))
        elif command == "debug-check":
            payload = run_debug_check(json.loads(sys.stdin.read() or "{}"))
        elif command == "progress":
            payload = run_progress(json.loads(sys.stdin.read() or "{}"))
        elif command == "draft":
            payload = run_draft(json.loads(sys.stdin.read() or "{}"))
        elif command == "fixes":
            payload = run_fixes(json.loads(sys.stdin.read() or "{}"))
        elif command == "project":
            payload = run_project(json.loads(sys.stdin.read() or "{}"))
        elif command == "project-chat":
            payload = run_project_chat(json.loads(sys.stdin.read() or "{}"))
        elif command == "defense":
            payload = run_defense(json.loads(sys.stdin.read() or "{}"))
        elif command == "score":
            payload = run_score(json.loads(sys.stdin.read() or "{}"))
        elif command == "project-save":
            payload = run_project_save(json.loads(sys.stdin.read() or "{}"))
        elif command == "run":
            payload = run_code(json.loads(sys.stdin.read() or "{}"))
        elif command == "terminal":
            payload = run_files(json.loads(sys.stdin.read() or "{}"))
        else:
            payload = {"error": "comando desconhecido"}
    except Exception as exc:
        print(exc, file=sys.stderr)
        payload = {"error": explain_model_error(str(exc))}
    json.dump(payload, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()

"""Backend do quiz. Uma chamada gera 15 perguntas. Outra corrige."""

import json
import random
import time
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from knowledge import CATALOG, LABELS
from store import collection_info, search, seed_catalog

app = FastAPI(title="Trust the Prompt")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SESSIONS = Path(__file__).resolve().parent / "sessions.json"
MODEL = "gemini-3.5-flash-lite"


def load_sessions() -> dict:
    if not SESSIONS.exists():
        return {}
    return json.loads(SESSIONS.read_text(encoding="utf-8"))


def save_sessions(data: dict) -> None:
    SESSIONS.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def gemini(prompt: str) -> tuple[dict, int]:
    from store import _api_key

    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 8192,
                "responseMimeType": "application/json",
            },
        }
    ).encode()
    last_error = "Gemini sem resposta"
    for attempt in range(4):
        request = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": _api_key()},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.load(response)
            parts = payload["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            tokens = payload.get("usageMetadata", {}).get("totalTokenCount", 0)
            return json.loads(text), tokens
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            last_error = f"Gemini HTTP {error.code}: {detail[:180]}"
            if error.code not in (429, 503) or attempt == 3:
                raise RuntimeError(last_error) from error
            time.sleep(2 * (attempt + 1))
        except (json.JSONDecodeError, KeyError, IndexError) as error:
            last_error = f"Resposta do modelo ilegível: {error}"
            if attempt == 3:
                raise RuntimeError(last_error) from error
            time.sleep(1)
    raise RuntimeError(last_error)


class GradeIn(BaseModel):
    quizId: str
    answers: list[dict]
    languages: list[str] = []
    userId: str = ""


@app.on_event("startup")
def boot():
    try:
        collection_info()
    except Exception:
        seed_catalog(CATALOG, LABELS)


@app.get("/health")
def health():
    return collection_info()


@app.post("/seed")
def seed():
    totals = seed_catalog(CATALOG, LABELS)
    return {"totals": totals, **collection_info()}


AREAS = {
    "ai-engineer": {
        "label": "AI Engineer",
        "query": "RAG prompt injection fine-tune alucinação embedding agente temperatura",
    },
    "fullstack": {
        "label": "Full Stack",
        "query": "contrato da API HTTP validação autenticação estado da tela transação migração paginação",
    },
    "data": {
        "label": "Data Engineer",
        "query": "ETL qualidade do dado esquema partição carga incremental idempotência warehouse",
    },
}


def remember_user(user_id: str, quiz_id: str, patch: dict) -> None:
    if not user_id:
        return
    sessions = load_sessions()
    key = f"user:{user_id}"
    profile = sessions.get(key) or {"id": user_id, "attempts": []}
    attempts = profile["attempts"]
    current = next((item for item in attempts if item.get("quizId") == quiz_id), None)
    if current is None:
        current = {"quizId": quiz_id}
        attempts.append(current)
    current.update(patch)
    current["updatedAt"] = int(time.time())
    sessions[key] = profile
    save_sessions(sessions)


def run_quiz(body: dict = None) -> dict:
    body = body or {}
    area = str(body.get("area") or "ai-engineer")
    if area not in AREAS:
        return {"error": "Trilha desconhecida"}
    spec = AREAS[area]
    chunks = search(spec["query"], collection=area)
    context = "\n\n".join(f"# {item['title']}\n{item['text']}" for item in chunks)
    data, tokens = gemini(
        f"Escreva um quiz de múltipla escolha em português para quem estuda {spec['label']}. "
        "Use somente as ideias do contexto, mas a pergunta tem de valer sozinha. "
        "Não escreva 'segundo o texto', 'de acordo com o trecho' nem cite banco, coleção ou prova. "
        "Pergunte o conceito: o que é, quando usar, quando não usar. "
        "Cada pergunta tem 4 alternativas e só uma correta. "
        'Devolva JSON {"questions":[{"id":"1","characteristic":"tema","question":"pergunta",'
        '"choices":["texto","texto","texto","texto"],"correct":0}]}. '
        "correct é o índice da alternativa certa, de 0 a 3. Exatamente 15 perguntas.\n\nContexto:\n"
        + context
    )
    raw = data["questions"] if isinstance(data, dict) else data
    questions = []
    for item in raw[:15]:
        choices = [str(choice) for choice in item.get("choices", [])][:4]
        if len(choices) < 4:
            continue
        correct = int(item.get("correct", 0))
        order = list(range(4))
        random.shuffle(order)
        shuffled = [choices[index] for index in order]
        questions.append(
            {
                "id": str(item.get("id", len(questions) + 1)),
                "characteristic": item.get("characteristic", ""),
                "question": item["question"],
                "choices": shuffled,
                "correct": order.index(correct if 0 <= correct <= 3 else 0),
            }
        )
    quiz_id = uuid4().hex[:12]
    sessions = load_sessions()
    sessions[quiz_id] = questions
    sessions[quiz_id + ":meta"] = {"area": area, "label": spec["label"], "userId": str(body.get("userId") or "")}
    save_sessions(sessions)
    return {
        "quizId": quiz_id,
        "area": area,
        "label": spec["label"],
        "tokens": tokens,
        "sources": chunks,
        "questions": [
            {
                "id": item["id"],
                "characteristic": item["characteristic"],
                "question": item["question"],
                "choices": item["choices"],
            }
            for item in questions
        ],
    }


class QuizIn(BaseModel):
    area: str = "ai-engineer"
    userId: str = ""


@app.post("/quiz")
def quiz(body: QuizIn):
    return run_quiz(body.model_dump())


def run_grade(body: dict) -> dict:
    sessions = load_sessions()
    questions = sessions.get(body.get("quizId"))
    if not questions:
        return {"error": "Sessão não encontrada"}
    results = []
    for item in questions:
        given = next(
            (answer.get("choice") for answer in body.get("answers", []) if str(answer.get("id")) == item["id"]),
            None,
        )
        picked = int(given) if given is not None and str(given).isdigit() else -1
        right = picked == item["correct"]
        results.append({"id": item["id"], "correct": right})
    correct = sum(1 for item in results if item["correct"])
    quiz_id = str(body.get("quizId"))
    meta = sessions.get(quiz_id + ":meta") or {}
    sessions[quiz_id + ":state"] = {
        "answers": body.get("answers", []),
        "languages": body.get("languages", []),
        "correct": correct,
        "total": len(questions),
        "area": meta.get("area"),
    }
    save_sessions(sessions)
    return {"saved": True}


def _debug_plan(languages: list[str]) -> list[str]:
    picked = [language for language in languages if language][:5]
    if not picked:
        raise RuntimeError("Nenhuma linguagem selecionada")
    random.shuffle(picked)
    return [picked[index % len(picked)] for index in range(5)]


def run_debug(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    state = sessions.get(quiz_id + ":state")
    if not state:
        return {"error": "Faça o quiz antes do debug"}
    existing = sessions.get(quiz_id + ":debug")
    if existing and all(len(str(task.get("ask") or "")) > 80 for task in existing):
        return {
            "tasks": [
                {
                    "id": task["id"],
                    "language": task["language"],
                    "filename": task["filename"],
                    "symptom": task["symptom"],
                    "code": task["code"],
                    "ask": task.get("ask", ""),
                }
                for task in existing
            ]
        }
    plan = _debug_plan(list(state.get("languages") or []))
    listed = "\n".join(f"{index + 1}. {language}" for index, language in enumerate(plan))
    meta = sessions.get(quiz_id + ":meta") or {}
    label = meta.get("label") or "a trilha escolhida"
    data, _tokens = gemini(
        f"Crie 5 tarefas de programação da área {label}, uma por item, na linguagem indicada. "
        "O cenário tem de ser dessa área, não de outra trilha. "
        "ask é a tarefa completa, em português: o objetivo e o que o programa tem de fazer, em passos concretos. "
        "Exemplo de ask: 'Objetivo: criar um banco de embeddings. Ele deve guardar texto e vetor, "
        "buscar os 3 mais próximos de uma consulta e recusar vetor com tamanho errado.' "
        "Não diga qual é o bug nem a linha. "
        "code é uma tentativa dessa tarefa que já contém um erro. Ao rodar, o erro aparece. "
        "filename combina com a linguagem. symptom é a mensagem curta da falha. bug é a causa, só para guarda. "
        'Devolva JSON {"tasks":[{"id":"1","language":"python","filename":"banco.py","ask":"objetivo e passos","symptom":"erro","code":"código","bug":"causa"}]}.\n'
        + listed
    )
    raw = data["tasks"] if isinstance(data, dict) else data
    tasks = []
    for index, item in enumerate(raw[:5]):
        tasks.append(
            {
                "id": str(item.get("id", index + 1)),
                "language": plan[index],
                "filename": str(item.get("filename") or f"fix-{index + 1}.txt"),
                "ask": str(item.get("ask") or ""),
                "symptom": str(item.get("symptom") or ""),
                "code": str(item.get("code") or ""),
                "bug": str(item.get("bug") or ""),
            }
        )
    sessions[quiz_id + ":debug"] = tasks
    save_sessions(sessions)
    return {
        "tasks": [
            {
                "id": task["id"],
                "language": task["language"],
                "filename": task["filename"],
                "symptom": task["symptom"],
                "code": task["code"],
                "ask": task["ask"],
            }
            for task in tasks
        ]
    }


def run_fixes(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    if quiz_id + ":debug" not in sessions:
        return {"error": "Gere os códigos antes de enviar"}
    fixes = body.get("fixes", [])
    sessions[quiz_id + ":fixes"] = fixes
    save_sessions(sessions)
    meta = sessions.get(quiz_id + ":meta") or {}
    state = sessions.get(quiz_id + ":state") or {}
    remember_user(
        str(body.get("userId") or meta.get("userId") or ""),
        quiz_id,
        {
            "area": meta.get("area"),
            "label": meta.get("label"),
            "status": "concluido",
            "languages": state.get("languages", []),
            "quiz": {"correct": state.get("correct"), "total": state.get("total")},
            "fixes": fixes,
        },
    )
    return {"saved": True}


@app.post("/quiz/grade")
def grade(body: GradeIn):
    return run_grade(body.model_dump())

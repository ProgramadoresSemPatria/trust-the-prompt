"""Backend do quiz. Uma chamada gera 15 perguntas. Outra corrige."""

import json
import random
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from attempt_db import drop_attempt, save_defense, sync_attempt
from knowledge import CATALOG, LABELS

app = FastAPI(title="Trust the Prompt")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SESSIONS = Path(__file__).resolve().parent / "sessions.json"
MODEL = "gemini-3.5-flash-lite"
# Assistente da fase 3. Hoje é o mesmo modelo da prova. Trocar só esta linha quando for outra IA.
HELPER_MODEL = MODEL
HELPER_TOKEN_LIMIT = 10_000


def load_sessions() -> dict:
    if not SESSIONS.exists():
        return {}
    return json.loads(SESSIONS.read_text(encoding="utf-8"))


def save_sessions(data: dict) -> None:
    SESSIONS.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _api_key() -> str:
    import os
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    env = Path(__file__).resolve().parent.parent / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY ausente")


def _generate(model: str, contents: list, *, json_mode: bool, system: str = "", max_tokens: int = 2048, attempts: int = 1) -> tuple[str, int]:

    payload = {
        "contents": contents,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": max_tokens},
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    body = json.dumps(payload).encode()
    last_error = "Gemini sem resposta"
    service_tries = 0
    attempt = 0
    while attempt < max(1, attempts):
        request = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": _api_key()},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                data = json.load(response)
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
            return text, tokens
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            last_error = f"Gemini HTTP {error.code}: {detail[:2000]}"
            if error.code == 503 and service_tries < 2:
                service_tries += 1
                time.sleep(3 * service_tries)
                continue
            raise RuntimeError(last_error) from error
        except (KeyError, IndexError) as error:
            raise RuntimeError(f"Resposta do modelo ilegível: {error}") from error
    raise RuntimeError(last_error)


def gemini(prompt: str, attempts: int = 1) -> tuple[dict, int]:
    text, tokens = _generate(
        MODEL,
        [{"parts": [{"text": prompt}]}],
        json_mode=True,
        max_tokens=16384,
        attempts=attempts,
    )
    try:
        return json.loads(text), tokens
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Resposta do modelo ilegível: {error}") from error


class GradeIn(BaseModel):
    quizId: str
    answers: list[dict]
    languages: list[str] = []
    userId: str = ""


def _store():
    from store import collection_info, seed_catalog
    return collection_info, seed_catalog


@app.on_event("startup")
def boot():
    collection_info, seed_catalog = _store()
    try:
        collection_info()
    except Exception:
        seed_catalog(CATALOG, LABELS)


@app.get("/health")
def health():
    collection_info, _seed_catalog = _store()
    return collection_info()


@app.post("/seed")
def seed():
    collection_info, seed_catalog = _store()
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


def _retrieve(area: str, query: str, limit: int = 6) -> list:
    words = {word for word in query.lower().split() if len(word) > 2}
    ranked = []
    for item in CATALOG[area]:
        text = f"{item['title']} {item['text']}".lower()
        score = sum(1 for word in words if word in text)
        ranked.append((score, item))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _score, item in ranked[:limit]]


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
    chunks = _retrieve(area, spec["query"])
    context = "\n\n".join(f"# {item['title']}\n{item['text']}" for item in chunks)
    languages = [str(item) for item in (body.get("languages") or []) if item][:5]
    plan = _debug_plan(languages)
    listed = "\n".join(f"{index + 1}. {language}" for index, language in enumerate(plan))
    data, tokens = gemini(
        f"Responda em uma única chamada, com as perguntas e os códigos juntos, para quem estuda {spec['label']}. "
        "Não faça outra resposta. Use somente as ideias do contexto, mas cada pergunta tem de valer sozinha. "
        "Não escreva 'segundo o texto', 'de acordo com o trecho' nem cite banco, coleção ou prova. "
        "Pergunte o conceito: o que é, quando usar, quando não usar. "
        "Cada pergunta tem no máximo duas frases e 4 alternativas curtas. Exatamente 15 perguntas. "
        "No mesmo JSON, crie 5 desafios de depurar, um por linguagem, no estilo de um problema fechado. "
        "SQL pode ser uma consulta: diga as tabelas, o filtro e as colunas do resultado. "
        "Nas outras linguagens, seja específico: signature é a função com os parâmetros, returns é a estrutura exata da volta "
        "(nomes dos campos e tipos). ask explica a regra com um exemplo de entrada e a saída esperada. "
        "code tem entre 25 e 40 linhas, parece certo, e esconde um erro de lógica, não um erro de sintaxe. Não diga o bug. "
        "Várias linguagens continuam nesta mesma resposta, sem uma chamada por linguagem. "
        'Devolva JSON {"questions":[{"id":"1","characteristic":"tema","question":"pergunta",'
        '"choices":["texto","texto","texto","texto"],"correct":0}],'
        '"tasks":[{"id":"1","language":"python","filename":"arquivo.py","signature":"def nome(arg: tipo) -> tipo",'
        '"returns":"estrutura exata","ask":"regra e exemplo","symptom":"o que sai errado","code":"código","bug":"causa"}]}. '
        "correct é o índice da alternativa certa, de 0 a 3.\nLinguagens:\n"
        + listed
        + "\n\nContexto:\n"
        + context,
        attempts=1,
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
    raw_tasks = data.get("tasks", []) if isinstance(data, dict) else []
    tasks = []
    for index, item in enumerate(raw_tasks[:5]):
        tasks.append(
            {
                "id": str(item.get("id", index + 1)),
                "language": plan[index] if index < len(plan) else plan[-1],
                "filename": str(item.get("filename") or f"fix-{index + 1}.txt"),
                "ask": str(item.get("ask") or ""),
                "signature": str(item.get("signature") or ""),
                "returns": str(item.get("returns") or ""),
                "symptom": str(item.get("symptom") or ""),
                "code": str(item.get("code") or ""),
                "bug": str(item.get("bug") or ""),
            }
        )
    quiz_id = uuid4().hex[:12]
    sessions = load_sessions()
    sessions[quiz_id] = questions
    sessions[quiz_id + ":debug"] = tasks
    sessions[quiz_id + ":meta"] = {
        "area": area,
        "label": spec["label"],
        "userId": str(body.get("userId") or ""),
        "languages": languages,
    }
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
    given_ids = {str(answer.get("id")) for answer in body.get("answers", []) if str(answer.get("choice")) != ""}
    if any(item["id"] not in given_ids for item in questions):
        return {"error": "Responda todas as perguntas antes de seguir."}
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
    sync_attempt(sessions, quiz_id, str(body.get("userId") or ""))
    return {"saved": True}


def _debug_plan(languages: list[str]) -> list[str]:
    picked = [language for language in languages if language][:5]
    if not picked:
        raise RuntimeError("Nenhuma linguagem selecionada")
    random.shuffle(picked)
    return [picked[index % len(picked)] for index in range(5)]


def _debug_payload(tasks: list) -> dict:
    return {
        "tasks": [
            {
                "id": task["id"],
                "language": task["language"],
                "filename": task["filename"],
                "symptom": task["symptom"],
                "code": task["code"],
                "ask": task.get("ask", ""),
                "signature": task.get("signature", ""),
                "returns": task.get("returns", ""),
            }
            for task in tasks
        ]
    }


def run_debug(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    state = sessions.get(quiz_id + ":state")
    if not state:
        return {"error": "Faça o quiz antes do debug"}
    existing = sessions.get(quiz_id + ":debug")
    if not isinstance(existing, list) or not existing:
        return {"error": "As cinco partes não vieram na chamada do quiz."}
    return _debug_payload(existing)


def _project_view(project: dict, meta: dict) -> dict:
    return {
        "area": meta.get("area"),
        "label": meta.get("label"),
        "languages": meta.get("languages") or [],
        "title": project.get("title") or "Mini projeto",
        "scenario": project.get("scenario") or "",
        "brief": project.get("brief") or "",
        "pieces": project.get("pieces") or [],
        "acceptance": project.get("acceptance") or [],
        "chat": project.get("chat") or [],
        "files": project.get("files") or [],
        "tokens": int(project.get("tokens") or 0),
        "tokenLimit": HELPER_TOKEN_LIMIT,
        "change": project.get("change") or "",
    }


def run_fixes(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    if quiz_id + ":debug" not in sessions:
        return {"error": "Gere os códigos antes de enviar"}
    sessions[quiz_id + ":fixes"] = body.get("fixes", [])
    save_sessions(sessions)
    sync_attempt(sessions, quiz_id, str(body.get("userId") or ""))
    return {"saved": True}


def run_project(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    if quiz_id + ":fixes" not in sessions:
        return {"error": "Termine o debug antes do mini projeto"}
    meta = sessions.get(quiz_id + ":meta") or {}
    area = str(meta.get("area") or "")
    if area not in AREAS:
        return {"error": "Trilha sem mini projeto"}
    stored = sessions.get(quiz_id + ":project-brief")
    if isinstance(stored, dict) and stored.get("brief") and stored.get("pieces"):
        chat = []
        recovered = []
        for item in stored.get("chat") or []:
            reply, files = _helper_payload(str(item.get("text") or ""))
            if files:
                recovered = files
            chat.append({"role": item.get("role"), "text": reply if files else item.get("text")})
        stored["pieces"] = [_spell_piece(item, index) for index, item in enumerate(stored.get("pieces") or [])]
        if recovered and not stored.get("files"):
            stored["files"] = recovered
        if isinstance(stored.get("draft"), str) and stored["draft"].strip() and not stored.get("files"):
            stored["files"] = [{"name": "main.py", "code": stored["draft"]}]
        stored["chat"] = chat
        if stored.get("change"):
            stored["change"] = _plan_change(area, stored.get("pieces") or [])
        sessions[quiz_id + ":project-brief"] = stored
        save_sessions(sessions)
        return _project_view(stored, meta)
    spec = AREAS[area]
    languages = ", ".join(meta.get("languages") or []) or "a que a pessoa escolher"
    data, _tokens = gemini(
        f"Você abre a fase 3 da avaliação de {spec['label']}, no formato de um laboratório: "
        "a pessoa monta as peças, como numa prova prática em que cada bloco precisa existir e se ligar no outro. "
        f"Linguagens permitidas: {languages}. "
        "Não entregue código. O pedido tem de ser fechado: cada peça diz o arquivo, a função e as variáveis, com esses nomes exatos. "
        "Não use sinônimos. acceptance cita a função e o que ela devolve. "
        'Devolva JSON {"title":"título curto","scenario":"uma frase","brief":"Crie os arquivos abaixo com estes nomes.",'
        '"pieces":[{"name":"Entrada","file":"entrada.py","function":"criar_pedido","variables":["cliente","item"],'
        '"must":"devolve um dicionário com as chaves cliente e item"}],'
        '"acceptance":["criar_pedido sem item devolve erro","criar_pedido com cliente e item devolve os dois"]}.',
        attempts=1,
    )
    pieces = []
    for item in (data.get("pieces") or [])[:4]:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        variables = [str(name) for name in (item.get("variables") or [])][:4]
        pieces.append(
            {
                "name": str(item.get("name")),
                "file": str(item.get("file") or ""),
                "function": str(item.get("function") or ""),
                "variables": variables,
                "must": str(item.get("must") or item.get("job") or ""),
                "job": str(item.get("job") or item.get("must") or ""),
            }
        )
    project = {
        "title": str(data.get("title") or "Mini projeto"),
        "scenario": str(data.get("scenario") or ""),
        "brief": str(data.get("brief") or ""),
        "pieces": pieces,
        "acceptance": [str(item) for item in (data.get("acceptance") or [])][:3],
        "chat": [],
    }
    if not project["brief"]:
        return {"error": "O modelo não devolveu o pedido do mini projeto."}
    sessions[quiz_id + ":project-brief"] = project
    save_sessions(sessions)
    return _project_view(project, meta)


def _files_from(data: dict) -> list:
    files = []
    for item in data.get("files") or []:
        if not isinstance(item, dict):
            continue
        code = item.get("code") or item.get("content") or ""
        if not str(code).strip():
            continue
        name = str(item.get("name") or item.get("filename") or f"arquivo-{len(files) + 1}.py").replace("\\", "/").split("/")[-1]
        files.append({"name": name[:80], "code": str(code)})
    if not files and str(data.get("code") or "").strip():
        files.append({"name": "main.py", "code": str(data["code"])})
    return files[:6]


def _helper_payload(raw: str) -> tuple[str, list]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[: text.rfind("```")].strip()
    data = None
    if text[:1] in "{[":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            try:
                import ast
                data = ast.literal_eval(text)
            except (ValueError, SyntaxError):
                data = None
    if isinstance(data, dict):
        reply = str(data.get("reply") or "").strip() or "Atualizei a montagem."
        return reply, _files_from(data)
    blocks = re.findall(r"```[a-zA-Z0-9]*\n([\s\S]*?)```", raw or "")
    if blocks:
        files = [{"name": f"arquivo-{index + 1}.py", "code": block.strip()} for index, block in enumerate(blocks[:6]) if block.strip()]
        if files:
            return "Coloquei os arquivos na montagem.", files
    return text, []


def run_project_chat(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    message = str(body.get("message") or "").strip()
    if not message:
        return {"error": "Escreva o que você quer pedir à IA."}
    sessions = load_sessions()
    project = sessions.get(quiz_id + ":project-brief")
    if not isinstance(project, dict) or not project.get("brief"):
        return {"error": "Abra o mini projeto antes de falar com a IA."}
    used = int(project.get("tokens") or 0)
    if used >= HELPER_TOKEN_LIMIT:
        return {
            "error": "Os 10.000 tokens desta prova acabaram.",
            "tokens": used,
            "tokenLimit": HELPER_TOKEN_LIMIT,
        }
    history = []
    for item in project.get("chat") or []:
        reply, _files = _helper_payload(str(item.get("text") or ""))
        history.append({"role": item.get("role"), "text": reply or item.get("text") or ""})
    history.append({"role": "user", "text": message[:4000]})
    contents = [
        {"role": "user" if item["role"] == "user" else "model", "parts": [{"text": item["text"]}]}
        for item in history
        if item.get("text")
    ]
    current_files = body.get("files") or []
    if not current_files and str(body.get("code") or "").strip():
        current_files = [{"name": "main.py", "code": body.get("code")}]
    listed = "\n\n".join(
        f"### {item.get('name')}\n{item.get('code')}" for item in current_files if isinstance(item, dict)
    )
    raw, spent = _generate(
        HELPER_MODEL,
        contents,
        json_mode=True,
        max_tokens=4096,
        attempts=1,
        system=(
            "Você é a IA assistente dentro do editor. Você não é o avaliador e não dá nota. "
            "Se a pessoa só cumprimentar, testar o chat ou não pedir para criar, alterar ou corrigir código, "
            "responda curto e deixe files vazio. Não comece a montar sozinho. "
            "Só preencha files quando ela pedir para fazer, criar, montar, escrever, alterar ou corrigir. "
            "Aí você faz exatamente isso, em arquivos separados, com código que rode, e no reply sugere um próximo passo. "
            "Às vezes a sugestão é sólida. Às vezes esconde uma pegadinha. Não avise se é pegadinha. "
            "Até 6 arquivos. Não escreva o código na conversa. "
            'Devolva JSON {"reply":"...","files":[{"name":"entrada.py","code":"arquivo completo"}]}.\n\n'
            f"Título: {project.get('title')}\n"
            f"Cenário: {project.get('scenario')}\n"
            f"Pedido: {project.get('brief')}\n"
            f"Peças: {'; '.join(item.get('name', '') + ' — ' + item.get('job', '') for item in project.get('pieces') or [])}\n"
            f"Testes: {'; '.join(project.get('acceptance') or [])}\n"
            f"Mudança de plano: {project.get('change') or 'ainda não'}\n\n"
            f"Arquivos atuais:\n{listed or '(nenhum)'}"
        ),
    )
    reply, files = _helper_payload(raw)
    asked = any(
        cue in message.lower()
        for cue in ("faz", "faç", "cri", "mont", "escrev", "cod", "implement", "alter", "corrig", "adicion", "arquivo", "funç", "funcao", "refaz", "program", "classe", "bug", "erro")
    )
    if not asked:
        files = []
    if not reply:
        reply = "Atualizei a montagem." if files else "Quando quiser, diga o que eu devo montar."
    history.append({"role": "assistant", "text": reply})
    if files:
        project["files"] = files
    project["tokens"] = used + int(spent or 0)
    project["chat"] = history[-40:]
    sessions[quiz_id + ":project-brief"] = project
    save_sessions(sessions)
    return {
        "reply": reply,
        "files": files,
        "chat": project["chat"],
        "tokens": project["tokens"],
        "tokenLimit": HELPER_TOKEN_LIMIT,
    }


def _spell_piece(piece: dict, index: int) -> dict:
    if piece.get("file") and piece.get("function") and piece.get("variables"):
        return piece
    raw = str(piece.get("name") or f"peca{index + 1}").lower()
    slug = "".join(char if char.isalnum() else "_" for char in raw).strip("_") or f"peca{index + 1}"
    variables = piece.get("variables") or ["entrada", "saida"]
    return {
        **piece,
        "file": piece.get("file") or f"{slug}.py",
        "function": piece.get("function") or f"criar_{slug}",
        "variables": variables,
        "must": piece.get("must") or piece.get("job") or "devolve um dicionário com essas variáveis",
    }


def _plan_change(area: str, pieces: list) -> str:
    del pieces
    if area == "data":
        return (
            "O cliente mudou de ideia: a carga não pode mais repetir linha. "
            "Some a variável copia. Se copia for igual a uma linha já gravada, não grave de novo e some 1 em recusadas."
        )
    if area == "ai-engineer":
        return (
            "Seu chefe pediu para fazer de um jeito mais seguro: resposta sem fonte não passa. "
            "Some a variável fonte. Se fonte vier vazia, recuse mesmo com o JSON válido."
        )
    return (
        "O cliente mudou de ideia: agora todo pedido precisa de prazo. "
        "Some a variável prazo. Se prazo vier vazio, o pedido não passa, e a saída de sucesso tem de mostrar prazo."
    )


DEFENSE_COUNT = 8


def _defense_fallback(files: list) -> list:
    name = next((str(item.get("name")) for item in files if isinstance(item, dict) and item.get("name")), "o arquivo")
    return [
        {"id": "1", "kind": "text", "ask": f"Em {name}, qual dado entra, o que a função decide e o que sai? Aponte a linha.", "cite": ""},
        {"id": "2", "kind": "text", "ask": "Por que esse nome de variável ficou assim? O que mudaria se o nome escondesse o papel dela?", "cite": ""},
        {"id": "3", "kind": "text", "ask": "O que esse código faz com entrada vazia ou repetida, e por que essa foi a regra?", "cite": ""},
        {"id": "4", "kind": "text", "ask": "Se você tirasse uma função daqui, qual parte do sistema quebraria primeiro?", "cite": ""},
        {
            "id": "5",
            "kind": "choice",
            "ask": "Olhando o código, o que acontece com um caso vazio?",
            "cite": "",
            "options": [
                {"id": "a", "text": "Recusa e não segue o fluxo."},
                {"id": "b", "text": "Segue e devolve algo incompleto."},
                {"id": "c", "text": "Esse caso não aparece no código."},
            ],
        },
        {
            "id": "6",
            "kind": "choice",
            "ask": "Onde mora a regra de negócio nesse código?",
            "cite": "",
            "options": [
                {"id": "a", "text": "Numa função que decide antes de gravar ou devolver."},
                {"id": "b", "text": "Só na mensagem que aparece para quem usa."},
                {"id": "c", "text": "Não tem regra, só imprime o que chegou."},
            ],
        },
        {
            "id": "7",
            "kind": "choice",
            "ask": "A forma da saída combina com o que a função promete?",
            "cite": "",
            "options": [
                {"id": "a", "text": "Sim. Os campos da saída estão na função."},
                {"id": "b", "text": "Não. A saída tem campo que a função não monta."},
                {"id": "c", "text": "A saída é texto solto, sem estrutura."},
            ],
        },
        {
            "id": "8",
            "kind": "choice",
            "ask": "Se a mesma entrada chegar duas vezes, o código...",
            "cite": "",
            "options": [
                {"id": "a", "text": "trata a repetição de um jeito explícito."},
                {"id": "b", "text": "grava ou devolve de novo, sem olhar o que já existe."},
                {"id": "c", "text": "eu não consigo ver isso no que está escrito."},
            ],
        },
    ]


def _defense_questions(meta: dict, files: list) -> tuple[list, int]:
    code = "\n\n".join(
        f"### {item.get('name')}\n{str(item.get('code') or '')[:6000]}"
        for item in files
        if isinstance(item, dict)
    )
    prompt = (
        "Você é o avaliador. Antes de perguntar, entenda o sistema neste código: "
        "o que entra, qual função decide, qual variável carrega a regra e o que sai. "
        f"A prova é de {meta.get('label') or meta.get('area') or 'uma trilha'}. "
        "Faça 8 perguntas de defesa, em português, só sobre o que está escrito. "
        "Cada pergunta cita função, variável ou arquivo que existe no código. Não invente nome. "
        "Não pergunte o que a pessoa 'acha em geral'. Pergunte por que o código faz isso, o que quebra se mudar, e qual caminho a entrada percorre. "
        "4 kind text: a pessoa escreve o raciocínio (fluxo, nome, caso vazio ou repetido, o que quebra se tirar uma parte). "
        "4 kind choice: 3 alternativas sobre o que ESTE código faz. Uma descreve o que o código faz. As outras duas são erros plausíveis de quem não leu. "
        "cite é uma linha curta copiada do código, a que a pergunta olha. "
        'Devolva JSON {"questions":[{"id":"1","kind":"text","ask":"...","cite":"linha","options":[]},'
        '{"id":"5","kind":"choice","ask":"...","cite":"linha","options":[{"id":"a","text":"..."},{"id":"b","text":"..."},{"id":"c","text":"..."}]}]}.'
        f"\n\nCódigo:\n{code}"
    )
    try:
        data, tokens = gemini(prompt, attempts=1)
    except RuntimeError:
        return _defense_fallback(files), 0
    questions = []
    for index, item in enumerate((data.get("questions") or [])[:DEFENSE_COUNT]):
        if not isinstance(item, dict) or not item.get("ask"):
            continue
        kind = "choice" if item.get("kind") == "choice" else "text"
        options = []
        if kind == "choice":
            for option in (item.get("options") or [])[:3]:
                if isinstance(option, dict) and option.get("text"):
                    options.append({"id": str(option.get("id") or len(options) + 1), "text": str(option["text"])})
            if len(options) < 3:
                kind = "text"
                options = []
        questions.append(
            {
                "id": str(index + 1),
                "kind": kind,
                "ask": str(item["ask"]),
                "cite": str(item.get("cite") or ""),
                "options": options,
            }
        )
    texts = [item for item in questions if item["kind"] == "text"]
    choices = [item for item in questions if item["kind"] == "choice"]
    if len(texts) < 4 or len(choices) < 4:
        return _defense_fallback(files), tokens
    ordered = texts[:4] + choices[:4]
    for index, item in enumerate(ordered, start=1):
        item["id"] = str(index)
    return ordered, tokens


def run_project_save(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    if quiz_id + ":fixes" not in sessions:
        return {"error": "Termine o debug antes de entregar o mini projeto"}
    files = [item for item in (body.get("files") or []) if isinstance(item, dict) and str(item.get("code") or "").strip()]
    if not files and str(body.get("code") or "").strip():
        files = [{"name": "main.py", "code": body.get("code")}]
    if not files:
        return {"error": "A montagem está vazia."}
    brief = sessions.get(quiz_id + ":project-brief") or {}
    meta = sessions.get(quiz_id + ":meta") or {}
    area = str(meta.get("area") or "")
    if not body.get("final"):
        if not brief.get("change"):
            brief["change"] = _plan_change(area, brief.get("pieces") or [])
        brief["files"] = files
        sessions[quiz_id + ":project-brief"] = brief
        sessions[quiz_id + ":project"] = {"files": files, "title": brief.get("title"), "stage": "3.1"}
        save_sessions(sessions)
        sync_attempt(sessions, quiz_id, str(body.get("userId") or ""))
        return {"saved": True, "change": brief["change"]}
    questions = brief.get("defense")
    spent = 0
    if not isinstance(questions, list) or len(questions) < DEFENSE_COUNT:
        questions, spent = _defense_questions(meta, files)
        brief["defense"] = questions
        brief["tokens"] = int(brief.get("tokens") or 0) + spent
        sessions[quiz_id + ":project-brief"] = brief
    delivery = {"files": files, "title": brief.get("title"), "change": brief.get("change"), "chat": brief.get("chat") or []}
    sessions[quiz_id + ":project"] = delivery
    save_sessions(sessions)
    sync_attempt(sessions, quiz_id, str(body.get("userId") or ""))
    return {"saved": True, "defense": questions, "tokens": brief.get("tokens"), "tokenLimit": HELPER_TOKEN_LIMIT}


def run_defense(body: dict) -> dict:
    quiz_id = str(body.get("quizId") or "")
    sessions = load_sessions()
    picks = body.get("picks") or []
    brief = sessions.get(quiz_id + ":project-brief") or {}
    expected = len(brief.get("defense") or []) or DEFENSE_COUNT
    if len(picks) < expected or any(not str(item.get("option") or item.get("text") or "").strip() for item in picks):
        return {"error": "Responda todas as perguntas"}
    if quiz_id and quiz_id + ":project" not in sessions:
        brief = sessions.get(quiz_id + ":project-brief") or {}
        sessions[quiz_id + ":project"] = {
            "files": brief.get("files") or [],
            "title": brief.get("title"),
            "change": brief.get("change"),
        }
        save_sessions(sessions)
    if quiz_id:
        sync_attempt(sessions, quiz_id, str(body.get("userId") or ""))
        save_defense(quiz_id, picks)
        drop_attempt(quiz_id)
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
            "fixes": sessions.get(quiz_id + ":fixes") or [],
            "project": sessions.get(quiz_id + ":project") or {},
            "defense": picks,
        },
    )
    return {"saved": True}


@app.post("/quiz/grade")
def grade(body: GradeIn):
    return run_grade(body.model_dump())

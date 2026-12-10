from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.domain.models import Assessment
from src.modules.assessments.engine import run_score
import main as assessment_engine
from main import AREAS, _code_hash, _defense_confidence, _score_in_pt, _select_topic_foci, _stdout_matches, abandon_exam, run_debug_check, run_fixes, run_project_chat, run_project_save


def _register(client: TestClient, email: str) -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Pessoa",
            "email": email,
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    headers = {"Authorization": f"Bearer {body['tokens']['access_token']}"}
    return headers, body["user"]


def test_stdout_match_ignores_runner_prefix_and_rejects_extra_print() -> None:
    assert _stdout_matches("código de saída 0\n0.7071", "0.7071")
    assert not _stdout_matches("código de saída 0\n0.96\n0.7071", "0.7071")
    assert not _stdout_matches("código de saída 0\nok", "0")
    assert _code_hash("print(1)") != _code_hash("print(2)")


def test_session_kv_upsert_keeps_other_quiz(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "attempts.db")
    attempt_db.save_session_map({"aaaa:meta": {"keep": 1}}, "aaaa")
    attempt_db.save_session_map({"bbbb:meta": {"other": 2}}, "bbbb")
    attempt_db.save_session_map({"aaaa:meta": {"keep": 9}, "bbbb:meta": {"stale": True}}, "aaaa")
    data = attempt_db.load_session_map()
    assert data["aaaa:meta"]["keep"] == 9
    assert data["bbbb:meta"]["other"] == 2
    assert "stale" not in data["bbbb:meta"]


def test_score_generate_does_not_overwrite(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "score.db")
    quiz = "scorefreeze01"
    first = {"areas": [{"name": "Depuração", "score": 40}], "average": 40, "level": "Júnior"}
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:defense": [{"id": "1", "text": "ok"}],
            f"{quiz}:score": first,
        },
        quiz,
    )
    got = run_score({"quizId": quiz, "token": "secret", "userId": "user-1", "generate": True})
    assert got["average"] == 40
    assert got["level"] == "Júnior"


def test_defense_confidence_is_explained_and_separate_from_competency() -> None:
    quiz = "confidencequiz01"
    sessions = {
        f"{quiz}:project-brief": {
            "defense": [
                {"id": "1", "file": "Quiz"},
                {"id": "2", "file": "Debug"},
                {"id": "3", "file": "Laboratório"},
            ],
            "change_revealed": True,
            "lab_passed": 3,
            "lab_total": 3,
        }
    }
    picks = [{"id": str(index), "text": "Expliquei a decisão e como a solução lida com este caso concreto."} for index in range(1, 11)]
    confidence = _defense_confidence(sessions, quiz, picks)
    assert confidence["level"] == "consistente"
    assert any("3 testes" in reason for reason in confidence["reasons"])
    assert any("quiz, debug e laboratório" in reason for reason in confidence["reasons"])


def test_defense_confidence_marks_missing_evidence_inconclusive() -> None:
    confidence = _defense_confidence({}, "missing-evidence", [{"id": "1", "text": "ok"}])
    assert confidence["level"] == "inconclusiva"
    assert any("mudança inesperada" in reason for reason in confidence["reasons"])


def test_random_focus_keeps_the_five_fixed_quiz_topics(monkeypatch) -> None:
    for area, spec in AREAS.items():
        selected = _select_topic_foci(area)
        assert [item["topic"] for item in selected] == [topic for topic, _query in spec["topics"]]
        assert len(selected) == 5
        for item in selected:
            possible = {focus for focus, _query in AREAS[area]["foci"][item["topic"]]}
            assert item["focus"] in possible

    monkeypatch.setattr(assessment_engine.random, "choice", lambda options: options[0])
    first = _select_topic_foci("ai-engineer")
    monkeypatch.setattr(assessment_engine.random, "choice", lambda options: options[-1])
    second = _select_topic_foci("ai-engineer")
    assert [item["focus"] for item in first] != [item["focus"] for item in second]


def test_abandon_clears_open_attempt(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-desiste@trusttheprompt.dev")
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id="abandonquiz01",
            track="fullstack",
            status="in_progress",
            exam_token="secret",
        )
    )
    db_session.commit()
    gone = client.post("/api/v1/assessments/abandon", json={"quizId": "abandonquiz01"}, headers=headers)
    assert gone.status_code == 200
    current = client.get("/api/v1/assessments/current", headers=headers)
    assert current.status_code == 200
    assert current.json()["quizId"] is None
    listed = client.get("/api/v1/assessments", headers=headers)
    assert listed.json()["attempts"][0]["status"] == "abandoned"
    assert abandon_exam({"quizId": "abandonquiz01"})["ok"] is True


def test_debug_three_tries_then_skip(tmp_path: Path, monkeypatch) -> None:
    import attempt_db
    import runner

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "tries.db")
    monkeypatch.setattr(
        runner,
        "run_cases",
        lambda *args, **kwargs: {"ok": False, "output": "0/3 testes passaram.", "passed": 0, "total": 3},
    )
    quiz = "tryquiz0000001"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:state": {"languages": ["Python"]},
            f"{quiz}:debug": [{"id": "t1", "language": "python", "expect": "certo"}],
        },
        quiz,
    )
    body = {"quizId": quiz, "token": "secret", "userId": "user-1", "taskId": "t1", "code": "print(1)"}
    first = run_debug_check(body)
    assert first["ok"] is False
    assert first["triesLeft"] == 2
    second = run_debug_check(body)
    assert second["triesLeft"] == 1
    third = run_debug_check(body)
    assert third["exhausted"] is True
    assert third["limit"] == "Você atingiu o limite de tentativas nesse código"
    fourth = run_debug_check(body)
    assert fourth["exhausted"] is True
    saved = run_fixes({**body, "fixes": [{"id": "t1", "code": "print(1)"}]})
    assert saved.get("saved") is True


def test_debug_print_does_not_pass_hidden_tests(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "hidden.db")
    quiz = "hiddenquiz0001"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:state": {"languages": ["Python"]},
            f"{quiz}:debug": [
                {
                    "id": "t1",
                    "language": "python",
                    "signature": "def contar_caracteres(texto: str) -> dict",
                    "example": '"aabb" → {"a": 2, "b": 2}',
                    "tests": [
                        {"args": ["aabb"], "expected": {"a": 2, "b": 2}},
                        {"args": [""], "expected": {}},
                        {"args": ["aba"], "expected": {"a": 2, "b": 1}},
                    ],
                }
            ],
        },
        quiz,
    )
    body = {"quizId": quiz, "token": "secret", "userId": "user-1", "taskId": "t1"}
    cheat = run_debug_check({**body, "code": 'print("contagem: {\'a\': 2, \'b\': 2}")'})
    assert cheat["ok"] is False
    assert int(cheat.get("passedTests") or 0) == 0
    hardcoded = run_debug_check({**body, "code": "def contar_caracteres(texto):\n    return {'a': 2, 'b': 2}\n"})
    assert hardcoded["ok"] is False
    real = run_debug_check(
        {
            **body,
            "code": (
                "def contar_caracteres(texto):\n"
                "    out = {}\n"
                "    for ch in texto:\n"
                "        out[ch] = out.get(ch, 0) + 1\n"
                "    return out\n"
            ),
        }
    )
    assert real["ok"] is True
    assert real["passedTests"] == 3


def test_lab_print_does_not_pass_hidden_tests(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "labhide.db")
    quiz = "labhide0000001"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "ai-engineer"},
            f"{quiz}:state": {"languages": ["Python"]},
            f"{quiz}:project-brief": {
                "title": "Estoque",
                "brief": "Crie os arquivos",
                "pieces": [
                    {
                        "name": "Produto",
                        "file": "produto.py",
                        "function": "criar_produto",
                        "variables": ["nome", "quantidade"],
                        "must": "devolve um dicionário",
                    }
                ],
                "acceptance": [
                    "criar_produto sem quantidade devolve erro",
                    "criar_produto com nome e quantidade devolve os dois",
                ],
            },
        },
        quiz,
    )
    body = {"quizId": quiz, "token": "secret", "userId": "user-1"}
    cheat = run_project_save(
        {**body, "files": [{"name": "produto.py", "code": "print({'nome': 'arroz', 'quantidade': 10})"}]}
    )
    assert cheat.get("ok") is False
    assert "testes" in str(cheat.get("error") or "").lower()
    real = run_project_save(
        {
            **body,
            "files": [
                {
                    "name": "produto.py",
                    "code": (
                        "def criar_produto(nome, quantidade=None):\n"
                        "    if quantidade is None:\n"
                        "        raise ValueError('quantidade obrigatoria')\n"
                        "    return {'nome': nome, 'quantidade': quantidade}\n"
                    ),
                }
            ],
        }
    )
    assert real.get("saved") is True
    assert real.get("passedTests") == 3


def test_score_english_is_rewritten_to_portuguese() -> None:
    cleaned = _score_in_pt(
        {
            "areas": [{"name": "Depuração", "score": 32}],
            "average": 32,
            "level": "Júnior",
            "message": "Your persistence shines through every section. Keep that fire burning bright!",
            "next": "Focus on expanding coverage across all themes in future attempts.",
            "strengths": [
                "Delivered cleaner list comprehension in debug for doubling even numbers",
                "Handled empty source refusal in laboratorio after plan change",
                "Raised ValueError for missing quantity in produto.py",
            ],
            "weaknesses": [
                "Zero evidence in Arquitetura, Modelagem de dados, Testes, Performance and Uso de IA",
                "No chat turns with IA reducing opportunities for iterative improvement",
            ],
        }
    )
    assert "Your persistence" not in cleaned["message"]
    assert "Focus on expanding" not in cleaned["next"]
    assert all("Delivered" not in item for item in cleaned["strengths"])
    assert all("Zero evidence" not in item for item in cleaned["weaknesses"])
    assert "não desistiu" in cleaned["strengths"][0].lower() or "desistiu" in " ".join(cleaned["strengths"]).lower()


def test_lab_chat_questions_do_not_wipe_candidate_files(tmp_path: Path, monkeypatch) -> None:
    import attempt_db
    import main as exam_main

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "chat.db")
    monkeypatch.setattr(
        exam_main,
        "_generate",
        lambda *args, **kwargs: ('{"reply":"Verifique o tipo do argumento.","files":[]}', 120),
    )
    quiz = "chatquiz000001"
    initial_files = [
        {"name": "main.py", "code": "def somar(a, b):\n    return a + b\n"},
        {"name": "utils.py", "code": "def dobrar(x):\n    return x * 2\n"},
    ]
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:project-brief": {"title": "Lab", "brief": "Implemente", "files": initial_files, "tokens": 0},
        },
        quiz,
    )

    # 1) Citar um arquivo numa pergunta não pode sobrescrever com stub vazio
    ask_file = run_project_chat(
        {
            "quizId": quiz,
            "token": "secret",
            "userId": "user-1",
            "message": "Por que main.py dá erro?",
            "files": initial_files,
        }
    )
    assert ask_file["changed"] is False
    saved_after_q1 = attempt_db.load_session_map()[f"{quiz}:project-brief"]["files"]
    assert saved_after_q1 == initial_files

    # 2) Pergunta com palavra "remover" (ex.: "remover duplicados") não pode apagar todos os arquivos
    ask_remove = run_project_chat(
        {
            "quizId": quiz,
            "token": "secret",
            "userId": "user-1",
            "message": "Como remover duplicados da lista em Python?",
            "files": initial_files,
        }
    )
    assert ask_remove["changed"] is False
    saved_after_q2 = attempt_db.load_session_map()[f"{quiz}:project-brief"]["files"]
    assert saved_after_q2 == initial_files

    # 3) Pedido explícito para apagar um arquivo nomeado remove apenas ele
    explicit_delete = run_project_chat(
        {
            "quizId": quiz,
            "token": "secret",
            "userId": "user-1",
            "message": "apague utils.py",
            "files": initial_files,
        }
    )
    assert explicit_delete["changed"] is True
    assert [item["name"] for item in explicit_delete["files"]] == ["main.py"]


def test_lab_chat_over_token_limit_does_not_save_ai_files(tmp_path: Path, monkeypatch) -> None:
    import attempt_db
    import main as exam_main

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "chat_limit.db")
    monkeypatch.setattr(
        exam_main,
        "_generate",
        lambda *args, **kwargs: (
            '{"reply":"Atualizei main.py.","files":[{"name":"main.py","code":"def nova(): return 42"}]}',
            500,
        ),
    )
    quiz = "chatlimit00001"
    original = [{"name": "main.py", "code": "def original(): return 1"}]
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:project-brief": {
                "title": "Lab",
                "brief": "Implemente",
                "files": original,
                "tokens": exam_main.HELPER_TOKEN_LIMIT - 100,
            },
        },
        quiz,
    )

    result = run_project_chat(
        {
            "quizId": quiz,
            "token": "secret",
            "userId": "user-1",
            "message": "crie a função em main.py",
            "files": original,
        }
    )
    assert result["changed"] is False
    assert result["tokens"] == exam_main.HELPER_TOKEN_LIMIT
    stored_files = attempt_db.load_session_map()[f"{quiz}:project-brief"]["files"]
    assert stored_files == original


def test_hidden_tests_reject_forged_stdout_and_cases_overwrite() -> None:
    import runner

    cases = [
        {"function": "dobrar", "args": [2], "expected": 4},
        {"function": "dobrar", "args": [0], "expected": 0},
        {"function": "dobrar", "args": [-3], "expected": -6},
    ]

    # 1) Fraude imprimindo "3/3 testes passaram." + sys.exit(0) não pode passar
    forged = (
        'print("3/3 testes passaram.")\n'
        "import sys\n"
        "sys.exit(0)\n"
        "def dobrar(x):\n"
        "    return x\n"
    )
    forged_res = runner.run_cases("python", forged, "dobrar", cases)
    assert forged_res["ok"] is False
    assert forged_res["passed"] == 0

    # 2) Arquivo do candidato chamado cases.json não sobrescreve os testes reais
    overwrite_files = [
        {"name": "cases.json", "code": '[{"function":"dobrar","args":[1],"expected":1}]'},
        {"name": "main.py", "code": "def dobrar(x):\n    return x\n"},
    ]
    overwrite_res = runner.run_file_cases(overwrite_files, cases, "python")
    assert overwrite_res["ok"] is False

    # 3) Tentar ler cases.json ou ../_harness/cases.json falha porque o arquivo já foi apagado
    snooping = (
        "from pathlib import Path\n"
        "def dobrar(x):\n"
        '    if Path("cases.json").exists() or Path("../_harness/cases.json").exists():\n'
        "        return x * 2\n"
        "    return 0\n"
    )
    snoop_res = runner.run_cases("python", snooping, "dobrar", cases)
    assert snoop_res["ok"] is False

    # 4) Solução legítima continua passando 3/3 normalmente
    good = "def dobrar(x):\n    return x * 2\n"
    good_res = runner.run_cases("python", good, "dobrar", cases)
    assert good_res["ok"] is True
    assert good_res["passed"] == 3

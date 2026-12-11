from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.domain.models import Assessment
from src.modules.assessments.engine import run_score
import main as assessment_engine
from main import (
    AREAS,
    DEBUG_CHALLENGE_COUNT,
    QUIZ_QUESTION_COUNT,
    QUIZ_QUESTIONS_PER_TOPIC,
    _apply_debug_fix,
    _code_hash,
    _debug_payload,
    _debug_schema_for_count,
    _defense_confidence,
    _harden_debug_starter,
    _lab_phase_state,
    _normalize_debug_edge_cases,
    _normalize_debug_examples,
    _parse_debug_tasks,
    _project_view,
    _score_in_pt,
    _build_justificativa_notas,
    _select_topic_foci,
    _quiz_review_payload,
    _starter_passed,
    _stdout_matches,
    abandon_exam,
    run_generation,
    run_prefetch,
    schedule_stage_pipeline,
    DEFENSE_SOURCE_COUNTS,
    DEFENSE_COUNT,
    run_debug_check,
    run_defense,
    run_draft,
    run_fixes,
    run_project,
    run_project_chat,
    run_project_save,
)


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
            *[{"id": str(index), "file": "Defesa"} for index in range(4, 9)],
            ],
            "change_revealed": True,
            "lab_passed": 3,
            "lab_total": 3,
        }
    }
    picks = [{"id": str(index), "text": "Expliquei a decisão e como a solução lida com este caso concreto."} for index in range(1, DEFENSE_COUNT + 1)]
    confidence = _defense_confidence(sessions, quiz, picks)
    assert confidence["level"] == "consistente"
    assert any("3 testes" in reason for reason in confidence["reasons"])
    assert any("quiz, debug e laboratório" in reason for reason in confidence["reasons"])


def test_defense_confidence_marks_missing_evidence_inconclusive() -> None:
    confidence = _defense_confidence({}, "missing-evidence", [{"id": "1", "text": "ok"}])
    assert confidence["level"] == "inconclusiva"
    assert any("mudança inesperada" in reason for reason in confidence["reasons"])


def test_defense_finishes_after_eight_answers_and_rejects_a_ninth(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "defense-eight.db")
    monkeypatch.setattr(assessment_engine, "save_defense", lambda *_args, **_kwargs: None)
    quiz = "defenseeight001"
    questions = [{"id": str(index), "kind": "text", "ask": f"Pergunta {index}"} for index in range(1, DEFENSE_COUNT + 1)]
    old_answers = [
        {"id": str(index), "text": f"Resposta detalhada para a pergunta {index}."}
        for index in range(1, DEFENSE_COUNT + 1)
    ] + [
        {"id": "f1", "text": "Resposta antiga ao follow-up um."},
        {"id": "f2", "text": "Resposta antiga ao follow-up dois."},
    ]
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:project-brief": {
                "defense": questions,
                "defense_followups": [{"id": "f1"}, {"id": "f2"}],
                "defense_picks": old_answers,
            },
        },
        quiz,
    )

    finished = run_defense({"quizId": quiz, "token": "secret", "userId": "user-1", "stage": "base", "picks": old_answers})
    assert finished == {"saved": True}
    saved = attempt_db.load_session_map()[f"{quiz}:defense"]
    assert len(saved) == DEFENSE_COUNT
    assert all(not item["id"].startswith("f") for item in saved)

    extra = run_defense({
        "quizId": quiz,
        "token": "secret",
        "userId": "user-1",
        "stage": "complete",
        "picks": old_answers[:DEFENSE_COUNT] + [{"id": str(DEFENSE_COUNT + 1), "text": "Resposta extra"}],
    })
    assert f"somente as {DEFENSE_COUNT} perguntas" in extra["error"]


def test_legacy_defense_view_hides_followups_and_extra_answers() -> None:
    brief = {
        "defense": [{"id": str(index), "ask": f"Pergunta {index}"} for index in range(1, DEFENSE_COUNT + 1)],
        "defense_followups": [{"id": "f1", "ask": "antiga 1"}, {"id": "f2", "ask": "antiga 2"}],
        "defense_picks": [
            *[{"id": str(index), "text": "Resposta"} for index in range(1, DEFENSE_COUNT + 1)],
            {"id": "f1", "text": "Extra"},
        ],
    }
    view = _project_view(brief, {})
    assert len(view["defense"]) == DEFENSE_COUNT
    assert len(view["defensePicks"]) == DEFENSE_COUNT


def _generated_defense_batch() -> tuple[list[dict], list[dict], str, str]:
    quiz_questions = [
        {"id": "q1", "question": "Como a fila controla o processamento?", "choices": ["serial", "paralelo"], "correct": 0},
        {"id": "q2", "question": "Quando a transação deve ser repetida?", "choices": ["no timeout", "sempre"], "correct": 0},
    ]
    debug_snippet = "def depurar_item(item):\n    return item"
    lab_snippet = "def montar_pedido(item):\n    return item"
    sources = ["Quiz", "Quiz", "Debug", "Debug", "Laboratório", "Laboratório"]
    questions = []
    for index, source in enumerate(sources):
        if source == "Quiz":
            prompt = quiz_questions[index]["question"]
            snippet = ""
            ask = f"Na questão {index + 1}, por que você escolheu essa alternativa?"
        elif source == "Debug":
            prompt = ""
            snippet = debug_snippet
            ask = f"Por que depurar_item mantém esta condição na posição {index}?"
        else:
            prompt = ""
            snippet = lab_snippet
            ask = f"Como montar_pedido reagiria a esta entrada na posição {index}?"
        questions.append({
            "id": str(index + 1), "source": source, "kind": assessment_engine.DEFENSE_KINDS[index % 4],
            "prompt": prompt, "marked": "alternativa escolhida", "snippet": snippet,
            "ask": ask, "expect": "Explica uma consequência concreta da decisão.",
        })
    dossier = "\n".join([*(item["question"] for item in quiz_questions), debug_snippet, lab_snippet])
    return questions, quiz_questions, dossier, debug_snippet


def test_defense_validation_checks_literal_snippets_source_counts_and_kind_diversity() -> None:
    questions, quiz_questions, dossier, _debug_snippet = _generated_defense_batch()
    assert assessment_engine._validate_defense(questions, dossier, quiz_questions) == {}

    invented = [dict(item) for item in questions]
    invented[2]["snippet"] = "def invented_code(): return True"
    assert "snippet não existe literalmente" in ";".join(assessment_engine._validate_defense(invented, dossier, quiz_questions)[2])

    wrong_distribution = [dict(item) for item in questions]
    wrong_distribution[1]["source"] = "Debug"
    assert 1 in assessment_engine._validate_defense(wrong_distribution, dossier, quiz_questions)

    too_few_kinds = [dict(item) for item in questions]
    for index, item in enumerate(too_few_kinds):
        item["kind"] = assessment_engine.DEFENSE_KINDS[index % 2]
    assert any("três tipos" in ";".join(errors) for errors in assessment_engine._validate_defense(too_few_kinds, dossier, quiz_questions).values())


def test_defense_regenerates_only_invalid_slot_and_keeps_rubric_private(monkeypatch) -> None:
    quiz = "defenseprompt01"
    generated, quiz_questions, _dossier, debug_snippet = _generated_defense_batch()
    generated[2]["snippet"] = "def trecho_inventado(): return False"
    sessions = {
        f"{quiz}:meta": {"label": "Backend", "area": "backend"},
        f"{quiz}:state": {"answers": [{"id": item["id"], "choice": "0"} for item in quiz_questions]},
        quiz: quiz_questions,
        f"{quiz}:debug": [{"id": f"d{i}", "code": debug_snippet, "ask": "depurar item"} for i in range(3)],
        f"{quiz}:fixes": [],
        f"{quiz}:project-brief": {
            "brief": "Crie pedidos com validação.", "pieces": [], "acceptance": [],
            "change_revealed": True, "change": "Rejeite itens vazios.",
            "files": [{"name": "pedido.py", "code": "def montar_pedido(item):\n    return item"}],
        },
    }
    repaired = dict(generated[2], snippet=debug_snippet, ask="Por que depurar_item mantém esta condição após o retorno?")
    prompts = []
    responses = iter([{"questions": generated}, {"questions": [repaired]}])
    monkeypatch.setattr(assessment_engine, "_defense_dossier", lambda *_args, **_kwargs: _dossier)
    monkeypatch.setattr(assessment_engine, "_used_prompts", lambda *_args, **_kwargs: "(sem perguntas anteriores)")
    monkeypatch.setattr(assessment_engine, "ask_json", lambda prompt, **_kwargs: prompts.append(prompt) or (next(responses), 25))

    questions, tokens = assessment_engine._defense_questions(sessions, quiz, sessions[f"{quiz}:meta"], sessions[f"{quiz}:project-brief"]["files"])
    assert len(questions) == assessment_engine.DEFENSE_COUNT
    assert tokens == 50
    assert len(prompts) == 2
    assert prompts[0].startswith(assessment_engine._DEFENSE_STATIC)
    assert "Slots a gerar" in prompts[1]
    assert "3. source obrigatório: Debug" in prompts[1]
    assert [item["source"] for item in questions] == assessment_engine._defense_slots()
    assert all(item.get("kind") in assessment_engine.DEFENSE_KINDS and item.get("expect") for item in questions)

    view = _project_view({"defense": questions}, sessions[f"{quiz}:meta"])
    assert all("expect" not in item and item["kind"] == "text" for item in view["defense"])


def test_defense_fallback_keeps_six_questions_when_generation_fails(monkeypatch) -> None:
    quiz = "defensefallback1"
    _generated, quiz_questions, dossier, debug_snippet = _generated_defense_batch()
    files = [{"name": "pedido.py", "code": "def montar_pedido(item):\n    return item"}]
    sessions = {
        quiz: quiz_questions,
        f"{quiz}:state": {"answers": [{"id": item["id"], "choice": "0"} for item in quiz_questions]},
        f"{quiz}:debug": [{"id": f"d{i}", "code": debug_snippet} for i in range(3)],
        f"{quiz}:fixes": [],
        f"{quiz}:project-brief": {"brief": "Crie pedidos.", "change": "Valide entradas.", "change_revealed": True, "files": files},
    }
    monkeypatch.setattr(assessment_engine, "_defense_dossier", lambda *_args, **_kwargs: dossier)
    monkeypatch.setattr(assessment_engine, "_used_prompts", lambda *_args, **_kwargs: "")

    def fail_generation(*_args, **_kwargs):
        raise RuntimeError("provedor indisponível")

    monkeypatch.setattr(assessment_engine, "ask_json", fail_generation)
    questions, _tokens = assessment_engine._defense_questions(sessions, quiz, {"label": "Backend"}, files)
    assert len(questions) == DEFENSE_COUNT
    assert [item["source"] for item in questions] == assessment_engine._defense_slots()
    assert len({item["kind"] for item in questions}) >= 3
    assert all(item["expect"] and item["ask"] for item in questions)
    assert all(item["snippet"] in dossier for item in questions if item["source"] != "Quiz")


def test_score_prompt_uses_defense_kind_and_expect_as_internal_rubric(monkeypatch) -> None:
    quiz = "defenseeval001"
    sessions = {
        f"{quiz}:meta": {"label": "Backend"},
        f"{quiz}:project-brief": {
            "defense": [{"id": str(index), "source": "Debug", "file": "Debug", "kind": "decisao", "expect": "Justifica a condição pelo contrato."} for index in range(1, DEFENSE_COUNT + 1)],
        },
        f"{quiz}:defense": [{"id": "1", "text": "A condição protege o contrato de entrada."}],
    }
    prompts = []
    monkeypatch.setattr(assessment_engine, "ask_json", lambda prompt, **_kwargs: prompts.append(prompt) or ({"areas": []}, 0))
    assessment_engine._evaluate(sessions, quiz, sessions[f"{quiz}:defense"], [])
    assert "kind=decisao" in prompts[0]
    assert "rubrica=Justifica a condição pelo contrato." in prompts[0]
    assert "stage_reviews" in prompts[0]
    assert "nota fixa da etapa debug" in prompts[0]
    assert "nota fixa da etapa lab" in prompts[0]


def test_build_justificativa_notas_snaps_debug_and_lab_scores() -> None:
    areas = [{"name": "Comunicação técnica", "score": 72}]
    payload = _build_justificativa_notas(
        {
            "stage_reviews": {
                "debug": {"score": 99, "justification": "Corrigiu dois desafios citando o teste que falhava."},
                "defesa": {"score": 55, "justification": "Respondeu à pergunta sobre o contrato sem aprofundar riscos."},
                "lab": {"score": 1, "justification": "Entregou produto.py com validação de quantidade."},
            }
        },
        debug_score=40,
        lab_score=66,
        areas=areas,
        debug_empty=False,
        lab_empty=False,
        defesa_empty=False,
        debug_passed=1,
        debug_total=2,
        lab_passed=2,
        lab_total=3,
    )
    assert payload["debug"]["nota"] == 40
    assert payload["lab"]["nota"] == 66
    assert payload["defesa"]["nota"] == 55
    assert "dois desafios" in payload["debug"]["justificativa"]


def test_build_justificativa_notas_fallback_defesa_and_empty_stage() -> None:
    payload = _build_justificativa_notas(
        {},
        debug_score=0,
        lab_score=0,
        areas=[{"name": "Comunicação técnica", "score": 61}],
        debug_empty=True,
        lab_empty=True,
        defesa_empty=True,
        debug_passed=0,
        debug_total=2,
        lab_passed=0,
        lab_total=3,
    )
    assert payload["defesa"]["nota"] == 61
    assert payload["lab"]["justificativa"] == "Não há evidência suficiente no dossiê para avaliar esta etapa."
    assert all(
        block["justificativa"] == "Não há evidência suficiente no dossiê para avaliar esta etapa."
        for block in payload.values()
    )


def test_evaluate_includes_justificativa_notas(monkeypatch) -> None:
    quiz = "justscore001"
    sessions = {
        f"{quiz}:meta": {"label": "Backend"},
        f"{quiz}:state": {"correct": 5, "total": 10, "languages": ["Python"]},
        f"{quiz}:debug": [{"id": "t1"}, {"id": "t2"}],
        f"{quiz}:debug-passed": ["t1"],
        f"{quiz}:fixes": [{"id": "t1", "code": "def x(): return 1"}],
        f"{quiz}:project-brief": {
            "files": [{"name": "app.py", "code": "def run():\n    return 1\n"}],
            "lab_passed": 2,
            "lab_total": 3,
            "defense": [{"id": str(index), "source": "Debug", "file": "Debug", "kind": "decisao", "expect": "Rubrica."} for index in range(1, DEFENSE_COUNT + 1)],
        },
        f"{quiz}:defense": [{"id": "1", "text": "A condição protege o contrato porque valida o tipo antes de usar o valor."}],
    }
    monkeypatch.setattr(
        assessment_engine,
        "ask_json",
        lambda prompt, **_kwargs: (
            {
                "areas": [{"name": "Comunicação técnica", "score": 70}],
                "strengths": ["Você concluiu a prova inteira."],
                "weaknesses": ["Faltou profundidade na defesa sobre trade-offs."],
                "next": "Refaça um fluxo pequeno de ponta a ponta.",
                "message": "Você chegou ao fim com presença.",
                "stage_reviews": {
                    "debug": {"score": 80, "justification": "Passou em um dos dois desafios depois de ajustar a condição do laço."},
                    "defesa": {"score": 68, "justification": "Explicou a validação do contrato, mas não respondeu bem a um contraexemplo."},
                    "lab": {"score": 90, "justification": "Dois de três testes passaram; faltou tratar entrada vazia no arquivo principal."},
                },
            },
            0,
        ),
    )
    result = assessment_engine._evaluate(sessions, quiz, sessions[f"{quiz}:defense"], [])
    assert result["justificativa_notas"]["debug"]["nota"] == 50
    assert result["justificativa_notas"]["lab"]["nota"] == 67
    assert result["justificativa_notas"]["defesa"]["nota"] == 68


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


def test_quiz_rejects_choice_text_inside_question_and_repairs_only_that_slot(monkeypatch) -> None:
    area = "ai-engineer"
    topic_plan = AREAS[area]["topics"]
    choices = [
        "O cache reutiliza o prefixo estável da solicitação e reduz o custo de entrada repetido.",
        "O modelo recebe instruções do usuário antes das regras fixas do sistema.",
        "A recuperação densa substitui a validação e garante que cada resposta esteja correta.",
        "O sistema publica todas as chaves privadas para melhorar a observabilidade do serviço.",
    ]
    initial = []
    for topic_index, (topic, _query) in enumerate(topic_plan):
        for offset in range(QUIZ_QUESTIONS_PER_TOPIC):
            position = topic_index * QUIZ_QUESTIONS_PER_TOPIC + offset
            question = f"Um sistema de IA processa o caso {position} e precisa manter seu contrato. Qual comportamento é esperado?"
            if position == 0:
                question += " " + choices[1]
            initial.append({
                "id": str(position + 1), "characteristic": topic, "question": question,
                "choices": choices, "correct": 0,
            })

    repaired_item = {
        "id": "1", "characteristic": topic_plan[0][0],
        "question": "Um serviço recebe um prefixo de instruções fixas e contexto variável. O que deve permanecer estável para reutilizar o cache?",
        "choices": choices, "correct": 0,
    }
    calls = []
    responses = iter([({"questions": initial}, 100), ({"questions": [repaired_item]}, 12)])
    monkeypatch.setattr(assessment_engine, "_rate_ok", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(assessment_engine, "_select_topic_foci", lambda _area: [
        {"topic": topic, "focus": "fundamentos", "query": query} for topic, query in topic_plan
    ])
    monkeypatch.setattr(assessment_engine, "_retrieve_topics", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(assessment_engine, "_used_prompts", lambda *_args, **_kwargs: "")
    monkeypatch.setattr(assessment_engine, "ask_json", lambda prompt, **_kwargs: calls.append(prompt) or next(responses))
    monkeypatch.setattr(assessment_engine, "load_sessions", lambda: {})
    monkeypatch.setattr(assessment_engine, "save_sessions", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(assessment_engine, "_issue_token", lambda: "quiz-token")
    import items_ensure

    monkeypatch.setattr(items_ensure, "USE_QUIZ_STREAMING", False)

    result = assessment_engine.run_quiz({"area": area, "languages": ["Python"], "userId": "quiz-test"})

    assert "error" not in result
    assert len(result["questions"]) == QUIZ_QUESTION_COUNT
    assert choices[1] not in result["questions"][0]["question"]
    assert len(calls) == 2
    assert "Regere somente as perguntas listadas" in calls[1]
    assert '"slot": 1' in calls[1]


def test_quiz_validator_flags_answer_choice_embedded_in_stem() -> None:
    topic_plan = AREAS["ai-engineer"]["topics"]
    data = []
    for topic_index, (topic, _query) in enumerate(topic_plan):
        for offset in range(QUIZ_QUESTIONS_PER_TOPIC):
            data.append({
                "id": str(len(data) + 1), "characteristic": topic,
                "question": "Um sistema recebe instruções e contexto. Qual regra de precedência deve seguir?",
                "choices": [
                    "A regra fixa do sistema prevalece quando há conflito com a mensagem do usuário.",
                    "O contexto recuperado substitui as regras permanentes e altera a ordem definida.",
                    "A resposta deve ignorar o histórico e confiar em qualquer comando apresentado.",
                    "O mecanismo encerra a geração sempre que duas frases parecem incompatíveis.",
                ],
                "correct": 0,
            })
    data[0]["question"] += " " + data[0]["choices"][0]
    validated, error = assessment_engine._validated_questions({"questions": data}, topic_plan)
    assert validated is None
    assert "repete uma alternativa" in error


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


def test_debug_challenge_payload_includes_only_customer_facing_context_and_cases() -> None:
    task = {
        "id": "debug-1", "topic": "listas", "language": "python", "filename": "contar.py",
        "client": {"pedido_do_cliente": "A equipe quer acompanhar resultados.", "contexto_do_sistema": "Usado no processamento diário."},
        "examples": [
            {"input": "[1, 2]", "output": "3", "reasoning": "1 + 2 = 3."},
            {"input": "[4, 5]", "output": "9", "reasoning": "4 + 5 = 9."},
        ],
        "edge_cases": [{"situacao": "Vazio", "input": "[]", "output": "0"}] * 3,
        "constraints": ["internal"], "symptom": "internal", "ask": "internal",
        "signature": "internal", "returns": "internal", "example": "internal", "rules": ["internal"],
        "code": "def hidden(): return 0",
    }

    payload = _debug_payload([task])["tasks"][0]

    assert set(payload) == {"id", "topic", "language", "client", "examples", "edge_cases", "code"}
    assert payload["client"] == task["client"]
    assert len(payload["examples"]) == 2
    assert len(payload["edge_cases"]) == 3


def test_debug_example_and_edge_case_normalizers_enforce_counts_and_fields() -> None:
    examples = [
        {"input": "[1]", "output": "1", "reasoning": "1 = 1"},
        {"input": "[2]", "output": "2", "reasoning": "2 = 2"},
    ]
    edges = [{"situacao": f"caso {index}", "input": "None", "output": "None"} for index in range(3)]

    assert _normalize_debug_examples(examples) == examples
    assert _normalize_debug_examples(examples[:1]) == []
    assert _normalize_debug_edge_cases(edges) == edges
    assert _normalize_debug_edge_cases(edges[:2]) == []
    assert _normalize_debug_edge_cases(edges + edges[:3]) == []
    schema = _debug_schema_for_count(1)["properties"]["tasks"]["items"]["properties"]
    assert schema["examples"]["minItems"] == schema["examples"]["maxItems"] == 2
    assert schema["edge_cases"]["minItems"] == 3 and schema["edge_cases"]["maxItems"] == 5


def test_debug_normalizers_accept_textual_reasoning_and_empty_expected_value() -> None:
    examples = [
        {"input": '""', "output": "", "reasoning": "A entrada vazia permanece vazia."},
        {"input": '"a"', "output": "a", "reasoning": "O único caractere informado é preservado."},
    ]
    edges = [
        {"situacao": "String vazia", "input": '""', "output": ""},
        {"situacao": "Nulo", "input": "None", "output": "Valor ausente"},
        {"situacao": "Tipo inesperado", "input": "[]", "output": "Entrada inválida"},
    ]

    assert _normalize_debug_examples(examples) == examples
    assert _normalize_debug_edge_cases(edges) == edges


def test_quiz_review_payload_includes_correct_alternatives() -> None:
    quiz_id = "reviewquiz01"
    sessions = {
        quiz_id: [
            {
                "id": "1",
                "characteristic": "RAG",
                "question": "Qual comportamento é esperado?",
                "choices": ["A certa", "B errada", "C errada", "D errada"],
                "correct": 0,
            },
            {
                "id": "2",
                "characteristic": "prompts",
                "question": "Outra pergunta?",
                "choices": ["X", "Y", "Z", "W"],
                "correct": 2,
            },
        ],
        f"{quiz_id}:state": {
            "answers": [{"id": "1", "choice": "0"}, {"id": "2", "choice": "1"}],
            "correct": 1,
            "total": 2,
        },
    }
    payload = _quiz_review_payload(sessions, quiz_id)
    assert payload["quizSummary"] == {"correct": 1, "total": 2}
    assert payload["quizReview"][0]["isCorrect"] is True
    assert payload["quizReview"][0]["correct"] == 0
    assert payload["quizReview"][1]["picked"] == 1
    assert payload["quizReview"][1]["correct"] == 2
    assert payload["quizReview"][1]["isCorrect"] is False


def test_harden_debug_starter_breaks_code_that_passes_all_tests() -> None:
    task = {
        "language": "python",
        "signature": "def soma(a: int, b: int) -> int:",
        "code": "def soma(a, b):\n    return a + b\n",
        "tests": [
            {"args": [1, 2], "expected": 3},
            {"args": [0, 0], "expected": 0},
            {"args": [2, 3], "expected": 5},
        ],
        "fix": {"old_line": "return a - b", "new_line": "return a + b"},
    }
    assert _starter_passed(task) == 3
    hardened = _harden_debug_starter(task)
    assert _starter_passed(hardened) <= 1
    patched = _apply_debug_fix(hardened["code"], hardened["fix"])
    assert patched is not None
    assert _starter_passed({**hardened, "code": patched}) == 3


def test_debug_schema_expects_three_challenges() -> None:
    schema = _debug_schema_for_count(DEBUG_CHALLENGE_COUNT)["properties"]["tasks"]
    assert schema["minItems"] == schema["maxItems"] == DEBUG_CHALLENGE_COUNT == 2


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
    assert "testes" in str(cheat.get("message") or "").lower()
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


def _lab_sessions(quiz: str, *, brief: dict | None = None) -> dict:
    return {
        f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "ai-engineer"},
        f"{quiz}:project-brief": {
            "title": "Estoque",
            "brief": "Implemente a função solicitada.",
            "change": "Agora rejeite entradas vazias.",
            "pieces": [{"name": "Produto", "file": "produto.py", "function": "criar_produto", "variables": ["nome"]}],
            "tests": [{"file": "produto.py", "function": "criar_produto", "args": ["arroz"], "expected": "arroz"}] * 3,
            **(brief or {}),
        },
    }


def test_lab_objective_attempts_do_not_consume_change_plan_budget(tmp_path: Path, monkeypatch) -> None:
    import attempt_db
    import runner

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "lab-phases.db")
    monkeypatch.setattr(runner, "run_file_cases", lambda *args, **kwargs: {"passed": 0, "total": 3, "output": "0/3"})
    quiz = "labphases000001"
    attempt_db.save_session_map(_lab_sessions(quiz), quiz)
    body = {"quizId": quiz, "token": "secret", "userId": "user-1", "files": [{"name": "produto.py", "code": "def criar_produto(nome): return nome"}]}

    for expected in (1, 2, 3):
        result = run_project_save(body)
        assert result["phase"] == "objective"
        assert result["phaseRunsUsed"] == expected
    transitioned = run_project_save(body)
    assert transitioned["phaseTransitioned"] is True
    assert transitioned["phase"] == "change_plan"
    assert transitioned["phaseRunsUsed"] == 0
    assert transitioned["phaseRunsRemaining"] == 4
    saved = attempt_db.load_session_map()[f"{quiz}:project-brief"]
    assert saved["lab_tries_by_phase"] == {"objective": 4, "change_plan": 0}

    first_change = run_project_save(body)
    assert first_change["phase"] == "change_plan"
    assert first_change["phaseRunsUsed"] == 1
    assert first_change["phaseRunsRemaining"] == 3


def test_lab_blocks_fifth_run_in_current_phase_on_backend(tmp_path: Path, monkeypatch) -> None:
    import attempt_db
    import runner

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "lab-block.db")
    called = []
    monkeypatch.setattr(runner, "run_file_cases", lambda *args, **kwargs: called.append(True) or {"passed": 0, "total": 3})
    quiz = "labblocked00001"
    attempt_db.save_session_map(
        _lab_sessions(quiz, brief={"change_revealed": True, "lab_tries_by_phase": {"objective": 4, "change_plan": 4}}),
        quiz,
    )
    result = run_project_save({"quizId": quiz, "token": "secret", "userId": "user-1", "files": [{"name": "produto.py", "code": "def criar_produto(nome): return nome"}]})
    assert result["blocked"] is True
    assert result["phaseRunsRemaining"] == 0
    assert result["phase"] == "change_plan"
    assert called == []


def test_lab_transition_notice_persists_until_dismissed(tmp_path: Path, monkeypatch) -> None:
    import attempt_db
    import runner

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "lab-notice.db")
    monkeypatch.setattr(runner, "run_file_cases", lambda *args, **kwargs: {"passed": 3, "total": 3, "output": "3/3"})
    quiz = "labnotice000001"
    sessions = _lab_sessions(quiz)
    sessions[quiz] = []
    attempt_db.save_session_map(sessions, quiz)
    body = {"quizId": quiz, "token": "secret", "userId": "user-1", "files": [{"name": "produto.py", "code": "def criar_produto(nome): return nome"}]}
    result = run_project_save(body)
    assert result["phaseTransitioned"] is True
    saved = attempt_db.load_session_map()
    view = _project_view(saved[f"{quiz}:project-brief"], saved[f"{quiz}:meta"])
    assert view["showPhaseNotice"] is True
    assert view["phaseRunsUsed"] == 0

    run_draft({"quizId": quiz, "token": "secret", "kind": "lab", "phaseNoticeDismissed": True})
    saved = attempt_db.load_session_map()
    view = _project_view(saved[f"{quiz}:project-brief"], saved[f"{quiz}:meta"])
    assert view["showPhaseNotice"] is False
    assert view["phaseNoticeDismissed"] is True


def test_legacy_lab_counter_is_attributed_to_objective() -> None:
    phase, counts = _lab_phase_state({"lab_tries": 3})
    assert phase == "objective"
    assert counts == {"objective": 3, "change_plan": 0}

    phase, counts = _lab_phase_state({"lab_tries": 4, "change_revealed": True})
    assert phase == "change_plan"
    assert counts == {"objective": 4, "change_plan": 0}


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


def test_lab_chat_greeting_skips_model_and_preserves_files(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "greeting.db")
    monkeypatch.setattr(assessment_engine, "_generate", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("greeting must not call model")))
    quiz = "greetingquiz001"
    original = [{"name": "main.py", "code": "def somar(a, b): return a + b"}]
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:project-brief": {"title": "Lab", "brief": "Implemente", "files": original, "tokens": 30},
        },
        quiz,
    )

    result = run_project_chat({
        "quizId": quiz, "token": "secret", "userId": "user-1", "message": "Olá, tudo bem?", "files": original,
    })

    assert result["reply"] == "Oi! Tudo bem. Qual é a sua ideia para este laboratório?"
    assert result["files"] == original
    assert result["changed"] is False
    assert result["tokens"] == 30


def test_lab_chat_removes_internal_scaffold_from_reply(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "scaffold.db")
    monkeypatch.setattr(
        assessment_engine,
        "_generate",
        lambda *args, **kwargs: ('{"reply":"A validação está correta. Respondi ao cumprimento. Plano1: adfdf","files":[]}', 25),
    )
    quiz = "scaffoldquiz001"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:project-brief": {"title": "Lab", "brief": "Implemente", "tokens": 0},
        },
        quiz,
    )

    result = run_project_chat({
        "quizId": quiz, "token": "secret", "userId": "user-1", "message": "A validação está correta?",
    })

    assert "A validação está correta." in result["reply"]
    assert "Plano" not in result["reply"]
    assert "Respondi ao cumprimento" not in result["reply"]
    assert "adfdf" not in result["reply"]


def test_lab_generation_persists_client_brief_and_two_examples(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "lab_generation.db")
    generated = {
        "title": "Fila de pedidos",
        "scenario": "Uma loja precisa controlar pedidos.",
        "brief": "Crie os arquivos descritos.",
        "client": {
            "sistema": "Sistema de pedidos da loja",
            "o_que_o_cliente_quer": "A loja quer organizar pedidos por prioridade e consultar o resultado.",
            "desafio": "Pedidos podem ter prioridade igual e os dados precisam permanecer estáveis.",
            "uso_no_mundo_real": "Usado no processamento diário para evitar atrasos e perda de pedidos.",
        },
        "examples": [
            {"input": "[2, 3]", "output": "5", "reasoning": "Linha 1: 2 + 3 = 5."},
            {"input": "[]", "output": "0", "reasoning": "Linha 1: soma inicial 0; sem valores, 0 + 0 = 0."},
        ],
        "change": "Priorizar os pedidos urgentes.",
        "change_acceptance": ["Urgentes aparecem antes dos demais."],
        "pieces": [{"name": "Pedidos", "file": "pedidos.py", "function": "somar", "variables": ["valores"], "must": "retorna a soma"}],
        "acceptance": ["somar retorna a soma dos valores"],
        "tests": [
            {"file": "pedidos.py", "function": "somar", "args": [[2, 3]], "expected": 5},
            {"file": "pedidos.py", "function": "somar", "args": [[]], "expected": 0},
            {"file": "pedidos.py", "function": "somar", "args": [[-1, 1]], "expected": 0},
        ],
    }
    monkeypatch.setattr(assessment_engine, "_used_prompts", lambda *args: "")
    monkeypatch.setattr(assessment_engine, "_rag_context", lambda *args: "referência técnica")
    captured = {}

    def fake_ask_json(prompt, **kwargs):
        captured["prompt"] = prompt
        return generated, 0

    monkeypatch.setattr(assessment_engine, "ask_json", fake_ask_json)
    quiz = "labgeneration001"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "ai-engineer", "languages": ["Python"]},
            quiz: {"quiz": True},
            f"{quiz}:state": {"answers": []},
            f"{quiz}:debug": [{"id": "debug-1"}],
            f"{quiz}:fixes": [],
        },
        quiz,
    )

    result = run_project({"quizId": quiz, "token": "secret", "userId": "user-1"})

    assert "Tema do laboratório" in captured["prompt"]
    assert '"client"' in captured["prompt"] and '"examples"' in captured["prompt"]
    assert "exatamente 2 exemplos" in captured["prompt"]
    assert result["client"] == generated["client"]
    assert result["examples"] == generated["examples"]
    assert attempt_db.load_session_map()[f"{quiz}:project-brief"]["examples"] == generated["examples"]


def test_run_prefetch_generates_debug_and_lab_without_grade(monkeypatch, tmp_path: Path) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "prefetch.db")
    quiz = "prefetchquiz01"
    lab_project = {
        "title": "Lab",
        "scenario": "Cenário",
        "brief": "Implemente",
        "change": "Mudança",
        "pieces": [{"name": "Peça", "file": "main.py", "function": "run", "variables": ["x"], "must": "retorna x"}],
        "client": {
            "sistema": "Sistema",
            "o_que_o_cliente_quer": "Objetivo",
            "desafio": "Desafio",
            "uso_no_mundo_real": "Uso",
        },
        "examples": [
            {"input": "1", "output": "1", "reasoning": "1 = 1"},
            {"input": "0", "output": "0", "reasoning": "0 = 0"},
        ],
        "acceptance": ["ok"],
        "tests": [],
        "chat": [],
    }
    debug_tasks = [{"id": "d1", "language": "python", "code": "pass"}, {"id": "d2", "language": "python", "code": "pass"}]
    calls = {"debug": 0, "lab": 0}

    def fake_debug(_meta, _languages, context=""):
        calls["debug"] += 1
        return debug_tasks, 0

    def fake_lab(_sessions, _quiz_id, _meta):
        calls["lab"] += 1
        return lab_project, None

    monkeypatch.setattr(assessment_engine, "_build_debug", fake_debug)
    monkeypatch.setattr(assessment_engine, "_build_lab_project", fake_lab)
    import items_ensure

    monkeypatch.setattr(items_ensure, "ensure_debug_items", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(items_ensure, "ensure_lab_brief_items", lambda *_args, **_kwargs: False)
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "ai-engineer", "languages": ["Python"]},
            f"{quiz}:rag-context": {"chunks": [{"quiz_topic": "t", "title": "fonte", "text": "rag"}]},
        },
        quiz,
    )
    assessment_engine.run_prefetch(quiz)
    stored = attempt_db.load_session_map()
    assert len(stored[f"{quiz}:debug"]) == 2
    assert stored[f"{quiz}:project-brief"]["brief"] == "Implemente"
    assert calls == {"debug": 1, "lab": 1}
    status = assessment_engine.generation_status_payload(stored, quiz)
    assert status["debug"] == "ready"
    assert status["lab"] == "ready"
    assert "pipeline" in status


def test_run_prefetch_is_idempotent(monkeypatch, tmp_path: Path) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "prefetch-idem.db")
    quiz = "prefetchidem01"
    debug_tasks = [{"id": "d1", "language": "python", "code": "pass"}, {"id": "d2", "language": "python", "code": "pass"}]
    calls = {"debug": 0}

    def fake_debug(_meta, _languages, context=""):
        calls["debug"] += 1
        return debug_tasks, 0

    monkeypatch.setattr(assessment_engine, "_build_debug", fake_debug)
    import items_ensure

    monkeypatch.setattr(items_ensure, "ensure_debug_items", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(items_ensure, "ensure_lab_brief_items", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(
        assessment_engine,
        "_build_lab_project",
        lambda *_args, **_kwargs: (
            {
                "title": "Lab",
                "brief": "Implemente",
                "change": "Mudança",
                "pieces": [{"name": "Peça", "file": "main.py", "function": "run", "variables": [], "must": "ok"}],
                "client": {
                    "sistema": "S",
                    "o_que_o_cliente_quer": "O",
                    "desafio": "D",
                    "uso_no_mundo_real": "U",
                },
                "examples": [
                    {"input": "1", "output": "1", "reasoning": "1=1"},
                    {"input": "0", "output": "0", "reasoning": "0=0"},
                ],
                "acceptance": [],
                "tests": [],
                "chat": [],
            },
            None,
        ),
    )
    attempt_db.save_session_map(
        {f"{quiz}:meta": {"area": "ai-engineer", "languages": ["Python"]}, f"{quiz}:rag-context": {"chunks": []}},
        quiz,
    )
    assessment_engine.run_prefetch(quiz)
    assessment_engine.run_prefetch(quiz)
    assert calls["debug"] == 1


def test_run_debug_returns_prefetched_without_regenerating(monkeypatch, tmp_path: Path) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "prefetch-debug.db")
    quiz = "prefetchdebug1"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "ai-engineer", "languages": ["Python"]},
            f"{quiz}:state": {"languages": ["Python"], "answers": []},
            f"{quiz}:debug": [
                {"id": "t1", "language": "python", "code": "def a(): pass"},
                {"id": "t2", "language": "python", "code": "def b(): pass"},
            ],
            f"{quiz}:prefetch": {
                "cancelled": False,
                "debug": {"status": "ready", "attempts": 0, "error": "", "updated_at": 0},
                "lab": {"status": "ready", "attempts": 0, "error": "", "updated_at": 0},
            },
        },
        quiz,
    )

    def fail_build(*_args, **_kwargs):
        raise AssertionError("debug should not be regenerated")

    monkeypatch.setattr(assessment_engine, "_build_debug", fail_build)
    payload = assessment_engine.run_debug({"quizId": quiz, "token": "secret", "userId": "user-1"})
    assert payload.get("tasks") and len(payload["tasks"]) == 2


def test_abandon_prefetch_marks_cancelled(monkeypatch, tmp_path: Path) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "prefetch-abandon.db")
    quiz = "prefetchabandon1"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:prefetch": {
                "cancelled": False,
                "debug": {"status": "generating", "attempts": 0, "error": "", "updated_at": 0},
                "lab": {"status": "pending", "attempts": 0, "error": "", "updated_at": 0},
            },
        },
        quiz,
    )
    assessment_engine.abandon_exam({"quizId": quiz})
    assert quiz in assessment_engine._PREFETCH_CANCELLED
    stored = attempt_db.load_session_map()
    assert f"{quiz}:meta" not in stored


def test_progress_stays_debug_when_lab_prefetched_but_fixes_missing(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "prefetch-phase.db")
    quiz = "prefetchphase01"
    from main import run_progress

    attempt_db.save_session_map(
        {
            quiz: [{"id": "1", "question": "q", "choices": ["a"], "correct": 0}],
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:state": {"answers": [], "languages": ["Python"]},
            f"{quiz}:project-brief": {"brief": "Implemente", "change": "Mudança", "pieces": [{"name": "P"}]},
        },
        quiz,
    )
    payload = run_progress({"quizId": quiz, "token": "secret", "userId": "user-1"})
    assert payload["phase"] == "debug"


def test_run_generation_status_endpoint_payload(tmp_path: Path, monkeypatch) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "prefetch-status.db")
    quiz = "prefetchstatus1"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:prefetch": {
                "cancelled": False,
                "debug": {"status": "generating", "attempts": 0, "error": "", "updated_at": 0},
                "lab": {"status": "pending", "attempts": 0, "error": "", "updated_at": 0},
            },
        },
        quiz,
    )
    payload = run_generation({"quizId": quiz, "token": "secret", "userId": "user-1"})
    assert payload["generation"]["debug"] == "generating"
    assert payload["generation"]["lab"] == "pending"
    assert "pipeline" in payload["generation"]


def test_defense_distribution_is_2_2_2() -> None:
    assert DEFENSE_COUNT == 6
    assert DEFENSE_SOURCE_COUNTS == {"Quiz": 2, "Debug": 2, "Laboratório": 2}


def test_schedule_stage_pipeline_quiz_jobs_ready(monkeypatch, tmp_path: Path) -> None:
    import attempt_db
    from stage_pipeline import pipeline_jobs_status

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "pipeline-quiz.db")
    quiz = "pipelinequiz01"
    questions = [{"id": str(index), "question": f"Q{index}", "choices": ["a", "b"], "correct": 0} for index in range(5)]

    def fake_defense_stage(*_args, **_kwargs):
        offset = _kwargs.get("slot_offset", 0)
        count = _kwargs.get("count", 2)
        return (
            [
                {
                    "id": str(offset + index + 1),
                    "source": _kwargs.get("stage", "Quiz"),
                    "kind": "decisao",
                    "ask": f"Pergunta {offset + index}",
                    "expect": "rubrica curta",
                    "prompt": "",
                    "marked": "",
                    "snippet": "",
                    "options": [],
                }
                for index in range(count)
            ],
            3,
        )

    def fake_eval_stage(_sessions, _quiz_id, stage):
        return {"nota": 70, "justificativa": f"ok {stage}"}

    monkeypatch.setattr(assessment_engine, "_defense_questions_for_stage", fake_defense_stage)
    monkeypatch.setattr(assessment_engine, "_evaluate_stage", fake_eval_stage)
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            quiz: questions,
            f"{quiz}:state": {"correct": 3, "total": 5, "answers": []},
            f"{quiz}:project-brief": {"brief": "lab", "pieces": [{}], "title": "t"},
        },
        quiz,
    )
    schedule_stage_pipeline(quiz, "quiz")
    sessions = attempt_db.load_session_map()
    jobs = pipeline_jobs_status(sessions, quiz)
    assert jobs["quiz"]["perguntas_defesa"] == "ready"
    assert jobs["quiz"]["avaliacao"] == "ready"


def test_pipeline_cancelled_on_abandon(monkeypatch, tmp_path: Path) -> None:
    import attempt_db
    from stage_pipeline import pipeline_should_stop

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "pipeline-cancel.db")
    quiz = "pipelinecancel1"
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:pipeline": {"cancelled": False, "jobs": {}},
        },
        quiz,
    )
    abandon_exam({"quizId": quiz, "userId": "user-1"})
    sessions = attempt_db.load_session_map()
    assert f"{quiz}:meta" not in sessions
    assert pipeline_should_stop(quiz)


def test_run_score_pipeline_uses_consolidate_once(monkeypatch, tmp_path: Path) -> None:
    import attempt_db

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "pipeline-score.db")
    quiz = "pipelinescore1"
    consolidate_calls = {"n": 0}
    stage_eval_calls = {"n": 0}

    def fake_consolidate(_sessions, _quiz_id):
        consolidate_calls["n"] += 1
        return {
            "areas": [{"name": "Conhecimento geral", "score": 60}],
            "strengths": [
                "Você concluiu todas as etapas com consistência.",
                "Justificou decisões técnicas com clareza.",
                "Manteve foco no contrato das funções.",
                "Corrigiu falhas usando hipóteses verificáveis.",
            ],
            "weaknesses": [
                "Poderia detalhar mais os casos de borda na defesa.",
                "Testes adicionais no laboratório aumentariam a cobertura.",
                "Tratamento de erro pode cobrir entradas nulas.",
                "Documentação inline ajudaria na leitura.",
            ],
            "next": "Próximo passo",
            "message": "Você terminou a prova inteira com firmeza.",
        }

    monkeypatch.setattr(assessment_engine, "_consolidate_final", fake_consolidate)
    import items_ensure

    monkeypatch.setattr(items_ensure, "USE_ASSESSMENT_ITEMS", False)
    monkeypatch.setattr(
        assessment_engine,
        "_evaluate_stage",
        lambda *_args, **_kwargs: stage_eval_calls.__setitem__("n", stage_eval_calls["n"] + 1) or {"nota": 0, "justificativa": ""},
    )
    monkeypatch.setattr(
        assessment_engine,
        "_evaluate_defense_answer",
        lambda *_args, **_kwargs: {"nota": 55, "feedback": "Resposta objetiva."},
    )
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "fullstack"},
            f"{quiz}:pipeline": {
                "cancelled": False,
                "jobs": {
                    "quiz:perguntas_defesa": {"status": "ready", "content": []},
                    "debug:perguntas_defesa": {"status": "ready", "content": []},
                    "lab:perguntas_defesa": {"status": "ready", "content": []},
                    "quiz:avaliacao": {"status": "ready", "content": {"nota": 50, "justificativa": "quiz ok"}},
                    "debug:avaliacao": {"status": "ready", "content": {"nota": 20, "justificativa": "debug ok"}},
                    "lab:avaliacao": {"status": "ready", "content": {"nota": 30, "justificativa": "lab ok"}},
                    "consolidacao": {"status": "pending", "content": None},
                },
            },
            f"{quiz}:stage-eval": {
                "debug": {"nota": 20, "justificativa": "debug incremental"},
                "lab": {"nota": 30, "justificativa": "lab incremental"},
                "defesa": {"nota": 55, "justificativa": "defesa incremental"},
            },
            f"{quiz}:defense-eval": {
                str(index): {"nota": 55, "feedback": "ok", "answer": "resposta longa " * 5}
                for index in range(1, DEFENSE_COUNT + 1)
            },
            f"{quiz}:project-brief": {
                "defense": [{"id": str(index), "source": "Quiz", "ask": "q", "expect": "e", "kind": "decisao", "options": []} for index in range(1, DEFENSE_COUNT + 1)],
                "files": [{"name": "main.py", "code": "x = 1"}],
            },
            f"{quiz}:defense": [{"id": str(index), "text": "resposta longa " * 5} for index in range(1, DEFENSE_COUNT + 1)],
            f"{quiz}:state": {"correct": 4, "total": 10},
            f"{quiz}:debug": [{"id": "1"} for _ in range(5)],
            f"{quiz}:debug-passed": {"1": "hash"},
        },
        quiz,
    )
    score = assessment_engine.run_score({"quizId": quiz, "token": "secret", "userId": "user-1", "generate": True})
    assert "error" not in score
    assert consolidate_calls["n"] == 1
    assert stage_eval_calls["n"] == 0
    assert score["justificativa_notas"]["debug"]["justificativa"] == "debug incremental"
    assert score["justificativa_notas"]["lab"]["justificativa"] == "lab incremental"

    # Segunda chamada reaproveita :score persistido sem reconsolidar
    score_cached = assessment_engine.run_score({"quizId": quiz, "token": "secret", "userId": "user-1", "generate": True})
    assert consolidate_calls["n"] == 1
    assert score_cached["average"] == score["average"]


def test_pipeline_idempotency_and_partial_slots_view(monkeypatch, tmp_path: Path) -> None:
    import attempt_db
    from stage_pipeline import defense_status_for_view, merge_defense_into_brief

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "pipeline-idem.db")
    quiz = "pipelineidem01"
    defense_calls = {"quiz": 0, "debug": 0}
    eval_calls = {"quiz": 0, "debug": 0}

    def fake_defense_stage(_sessions, _quiz_id, _meta, _files, *, stage, slot_offset, count, prior_asks=None):
        key = "quiz" if stage == "Quiz" else "debug"
        defense_calls[key] = defense_calls.get(key, 0) + 1
        return (
            [
                {
                    "id": str(slot_offset + index + 1),
                    "source": stage,
                    "kind": "decisao",
                    "ask": f"Pergunta {stage} {index + 1}",
                    "expect": "rubrica",
                    "prompt": "",
                    "marked": "",
                    "snippet": "",
                    "options": [],
                }
                for index in range(count)
            ],
            10,
        )

    def fake_eval_stage(_sessions, _quiz_id, stage):
        eval_calls[stage] = eval_calls.get(stage, 0) + 1
        return {"nota": 75, "justificativa": f"Avaliado {stage}."}

    monkeypatch.setattr(assessment_engine, "_defense_questions_for_stage", fake_defense_stage)
    monkeypatch.setattr(assessment_engine, "_evaluate_stage", fake_eval_stage)
    import items_ensure

    monkeypatch.setattr(items_ensure, "USE_ASSESSMENT_ITEMS", False)
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1", "area": "fullstack"},
            quiz: [{"id": "1", "question": "Q1", "choices": ["a", "b"], "correct": 0}],
            f"{quiz}:state": {"correct": 1, "total": 1, "answers": [{"id": "1", "choice": "0"}]},
            f"{quiz}:project-brief": {"brief": "lab", "pieces": [{}], "title": "t"},
        },
        quiz,
    )
    schedule_stage_pipeline(quiz, "quiz")
    schedule_stage_pipeline(quiz, "quiz")
    assert defense_calls["quiz"] == 1
    assert eval_calls["quiz"] == 1

    sessions = attempt_db.load_session_map()
    assert len(sessions[f"{quiz}:project-brief"]["defense_slots"]) == DEFENSE_COUNT
    view = _project_view(sessions[f"{quiz}:project-brief"], sessions[f"{quiz}:meta"], sessions=sessions, quiz_id=quiz)
    assert len(view["defense"]) == 2
    assert view["defenseStatus"] == {"quiz": "ready", "debug": "pending", "lab": "pending", "ready": False}

    schedule_stage_pipeline(quiz, "debug")
    sessions = attempt_db.load_session_map()
    ready = merge_defense_into_brief(sessions, quiz)
    assert len(ready) == 4
    assert defense_status_for_view(sessions, quiz)["debug"] == "ready"


def test_defense_questions_for_stage_repairs_non_zero_slot_and_avoids_prior(monkeypatch) -> None:
    quiz = "defensestage01"
    lab_snippet = "def calcular_total(itens):\n    return sum(itens)"
    dossier = f"## Laboratório\nArquivo pedido.py\n{lab_snippet}"
    sessions = {
        f"{quiz}:meta": {"label": "Backend", "area": "backend", "userId": "u1"},
        quiz: [],
        f"{quiz}:state": {"answers": []},
    }
    valid_lab = [
        {
            "id": str(5 + idx),
            "source": "Laboratório",
            "kind": assessment_engine.DEFENSE_KINDS[idx % 4],
            "prompt": "",
            "marked": "",
            "snippet": lab_snippet,
            "ask": f"Como calcular_total trata entrada no caso {idx}?",
            "expect": "Explica soma dos itens.",
        }
        for idx in range(2)
    ]
    # Invalida especificamente o slot global 6 (índice local 2 dentro do lote do lab)
    broken = [dict(item) for item in valid_lab]
    broken[1]["snippet"] = "def trecho_inexistente(): pass"
    repaired_slot = dict(valid_lab[1], ask="Por que calcular_total usa sum neste ponto?")

    calls = []
    responses = iter([{"questions": broken}, {"questions": [repaired_slot]}])
    monkeypatch.setattr(assessment_engine, "_defense_dossier", lambda *_args, **_kwargs: dossier)
    monkeypatch.setattr(assessment_engine, "_used_prompts", lambda *_args, **_kwargs: "")
    monkeypatch.setattr(assessment_engine, "ask_json", lambda prompt, **_kwargs: calls.append(prompt) or (next(responses), 15))

    stored, tokens = assessment_engine._defense_questions_for_stage(
        sessions,
        quiz,
        sessions[f"{quiz}:meta"],
        [{"name": "pedido.py", "code": lab_snippet}],
        stage="Laboratório",
        slot_offset=4,
        count=2,
        prior_asks=["Pergunta anterior do quiz"],
    )
    assert tokens == 30
    assert len(stored) == 2
    assert [item["id"] for item in stored] == ["5", "6"]
    assert "Pergunta anterior do quiz" in calls[0]
    assert stored[0]["ask"] == valid_lab[0]["ask"]
    assert stored[1]["ask"] == repaired_slot["ask"]


def test_evaluate_stage_passes_stage_evidence_and_snaps_scores(monkeypatch) -> None:
    quiz = "stageeval001"
    captured_prompts = []

    def fake_ask_json(prompt, **_kwargs):
        captured_prompts.append(prompt)
        return {"nota": 99, "justificativa": "Análise baseada nas evidências reais."}, 12

    monkeypatch.setattr(assessment_engine, "ask_json", fake_ask_json)
    sessions = {
        f"{quiz}:meta": {"area": "backend"},
        quiz: [{"id": "1", "characteristic": "HTTP", "question": "O que é idempotência?", "choices": ["Repetição segura", "Erro"], "correct": 0}],
        f"{quiz}:rag-context": {"chunks": [{"quiz_topic": "HTTP", "title": "REST", "text": "PUT é idempotente."}]},
        f"{quiz}:state": {"correct": 1, "total": 1, "answers": [{"id": "1", "choice": "0"}]},
        f"{quiz}:debug": [{"id": "d1", "language": "python", "ask": "Corrija soma"}],
        f"{quiz}:debug-passed": {"d1": "h"},
        f"{quiz}:fixes": [{"id": "d1", "code": "def soma(a, b): return a + b"}],
        f"{quiz}:project-brief": {
            "title": "Pedidos",
            "brief": "Implemente criar_pedido",
            "change": "Valide quantidade",
            "lab_passed": 2,
            "lab_total": 3,
            "files": [{"name": "pedido.py", "code": "def criar_pedido(x): return x"}],
        },
    }
    quiz_eval = assessment_engine._evaluate_stage(sessions, quiz, "quiz")
    debug_eval = assessment_engine._evaluate_stage(sessions, quiz, "debug")
    lab_eval = assessment_engine._evaluate_stage(sessions, quiz, "lab")

    assert "O que é idempotência?" in captured_prompts[0]
    assert "PUT é idempotente" in captured_prompts[0]
    assert quiz_eval["nota"] == 99

    assert "Corrija soma" in captured_prompts[1]
    assert "def soma" in captured_prompts[1]
    assert debug_eval["nota"] == 100

    assert "Implemente criar_pedido" in captured_prompts[2]
    assert "def criar_pedido" in captured_prompts[2]
    assert lab_eval["nota"] == 67


def test_run_defense_draft_and_complete_evaluate_incrementally(monkeypatch, tmp_path: Path) -> None:
    import attempt_db
    import time
    from stage_pipeline import ensure_defense_answers_evaluated

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "defense-eval.db")
    quiz = "defenseinc01"
    eval_calls = []

    def fake_eval_answer(question, pick):
        eval_calls.append(str(question["id"]))
        return {"nota": 80, "feedback": f"Boa resposta para {question['id']}."}

    monkeypatch.setattr(assessment_engine, "_evaluate_defense_answer", fake_eval_answer)
    questions = [
        {"id": str(i), "source": "Quiz", "kind": "decisao", "ask": f"P{i}", "expect": "E", "options": []}
        for i in range(1, DEFENSE_COUNT + 1)
    ]
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": "user-1"},
            f"{quiz}:pipeline": {"cancelled": False, "jobs": {}},
            f"{quiz}:project-brief": {"defense": questions, "files": [{"name": "a.py", "code": "x = 1"}]},
        },
        quiz,
    )
    p1 = {"id": "1", "text": "Explico que a decisão protege o contrato."}
    res1 = run_defense({"quizId": quiz, "token": "secret", "userId": "user-1", "stage": "draft", "picks": [p1]})
    assert res1 == {"saved": True, "draft": True}
    for _ in range(30):
        if len(eval_calls) >= 1:
            break
        time.sleep(0.05)

    # Segundo draft incluindo p1 inalterado + p2 novo não deve reavaliar p1
    p2 = {"id": "2", "text": "Explico a segunda escolha com detalhes."}
    run_defense({"quizId": quiz, "token": "secret", "userId": "user-1", "stage": "draft", "picks": [p1, p2]})

    all_picks = [p1, p2] + [{"id": str(i), "text": f"Resposta completa para pergunta {i}."} for i in range(3, DEFENSE_COUNT + 1)]
    done = run_defense({"quizId": quiz, "token": "secret", "userId": "user-1", "stage": "complete", "picks": all_picks})
    assert done == {"saved": True}

    ensure_defense_answers_evaluated(quiz, wait_seconds=5)
    sessions = attempt_db.load_session_map()
    defense_eval = sessions[f"{quiz}:defense-eval"]
    assert set(defense_eval.keys()) == {str(i) for i in range(1, DEFENSE_COUNT + 1)}
    assert eval_calls.count("1") == 1
    assert sessions[f"{quiz}:stage-eval"]["defesa"]["nota"] == 80
    assert sessions[f"{quiz}:stage-eval"]["defesa"]["partial"] is False


def test_router_triggers_stage_pipeline_for_grade_debug_and_lab(client: TestClient, db_session: Session, monkeypatch, tmp_path: Path) -> None:
    import attempt_db
    import src.modules.assessments.api.router as assessments_router

    monkeypatch.setattr(attempt_db, "DB", tmp_path / "router-pipe.db")
    headers, user = _register(client, "pipeline-router@trusttheprompt.dev")
    quiz = "routerpipe01"
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id=quiz,
            track="fullstack",
            status="in_progress",
            exam_token="secret",
        )
    )
    db_session.commit()
    attempt_db.save_session_map(
        {
            f"{quiz}:meta": {"token": "secret", "userId": str(user["id"]), "area": "fullstack", "languages": ["Python"]},
            quiz: [{"id": "1", "question": "Q1", "choices": ["a", "b"], "correct": 0}],
            f"{quiz}:debug": [{"id": "d1", "language": "python", "code": "def f(): return 1"}],
            f"{quiz}:debug-passed": {"d1": assessment_engine._code_hash("def f(): return 1")},
            f"{quiz}:project-brief": {
                "title": "Lab",
                "brief": "Implemente",
                "change": "Valide",
                "pieces": [],
                "tests": [],
            },
        },
        quiz,
    )
    scheduled = []
    monkeypatch.setattr(assessments_router, "schedule_stage_pipeline", lambda qid, stage: scheduled.append((qid, stage)))

    g = client.post(
        "/api/v1/assessments/grade",
        json={"quizId": quiz, "answers": [{"id": "1", "choice": "0"}], "languages": ["Python"]},
        headers=headers,
    )
    assert g.status_code == 200
    d = client.post(
        "/api/v1/assessments/debug/save",
        json={"quizId": quiz, "fixes": [{"id": "d1", "code": "def f(): return 1"}]},
        headers=headers,
    )
    assert d.status_code == 200
    p = client.post(
        "/api/v1/assessments/project/save",
        json={"quizId": quiz, "files": [{"name": "app.py", "code": "def run(): return 1"}], "final": True},
        headers=headers,
    )
    assert p.status_code == 200
    assert scheduled == [(quiz, "quiz"), (quiz, "debug"), (quiz, "lab")]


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

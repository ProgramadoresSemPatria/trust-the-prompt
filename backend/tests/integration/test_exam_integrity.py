from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.domain.models import Assessment
from src.modules.assessments.engine import run_score
from main import _code_hash, _stdout_matches, abandon_exam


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

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from src.config.settings import Settings, get_settings
from src.modules.assessments.domain.models import Assessment
from src.modules.identity_auth.domain.models import User


def _register(client: TestClient, email: str) -> tuple[dict[str, str], dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana KYC",
            "email": email,
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
        },
    )
    assert response.status_code == 201
    payload = response.json()
    headers = {"Authorization": f"Bearer {payload['tokens']['access_token']}"}
    return headers, payload["user"]


def _successful_quiz(_body: dict) -> dict:
    return {
        "quizId": "quiz-kyc-gate-0001",
        "token": "test-exam-token",
        "area": "fullstack",
        "questions": [
            {"id": str(index), "question": f"Pergunta {index}", "choices": ["A", "B"]}
            for index in range(1, 6)
        ],
    }


def _configure_gate(monkeypatch: pytest.MonkeyPatch, *, required: bool) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "kyc_required", required)


def test_kyc_not_required_keeps_unverified_assessment_start_unchanged(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.modules.assessments.api import router as assessments_router

    _configure_gate(monkeypatch, required=False)
    headers, user_data = _register(client, "kyc-off@trusttheprompt.dev")
    user = db_session.get(User, user_data["id"])
    assert user is not None and user.kyc_status == "unverified"
    monkeypatch.setattr(assessments_router, "run_quiz", _successful_quiz)

    response = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"]},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == _successful_quiz({})
    assert db_session.query(Assessment).filter_by(user_id=user.id, quiz_id="quiz-kyc-gate-0001").one()


def test_required_gate_rejects_unverified_before_quiz_generation(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.modules.assessments.api import router as assessments_router

    _configure_gate(monkeypatch, required=True)
    headers, _user = _register(client, "kyc-required@trusttheprompt.dev")
    calls: list[bool] = []
    monkeypatch.setattr(assessments_router, "run_quiz", lambda _body: calls.append(True))

    response = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"], "kyc_status": "verified"},
        headers=headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == {
        "code": "kyc_required",
        "error": "Verifique sua identidade para iniciar a avaliação.",
    }
    assert calls == []


def test_required_gate_allows_verified_user_to_start(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.modules.assessments.api import router as assessments_router

    _configure_gate(monkeypatch, required=True)
    headers, user_data = _register(client, "kyc-verified@trusttheprompt.dev")
    user = db_session.get(User, user_data["id"])
    assert user is not None
    user.kyc_status = "verified"
    db_session.commit()
    monkeypatch.setattr(assessments_router, "run_quiz", _successful_quiz)

    response = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"]},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["quizId"] == "quiz-kyc-gate-0001"


def test_required_gate_does_not_interrupt_existing_assessment_resume(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.modules.assessments.api import router as assessments_router

    _configure_gate(monkeypatch, required=True)
    headers, user_data = _register(client, "kyc-existing@trusttheprompt.dev")
    user = db_session.get(User, user_data["id"])
    assert user is not None
    existing = Assessment(
        user_id=user.id,
        quiz_id="quiz-existing-kyc-001",
        track="fullstack",
        status="in_progress",
        exam_token="test-token",
    )
    db_session.add(existing)
    db_session.commit()
    monkeypatch.setattr(
        assessments_router,
        "run_progress",
        lambda _body: {"quizId": existing.quiz_id, "phase": "quiz", "questions": [{"id": "1"}]},
    )
    monkeypatch.setattr(assessments_router, "run_quiz", lambda _body: pytest.fail("Não deve gerar outra avaliação"))

    resume_response = client.get("/api/v1/assessments/current", headers=headers)
    assert resume_response.status_code == 200
    assert resume_response.json()["quizId"] == existing.quiz_id

    start_response = client.post(
        "/api/v1/assessments",
        json={"area": "data", "languages": ["Python"]},
        headers=headers,
    )
    assert start_response.status_code == 409
    assert start_response.json()["detail"]["quizId"] == existing.quiz_id


def test_startup_rejects_required_kyc_when_didit_is_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    import src.app.main as app_main

    monkeypatch.setattr(
        app_main,
        "get_settings",
        lambda: Settings(kyc_required=True, didit_enabled=False),
    )

    with pytest.raises(ValueError, match="DIDIT_ENABLED precisa ser true quando KYC_REQUIRED=true"):
        app_main.create_app(run_init_db=False)

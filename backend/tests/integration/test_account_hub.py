from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.domain.models import Assessment


def _register(client: TestClient, email: str, allow_name: bool = True) -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Pessoa",
            "email": email,
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
            "allow_public_certificate_name": allow_name,
        },
    )
    assert response.status_code == 201
    body = response.json()
    headers = {"Authorization": f"Bearer {body['tokens']['access_token']}"}
    return headers, body["user"]


def test_patch_name_and_wrong_password(client: TestClient) -> None:
    headers, _user = _register(client, "ana-nome@trusttheprompt.dev")
    patched = client.patch("/api/v1/me", json={"full_name": "Ana Silva"}, headers=headers)
    assert patched.status_code == 200
    assert patched.json()["full_name"] == "Ana Silva"

    wrong = client.post(
        "/api/v1/me/password",
        json={"current_password": "errada", "new_password": "OutraSenha123!"},
        headers=headers,
    )
    assert wrong.status_code == 400

    ok = client.post(
        "/api/v1/me/password",
        json={"current_password": "StrongPassword123!", "new_password": "OutraSenha123!"},
        headers=headers,
    )
    assert ok.status_code == 200
    dead = client.get("/api/v1/me", headers=headers)
    assert dead.status_code == 401


def test_logout_invalidates_refresh(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Pessoa",
            "email": "ana-sair@trusttheprompt.dev",
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
        },
    )
    assert response.status_code == 201
    tokens = response.json()["tokens"]
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    out = client.post("/api/v1/auth/logout", headers=headers)
    assert out.status_code == 200
    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 401
    refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 401


def test_list_assessments_empty(client: TestClient) -> None:
    headers, _user = _register(client, "ana-lista@trusttheprompt.dev")
    response = client.get("/api/v1/assessments", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["attempts"] == []
    assert body["locks"] == {}


def test_one_open_assessment_conflicts(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-aberta@trusttheprompt.dev")
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id="openquiz1234",
            track="fullstack",
            status="in_progress",
            exam_token="secret",
        )
    )
    db_session.commit()
    response = client.post(
        "/api/v1/assessments",
        json={"area": "data", "languages": ["Python"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["quizId"] == "openquiz1234"


def test_retake_locked_for_free_plan(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-espera@trusttheprompt.dev")
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id="donequiz12345",
            track="fullstack",
            status="completed",
            exam_token="secret",
            finished_at=datetime.now(timezone.utc) - timedelta(days=1),
            final_score=70,
            level="Pleno",
            competency_scores={"areas": []},
        )
    )
    db_session.commit()
    response = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"]},
        headers=headers,
    )
    assert response.status_code == 409
    assert "retry_at" in response.json()["detail"]


def test_abandoned_assessment_also_locks_retake(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-abandono-lock@trusttheprompt.dev")
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id="abandonedquiz1",
            track="fullstack",
            status="abandoned",
            exam_token="secret",
            finished_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
    )
    db_session.commit()

    listed = client.get("/api/v1/assessments", headers=headers)
    assert listed.status_code == 200
    assert "fullstack" in listed.json()["locks"]

    blocked = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"]},
        headers=headers,
    )
    assert blocked.status_code == 409
    assert "retry_at" in blocked.json()["detail"]


def test_certificate_omits_name_without_consent(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-cert@trusttheprompt.dev", allow_name=True)
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id="certquiz12345",
            track="data",
            status="completed",
            exam_token="secret",
            finished_at=datetime.now(timezone.utc) - timedelta(days=10),
            final_score=80,
            level="Pleno",
            competency_scores={"areas": [{"name": "Arquitetura", "score": 80}]},
        )
    )
    db_session.commit()
    off = client.patch("/api/v1/me/consents", json={"allow_public_certificate_name": False}, headers=headers)
    assert off.status_code == 200
    assert not any(
        item["consent_type"] == "PUBLIC_CERTIFICATE_NAME" and item["revoked_at"] is None
        for item in off.json()["consents"]
    )
    issued = client.post("/api/v1/assessments/certificate", json={"quizId": "certquiz12345", "token": ""}, headers=headers)
    assert issued.status_code == 200
    assert issued.json()["payload"]["name"] == "Candidato"

    listed = client.get("/api/v1/assessments", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["attempts"][0]["certificate_id"] == issued.json()["id"]
    assert listed.json()["attempts"][0]["quiz_id"] == "certquiz12345"


def test_login_rate_limit(client: TestClient) -> None:
    from src.modules.identity_auth.application import login_guard

    login_guard.reset()
    payload = {"email": "ana-limite@trusttheprompt.dev", "password": "senha-errada"}
    for _ in range(login_guard.MAX_FAILURES):
        failed = client.post("/api/v1/auth/login", json=payload)
        assert failed.status_code == 401
    blocked = client.post("/api/v1/auth/login", json=payload)
    assert blocked.status_code == 429
    login_guard.reset()


def test_login_success_on_own_account_does_not_reset_victim_rate_limit(client: TestClient) -> None:
    from src.modules.identity_auth.application import login_guard

    login_guard.reset()
    _register(client, "atacante@trusttheprompt.dev")
    victim = {"email": "vitima@trusttheprompt.dev", "password": "senha-errada"}

    for _ in range(login_guard.MAX_FAILURES - 1):
        assert client.post("/api/v1/auth/login", json=victim).status_code == 401

    # Entrar na própria conta não pode zerar as tentativas feitas contra outro e-mail
    own_ok = client.post(
        "/api/v1/auth/login",
        json={"email": "atacante@trusttheprompt.dev", "password": "StrongPassword123!"},
    )
    assert own_ok.status_code == 200

    assert client.post("/api/v1/auth/login", json=victim).status_code == 401
    assert client.post("/api/v1/auth/login", json=victim).status_code == 429
    login_guard.reset()

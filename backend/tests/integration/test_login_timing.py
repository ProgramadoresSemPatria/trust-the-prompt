from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from src.modules.identity_auth.application import login_guard
from src.modules.identity_auth.application import service as auth_service

PASSWORD = "StrongPassword123!"


@pytest.fixture(autouse=True)
def clean_login_guard() -> Generator[None, None, None]:
    login_guard.reset()
    yield
    login_guard.reset()


@pytest.fixture()
def dummy_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []
    real_dummy = auth_service.verify_dummy_password

    def spy(plain_password: str) -> None:
        calls.append(plain_password)
        real_dummy(plain_password)

    monkeypatch.setattr(auth_service, "verify_dummy_password", spy)
    return calls


def _register(client: TestClient, email: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Tempo",
            "email": email,
            "password": PASSWORD,
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
        },
    )
    assert response.status_code == 201


def test_unknown_email_still_runs_password_check(client: TestClient, dummy_calls: list[str]) -> None:
    response = client.post("/api/v1/auth/login", json={"email": "ninguem@trusttheprompt.dev", "password": "qualquer"})
    assert response.status_code == 401
    assert dummy_calls == ["qualquer"]


def test_known_email_uses_real_hash(client: TestClient, dummy_calls: list[str]) -> None:
    email = "ana-tempo@trusttheprompt.dev"
    _register(client, email)

    wrong = client.post("/api/v1/auth/login", json={"email": email, "password": "senha-errada"})
    assert wrong.status_code == 401

    right = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert right.status_code == 200
    assert dummy_calls == []


def test_unknown_email_and_wrong_password_look_the_same(client: TestClient) -> None:
    email = "ana-igual@trusttheprompt.dev"
    _register(client, email)

    unknown = client.post("/api/v1/auth/login", json={"email": "nao-existe@trusttheprompt.dev", "password": "senha-errada"})
    wrong = client.post("/api/v1/auth/login", json={"email": email, "password": "senha-errada"})

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()

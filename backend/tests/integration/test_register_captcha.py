import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.config.settings import Settings, get_settings

VERIFY_URL = "https://captcha.test/siteverify"
SECRET = "segredo-de-teste"


def _payload(email: str, token: str | None = None) -> dict:
    body = {
        "full_name": "Ana Captcha",
        "email": email,
        "password": "StrongPassword123!",
        "accept_terms": True,
        "accept_privacy_lgpd": True,
        "accept_ai_processing": True,
    }
    if token is not None:
        body["captcha_token"] = token
    return body


@pytest.fixture()
def captcha_on(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "captcha_enabled", True)
    monkeypatch.setattr(settings, "captcha_secret_key", SECRET)
    monkeypatch.setattr(settings, "captcha_verify_url", VERIFY_URL)


def _fake_provider(monkeypatch: pytest.MonkeyPatch, *, status: int = 200, body: object = None, error: Exception | None = None) -> list[dict]:
    calls: list[dict] = []

    def fake_post(url: str, data: dict, timeout: float) -> httpx.Response:
        calls.append({"url": url, "data": data, "timeout": timeout})
        if error:
            raise error
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr("src.platform.security.captcha.httpx.post", fake_post)
    return calls


def _login_works(client: TestClient, email: str) -> bool:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "StrongPassword123!"})
    return response.status_code == 200


def test_register_without_captcha_when_disabled(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_provider(monkeypatch, body={"success": True})
    response = client.post("/api/v1/auth/register", json=_payload("ana-off@trusttheprompt.dev"))
    assert response.status_code == 201
    assert calls == []


def test_register_rejects_missing_token(client: TestClient, monkeypatch: pytest.MonkeyPatch, captcha_on: None) -> None:
    calls = _fake_provider(monkeypatch, body={"success": True})
    email = "ana-sem-token@trusttheprompt.dev"
    response = client.post("/api/v1/auth/register", json=_payload(email))
    assert response.status_code == 400
    assert "robô" in response.json()["detail"]
    assert calls == []
    assert not _login_works(client, email)


def test_register_rejects_invalid_token(client: TestClient, monkeypatch: pytest.MonkeyPatch, captcha_on: None) -> None:
    _fake_provider(monkeypatch, body={"success": False, "error-codes": ["invalid-input-response"]})
    email = "ana-token-falso@trusttheprompt.dev"
    response = client.post("/api/v1/auth/register", json=_payload(email, "token-falso"))
    assert response.status_code == 400
    assert "CAPTCHA" in response.json()["detail"]
    assert not _login_works(client, email)


def test_register_accepts_valid_token(client: TestClient, monkeypatch: pytest.MonkeyPatch, captcha_on: None) -> None:
    calls = _fake_provider(monkeypatch, body={"success": True})
    email = "ana-token-ok@trusttheprompt.dev"
    response = client.post("/api/v1/auth/register", json=_payload(email, "token-valido"))
    assert response.status_code == 201
    assert len(calls) == 1
    assert calls[0]["url"] == VERIFY_URL
    assert calls[0]["data"]["secret"] == SECRET
    assert calls[0]["data"]["response"] == "token-valido"
    assert calls[0]["data"]["remoteip"]
    assert _login_works(client, email)


def test_register_returns_503_when_provider_is_down(client: TestClient, monkeypatch: pytest.MonkeyPatch, captcha_on: None) -> None:
    _fake_provider(monkeypatch, error=httpx.ConnectError("sem conexão"))
    email = "ana-fora-do-ar@trusttheprompt.dev"
    response = client.post("/api/v1/auth/register", json=_payload(email, "token-valido"))
    assert response.status_code == 503
    assert not _login_works(client, email)


def test_register_returns_503_when_provider_fails(client: TestClient, monkeypatch: pytest.MonkeyPatch, captcha_on: None) -> None:
    _fake_provider(monkeypatch, status=500, body={"erro": "interno"})
    response = client.post("/api/v1/auth/register", json=_payload("ana-erro-500@trusttheprompt.dev", "token-valido"))
    assert response.status_code == 503


def test_settings_require_secret_when_captcha_enabled() -> None:
    with pytest.raises(ValidationError):
        Settings(captcha_enabled=True, captcha_secret_key="")

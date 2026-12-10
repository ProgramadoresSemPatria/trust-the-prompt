import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import urllib.error

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.application.certificates import sign_payload, verify_signature
from src.modules.assessments.domain.models import Assessment, Certificate
from src.modules.assessments.engine import catalog_slug, exam_slug
from src.modules.identity_auth.domain.models import User
from main import _expect_of


def test_track_alias_ai_engineer(client: TestClient) -> None:
    response = client.get("/api/v1/tracks/ai-engineer")
    assert response.status_code == 200
    assert response.json()["slug"] == "ai"


def test_assessments_require_login(client: TestClient) -> None:
    response = client.post("/api/v1/assessments", json={"area": "ai", "languages": ["Python"]})
    assert response.status_code == 401


def test_verify_unknown_certificate(client: TestClient) -> None:
    response = client.get("/api/v1/verify/missing-id")
    assert response.status_code == 404


def test_exam_slug_aliases() -> None:
    assert exam_slug("ai") == "ai-engineer"
    assert catalog_slug("ai-engineer") == "ai"
    assert exam_slug("fullstack") == "fullstack"


def test_current_assessment_requires_login(client: TestClient) -> None:
    response = client.get("/api/v1/assessments/current")
    assert response.status_code == 401


def test_debug_expect_uses_contract_or_example() -> None:
    assert _expect_of({"expect": "ok", "example": "a → b"}) == "ok"
    assert _expect_of({"example": "1 → 2"}) == "2"


def test_certificate_signature_roundtrip() -> None:
    payload = {"score": 10, "name": "Ana"}
    digest, signature = sign_payload(payload)
    assert verify_signature(payload, digest, signature)
    assert not verify_signature({"score": 11, "name": "Ana"}, digest, signature)


def _create_certificate(db_session: Session, *, email: str, quiz_id: str, valid_until: datetime) -> Certificate:
    user = User(full_name="Ana Cert", email=email, password_hash="x")
    db_session.add(user)
    db_session.flush()
    attempt = Assessment(
        user_id=user.id,
        quiz_id=quiz_id,
        track="fullstack",
        status="completed",
        exam_token="secret",
        finished_at=datetime.now(timezone.utc) - timedelta(days=1),
        final_score=85,
        level="Pleno",
    )
    db_session.add(attempt)
    db_session.flush()
    payload = {"name": "Ana Cert", "score": 85, "track": "fullstack", "valid_until": valid_until.isoformat()}
    digest, signature = sign_payload(payload)
    cert = Certificate(
        assessment_id=attempt.id,
        payload=payload,
        payload_hash=digest,
        signature=signature,
        valid_until=valid_until,
    )
    db_session.add(cert)
    db_session.commit()
    return cert


def test_verify_expired_certificate_returns_invalid(client: TestClient, db_session: Session) -> None:
    cert = _create_certificate(
        db_session,
        email="ana-vencido@trusttheprompt.dev",
        quiz_id="expiredcert001",
        valid_until=datetime.now(timezone.utc) - timedelta(days=1),
    )
    response = client.get(f"/api/v1/verify/{cert.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert body["expired"] is True
    assert body["signature_ok"] is True
    assert body["payload"]["name"] == "Ana Cert"


def test_verify_active_certificate_returns_valid(client: TestClient, db_session: Session) -> None:
    cert = _create_certificate(
        db_session,
        email="ana-ativo@trusttheprompt.dev",
        quiz_id="activecert0001",
        valid_until=datetime.now(timezone.utc) + timedelta(days=30),
    )
    response = client.get(f"/api/v1/verify/{cert.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is True
    assert body["expired"] is False
    assert body["signature_ok"] is True


def test_api_key_reads_backend_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import main as exam_main

    fake_backend = tmp_path / "backend"
    fake_assessment = fake_backend / "assessment"
    fake_assessment.mkdir(parents=True)
    (fake_backend / ".env").write_text('GROK_API_KEY="chave-do-backend"\n', encoding="utf-8")

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    monkeypatch.setattr(exam_main, "__file__", str(fake_assessment / "main.py"))
    assert exam_main._api_key() == "chave-do-backend"


def test_llm_config_preserves_grok_defaults_and_uses_configured_models(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.config.llm import DEFAULT_LLM_BASE_URL, load_llm_config

    fake_backend = tmp_path / "backend"
    fake_assessment = fake_backend / "assessment"
    fake_assessment.mkdir(parents=True)
    anchor = fake_assessment / "main.py"
    anchor.touch()

    for name in ("LLM_API_KEY", "GROK_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "LLM_HELPER_MODEL"):
        monkeypatch.delenv(name, raising=False)
    defaults = load_llm_config(anchor)
    assert defaults.base_url == DEFAULT_LLM_BASE_URL
    assert defaults.model == "grok-4"
    assert defaults.helper_model == "grok-4"
    assert defaults.study_path_model == "grok-3"
    assert defaults.models == ("grok-4", "grok-3")

    monkeypatch.setenv("LLM_MODEL", "modelo-configurado")
    configured = load_llm_config(anchor)
    assert configured.model == "modelo-configurado"
    assert configured.helper_model == "modelo-configurado"
    assert configured.study_path_model == "modelo-configurado"
    assert configured.models == ("modelo-configurado",)

    monkeypatch.setenv("LLM_HELPER_MODEL", "modelo-auxiliar")
    helper_configured = load_llm_config(anchor)
    assert helper_configured.model == "modelo-configurado"
    assert helper_configured.helper_model == "modelo-auxiliar"
    assert helper_configured.study_path_model == "modelo-auxiliar"


def test_llm_key_precedence_and_missing_key_message(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.config.llm import load_llm_config, require_llm_api_key

    fake_backend = tmp_path / "backend"
    fake_assessment = fake_backend / "assessment"
    fake_assessment.mkdir(parents=True)
    anchor = fake_assessment / "main.py"
    anchor.touch()
    (fake_backend / ".env").write_text("LLM_API_KEY=chave-do-arquivo\n", encoding="utf-8")

    monkeypatch.setenv("GROK_API_KEY", "chave-legada")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    # Variável do processo vence o arquivo; a chave nova vence a legada no processo.
    assert load_llm_config(anchor).api_key == "chave-legada"
    monkeypatch.setenv("LLM_API_KEY", "chave-nova")
    config = load_llm_config(anchor)
    assert config.api_key == "chave-nova"
    assert "chave-nova" not in repr(config)

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("GROK_API_KEY", raising=False)
    (fake_backend / ".env").unlink()
    with pytest.raises(RuntimeError, match="LLM_API_KEY ou GROK_API_KEY"):
        require_llm_api_key(anchor)


def test_missing_llm_key_api_error_names_configuration_variables() -> None:
    from fastapi import HTTPException
    from src.modules.assessments.api.router import _call_engine
    from cli import explain_model_error

    def missing_key(_body: dict):
        raise RuntimeError("Configure LLM_API_KEY ou GROK_API_KEY no ambiente do servidor.")

    with pytest.raises(HTTPException) as captured:
        _call_engine(missing_key, {})
    assert captured.value.status_code == 503
    assert captured.value.detail == "Configure LLM_API_KEY ou GROK_API_KEY no ambiente do servidor."
    assert explain_model_error("Configure LLM_API_KEY ou GROK_API_KEY no ambiente do servidor.") == captured.value.detail


def _fake_openai_response(content: str) -> object:
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps(
                {
                    "choices": [{"message": {"content": content}}],
                    "usage": {"total_tokens": 3},
                }
            ).encode()

    return FakeResponse()


def test_generate_retries_primary_model_then_uses_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    import main as exam_main

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("GROK_API_KEY", "chave-teste")
    monkeypatch.setattr(exam_main, "MODELS", ("grok-4", "grok-3"))
    monkeypatch.setattr(exam_main.time, "sleep", lambda _s: None)
    attempts: list[str] = []

    def urlopen(request, **kwargs):
        body = json.loads(request.data.decode())
        model = str(body.get("model") or "")
        attempts.append(model)
        if model == "grok-4":
            raise urllib.error.HTTPError(
                request.full_url,
                500,
                "internal",
                hdrs=None,
                fp=io.BytesIO(b'{"code":"internal","error":"token generation failed"}'),
            )
        return _fake_openai_response('{"ok":true}')

    monkeypatch.setattr(exam_main.urllib.request, "urlopen", urlopen)
    text, tokens = exam_main._generate(
        "grok-4",
        [{"role": "user", "parts": [{"text": "oi"}]}],
        json_mode=True,
    )
    assert text == '{"ok":true}'
    assert tokens == 3
    assert attempts[0] == "grok-4"
    assert "grok-3" in attempts


def test_generate_raises_after_all_models_fail_with_server_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import main as exam_main

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("GROK_API_KEY", "chave-teste")
    monkeypatch.setattr(exam_main, "MODELS", ("grok-4", "grok-3"))
    monkeypatch.setattr(exam_main.time, "sleep", lambda _s: None)

    def urlopen(_request, **_kwargs):
        raise urllib.error.HTTPError(
            "https://api.x.ai/v1/chat/completions",
            500,
            "internal",
            hdrs=None,
            fp=io.BytesIO(b'{"code":"internal"}'),
        )

    monkeypatch.setattr(exam_main.urllib.request, "urlopen", urlopen)
    with pytest.raises(RuntimeError, match="Modelo HTTP 500"):
        exam_main._generate("grok-4", [{"role": "user", "parts": [{"text": "oi"}]}], json_mode=False)


def test_generate_converts_url_error_to_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import main as exam_main

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("GROK_API_KEY", "chave-teste")
    monkeypatch.setattr(exam_main.time, "sleep", lambda _s: None)
    captured: list[str | None] = []

    def broken_urlopen(request, **kwargs):
        captured.append(request.get_header("User-agent"))
        raise urllib.error.URLError("sem dns")

    monkeypatch.setattr(exam_main.urllib.request, "urlopen", broken_urlopen)
    with pytest.raises(RuntimeError, match="falha de conexão"):
        exam_main._generate("grok-4", [{"role": "user", "parts": [{"text": "oi"}]}], json_mode=False)
    assert captured and set(captured) == {"trust-the-prompt/1.0"}


def test_start_assessment_returns_503_when_ai_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.modules.assessments.api import router as assessments_router

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana IA",
            "email": "ana-ia503@trusttheprompt.dev",
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    def fail_quiz(_body: dict):
        raise RuntimeError("Modelo HTTP 503: sem conexão")

    monkeypatch.setattr(assessments_router, "run_quiz", fail_quiz)
    response = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"]},
        headers=headers,
    )
    assert response.status_code == 503
    assert "indisponível" in response.json()["detail"].lower()

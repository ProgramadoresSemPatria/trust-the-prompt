from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import re
import zlib

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi.testclient import TestClient
import httpx
from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from src.config.settings import Settings, get_settings
from src.modules.assessments.application.certificates import ED25519_PREFIX, canonical
from src.modules.assessments.domain.models import Assessment, Certificate


def _register(client: TestClient, email: str, *, allow_name: bool = True) -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Verificada",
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


def _add_completed_assessment(db_session: Session, user_id: str, quiz_id: str) -> Assessment:
    row = Assessment(
        user_id=user_id,
        quiz_id=quiz_id,
        track="fullstack",
        status="completed",
        exam_token="secret",
        finished_at=datetime.now(timezone.utc) - timedelta(days=1),
        final_score=91,
        level="Sênior",
        competency_scores={
            "areas": [{"name": "Arquitetura", "score": 91}],
            "validation_confidence": {"level": "alta", "reasons": ["Defesa consistente."]},
        },
    )
    db_session.add(row)
    db_session.commit()
    return row


def test_public_key_endpoint_verifies_issued_certificate_offline(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-ed25519@trusttheprompt.dev")
    _add_completed_assessment(db_session, user["id"], "ed25519quiz001")

    issued = client.post("/api/v1/assessments/certificate", json={"quizId": "ed25519quiz001", "token": ""}, headers=headers)
    assert issued.status_code == 200
    cert_body = issued.json()
    assert cert_body["algorithm"] == "Ed25519"
    assert cert_body["signature"].startswith(ED25519_PREFIX)

    pub_resp = client.get("/api/v1/certificates/public-key")
    assert pub_resp.status_code == 200
    pub_data = pub_resp.json()
    assert pub_data["algorithm"] == "Ed25519"
    assert pub_data["key_id"] == cert_body["key_id"]

    # Simula uma empresa validando o certificado OFFLINE usando apenas a chave pública PEM
    public_key = serialization.load_pem_public_key(pub_data["public_key_pem"].encode("utf-8"))
    assert isinstance(public_key, Ed25519PublicKey)
    sig_bytes = bytes.fromhex(cert_body["signature"][len(ED25519_PREFIX) :])
    public_key.verify(sig_bytes, cert_body["payload_hash"].encode("utf-8"))

    verified = client.get(f"/api/v1/verify/{cert_body['id']}")
    assert verified.status_code == 200
    vbody = verified.json()
    assert vbody["valid"] is True
    assert vbody["signature_ok"] is True
    assert vbody["expired"] is False
    assert vbody["algorithm"] == "Ed25519"
    assert vbody["public_key_pem"] == pub_data["public_key_pem"]


def test_legacy_hmac_certificate_remains_verifiable(client: TestClient, db_session: Session) -> None:
    _headers, user = _register(client, "ana-legado@trusttheprompt.dev")
    attempt = _add_completed_assessment(db_session, user["id"], "legacyhmac0001")
    valid_until = datetime.now(timezone.utc) + timedelta(days=60)
    payload = {"name": "Ana Verificada", "score": 91, "track": "fullstack", "valid_until": valid_until.isoformat()}
    digest = hashlib.sha256(canonical(payload)).hexdigest()
    legacy_sig = hmac.new(get_settings().jwt_secret_key.encode("utf-8"), digest.encode("utf-8"), hashlib.sha256).hexdigest()

    cert = Certificate(
        assessment_id=attempt.id,
        payload=payload,
        payload_hash=digest,
        signature=legacy_sig,
        valid_until=valid_until,
    )
    db_session.add(cert)
    db_session.commit()

    verified = client.get(f"/api/v1/verify/{cert.id}")
    assert verified.status_code == 200
    body = verified.json()
    assert body["valid"] is True
    assert body["algorithm"] == "HMAC-SHA256"


def test_didit_kyc_flow_and_privacy_preserving_certificate(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers, user = _register(client, "ana-kyc@trusttheprompt.dev", allow_name=False)

    # Desligado por padrão -> 503 amigável
    off_resp = client.post("/api/v1/me/kyc/start", headers=headers)
    assert off_resp.status_code == 503

    settings = get_settings()
    monkeypatch.setattr(settings, "didit_enabled", True)
    monkeypatch.setattr(settings, "didit_api_key", "sk_test_key")
    monkeypatch.setattr(settings, "didit_workflow_id", "wf_test_123")
    monkeypatch.setattr(settings, "didit_webhook_secret", "whsec_test_123")

    def fake_post(url: str, json: dict, headers: dict, timeout: float) -> httpx.Response:
        assert headers["x-api-key"] == "sk_test_key"
        assert json["workflow_id"] == "wf_test_123"
        assert json["vendor_data"] == user["id"]
        return httpx.Response(
            200,
            json={"session_id": "didit-sess-001", "url": "https://verify.didit.me/session/didit-sess-001"},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("src.platform.security.didit.httpx.post", fake_post)

    started = client.post("/api/v1/me/kyc/start", headers=headers)
    assert started.status_code == 200
    assert started.json()["session_id"] == "didit-sess-001"
    assert started.json()["kyc_status"] == "pending"

    # Webhook com assinatura inválida -> 401
    event_bytes = json.dumps(
        {"session_id": "didit-sess-001", "vendor_data": user["id"], "status": "Approved"}
    ).encode("utf-8")
    bad_hook = client.post(
        "/api/v1/webhooks/didit",
        content=event_bytes,
        headers={"Content-Type": "application/json", "X-Signature-V2": "assinatura-falsa"},
    )
    assert bad_hook.status_code == 401

    # Webhook com assinatura válida -> marca usuário como verified e gera kyc_commitment
    good_sig = hmac.new(b"whsec_test_123", event_bytes, hashlib.sha256).hexdigest()
    good_hook = client.post(
        "/api/v1/webhooks/didit",
        content=event_bytes,
        headers={"Content-Type": "application/json", "X-Signature-V2": good_sig},
    )
    assert good_hook.status_code == 200
    assert good_hook.json()["status"] == "verified"

    me = client.get("/api/v1/me", headers=headers).json()
    assert me["kyc_status"] == "verified"
    assert me["kyc_verified"] is True

    # Emitir certificado com nome oculto (Candidato), mas comprovando identidade verificada via KYC
    _add_completed_assessment(db_session, user["id"], "kyccertquiz001")
    issued = client.post("/api/v1/assessments/certificate", json={"quizId": "kyccertquiz001", "token": ""}, headers=headers)
    assert issued.status_code == 200
    cert_id = issued.json()["id"]

    verified = client.get(f"/api/v1/verify/{cert_id}")
    assert verified.status_code == 200
    vbody = verified.json()
    assert vbody["valid"] is True
    assert vbody["kyc_verified"] is True
    assert str(vbody["kyc_commitment"]).startswith("kyc:")
    assert vbody["payload"]["name"] == "Candidato"


def test_settings_require_didit_keys_when_enabled() -> None:
    with pytest.raises(ValidationError):
        Settings(didit_enabled=True, didit_api_key="", didit_workflow_id="", didit_webhook_secret="")


def test_download_certificate_pdf_success_404_and_tampered(client: TestClient, db_session: Session) -> None:
    assert client.get("/api/v1/verify/nao-existe/pdf").status_code == 404

    headers, user = _register(client, "ana-pdf@trusttheprompt.dev")
    _add_completed_assessment(db_session, user["id"], "pdfcertquiz001")
    issued = client.post("/api/v1/assessments/certificate", json={"quizId": "pdfcertquiz001", "token": ""}, headers=headers)
    assert issued.status_code == 200
    cert_id = issued.json()["id"]

    pdf_resp = client.get(f"/api/v1/verify/{cert_id}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert f'filename="certificado-{cert_id}.pdf"' in pdf_resp.headers["content-disposition"]
    assert pdf_resp.content.startswith(b"%PDF")
    assert len(pdf_resp.content) > 500

    # Descomprime os streams do PDF para validar que as competências aparecem sem notas numéricas
    streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf_resp.content, flags=re.DOTALL)
    extracted_chunks: list[str] = []
    for raw_stream in streams:
        try:
            extracted_chunks.append(zlib.decompress(raw_stream).decode("latin-1", errors="ignore"))
        except zlib.error:
            extracted_chunks.append(raw_stream.decode("latin-1", errors="ignore"))
    pdf_text = "\n".join(extracted_chunks)
    assert "Arquitetura" in pdf_text
    assert "91/100" not in pdf_text
    assert "Arquitetura: 91" not in pdf_text

    # Certificado adulterado no banco deve ser recusado com 400
    cert = db_session.get(Certificate, cert_id)
    assert cert is not None
    cert.payload = {**cert.payload, "score": 100}
    db_session.add(cert)
    db_session.commit()

    tampered = client.get(f"/api/v1/verify/{cert_id}/pdf")
    assert tampered.status_code == 400

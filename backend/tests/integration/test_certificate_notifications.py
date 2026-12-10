from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from src.config.settings import Settings, get_settings
from src.modules.assessments.application.certificates import sign_payload
from src.modules.assessments.application.notifications import dispatch_expiration_emails
from src.modules.assessments.domain.models import Assessment, Certificate
from src.modules.identity_auth.domain.models import User, UserRole


def _register(client: TestClient, email: str, name: str = "Ana Notif") -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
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


def _add_certificate(
    db_session: Session,
    *,
    user_id: str,
    quiz_id: str,
    track: str = "fullstack",
    valid_until: datetime,
) -> Certificate:
    attempt = Assessment(
        user_id=user_id,
        quiz_id=quiz_id,
        track=track,
        status="completed",
        exam_token="secret",
        finished_at=datetime.now(timezone.utc) - timedelta(days=10),
        final_score=88,
        level="Pleno",
    )
    db_session.add(attempt)
    db_session.flush()
    payload = {"name": "Ana Notif", "score": 88, "track": track, "valid_until": valid_until.isoformat()}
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


def test_me_ignores_far_and_expired_certificates(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-longe@trusttheprompt.dev")
    now = datetime.now(timezone.utc)
    _add_certificate(db_session, user_id=user["id"], quiz_id="notiflonge0001", valid_until=now + timedelta(days=90))
    _add_certificate(db_session, user_id=user["id"], quiz_id="notifvencido01", valid_until=now - timedelta(days=2))

    response = client.get("/api/v1/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["expiring_certificates"] == []


def test_me_lists_expiring_certificates_ordered_by_urgency(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-alerta@trusttheprompt.dev")
    now = datetime.now(timezone.utc)
    cert_30 = _add_certificate(
        db_session,
        user_id=user["id"],
        quiz_id="notif30d000001",
        track="fullstack",
        valid_until=now + timedelta(days=20),
    )
    cert_7 = _add_certificate(
        db_session,
        user_id=user["id"],
        quiz_id="notif7d0000001",
        track="ai",
        valid_until=now + timedelta(days=5),
    )

    response = client.get("/api/v1/me", headers=headers)
    assert response.status_code == 200
    alerts = response.json()["expiring_certificates"]
    assert len(alerts) == 2
    assert alerts[0]["certificate_id"] == cert_7.id
    assert alerts[0]["milestone_days"] == 7
    assert "AI Engineer" in alerts[0]["title"]
    assert alerts[1]["certificate_id"] == cert_30.id
    assert alerts[1]["milestone_days"] == 30
    assert "Full Stack" in alerts[1]["title"]


def test_feature_flag_disables_notifications_cleanly(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers, user = _register(client, "ana-flag@trusttheprompt.dev")
    now = datetime.now(timezone.utc)
    _add_certificate(db_session, user_id=user["id"], quiz_id="notifflag00001", valid_until=now + timedelta(days=5))

    settings = get_settings()
    monkeypatch.setattr(settings, "certificate_notifications_enabled", False)

    response = client.get("/api/v1/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["expiring_certificates"] == []
    assert dispatch_expiration_emails(db_session, now=now) == 0


def test_dispatch_sends_30d_and_7d_emails_once_each(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _headers, user = _register(client, "ana-email@trusttheprompt.dev")
    now = datetime.now(timezone.utc)
    cert = _add_certificate(
        db_session,
        user_id=user["id"],
        quiz_id="notifmail00001",
        valid_until=now + timedelta(days=20),
    )

    sent_messages: list[dict] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self) -> None:
            return None

        def login(self, username: str, password: str) -> None:
            return None

        def send_message(self, msg) -> None:
            sent_messages.append({"to": msg["To"], "subject": msg["Subject"]})

    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_enabled", True)
    monkeypatch.setattr(settings, "smtp_host", "smtp.test.local")
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@trusttheprompt.dev")
    monkeypatch.setattr("src.platform.notifications.email.smtplib.SMTP", FakeSMTP)

    assert dispatch_expiration_emails(db_session, now=now) == 1
    assert dispatch_expiration_emails(db_session, now=now) == 0
    db_session.refresh(cert)
    assert cert.notified_30d_at is not None
    assert cert.notified_7d_at is None
    assert len(sent_messages) == 1

    cert.valid_until = now + timedelta(days=5)
    db_session.add(cert)
    db_session.commit()

    assert dispatch_expiration_emails(db_session, now=now) == 1
    assert dispatch_expiration_emails(db_session, now=now) == 0
    db_session.refresh(cert)
    assert cert.notified_7d_at is not None
    assert len(sent_messages) == 2


def test_dispatch_keeps_unmarked_when_smtp_fails(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _headers, user = _register(client, "ana-falha@trusttheprompt.dev")
    now = datetime.now(timezone.utc)
    cert = _add_certificate(
        db_session,
        user_id=user["id"],
        quiz_id="notiffalha0001",
        valid_until=now + timedelta(days=5),
    )

    def broken_smtp(*args, **kwargs):
        raise OSError("servidor smtp indisponível")

    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_enabled", True)
    monkeypatch.setattr(settings, "smtp_host", "smtp.test.local")
    monkeypatch.setattr(settings, "smtp_from_email", "noreply@trusttheprompt.dev")
    monkeypatch.setattr("src.platform.notifications.email.smtplib.SMTP", broken_smtp)

    assert dispatch_expiration_emails(db_session, now=now) == 0
    db_session.refresh(cert)
    assert cert.notified_7d_at is None


def test_dispatch_endpoint_requires_admin(client: TestClient, db_session: Session) -> None:
    headers_cand, _user_cand = _register(client, "ana-cand-disp@trusttheprompt.dev")
    _headers_admin, user_admin = _register(client, "admin-disp@trusttheprompt.dev")

    assert client.post("/api/v1/notifications/dispatch", headers=headers_cand).status_code == 403

    admin_row = db_session.get(User, user_admin["id"])
    assert admin_row is not None
    admin_row.role = UserRole.ADMIN.value
    db_session.add(admin_row)
    db_session.commit()

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin-disp@trusttheprompt.dev", "password": "StrongPassword123!"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['tokens']['access_token']}"}

    dispatched = client.post("/api/v1/notifications/dispatch", headers=admin_headers)
    assert dispatched.status_code == 200
    assert dispatched.json() == {"emails_sent": 0}


def test_settings_require_smtp_host_and_from_when_enabled() -> None:
    with pytest.raises(ValidationError):
        Settings(smtp_enabled=True, smtp_host="", smtp_from_email="")

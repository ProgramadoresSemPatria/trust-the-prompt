from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.application.certificates import sign_payload
from src.modules.assessments.domain.models import Assessment, Certificate
from src.modules.identity_auth.api.router import get_public_profile
from src.modules.identity_auth.application import profiles as profiles_mod
from src.modules.identity_auth.domain.models import ConsentType, Profile, User, UserConsent

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer\n%%EOF\n"


def _register(client: TestClient, email: str, name: str = "Ana Silva") -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
            "allow_public_certificate_name": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    headers = {"Authorization": f"Bearer {body['tokens']['access_token']}"}
    return headers, body["user"]


def test_me_includes_card_stats_and_joined_at(client: TestClient) -> None:
    headers, user = _register(client, "ana-card@trusttheprompt.dev")
    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["joined_at"]
    assert body["card"]["slug"].startswith("ana-silva")
    assert body["card"]["is_public"] is False
    assert body["stats"]["completed"] == 0
    assert body["stats"]["average"] is None
    assert user["card"]["slug"] == body["card"]["slug"]


def test_slug_must_be_unique(client: TestClient) -> None:
    first_headers, first = _register(client, "ana-slug@trusttheprompt.dev", "Ana Silva")
    second_headers, _second = _register(client, "bruno-slug@trusttheprompt.dev", "Bruno Costa")
    slug = first["card"]["slug"]
    taken = client.patch(
        "/api/v1/me/card",
        json={
            "headline": "Dev",
            "github": "bruno",
            "linkedin": "",
            "contact_email": "",
            "slug": slug,
            "is_public": False,
            "show_contact": False,
        },
        headers=second_headers,
    )
    assert taken.status_code == 409

    ok = client.patch(
        "/api/v1/me/card",
        json={
            "headline": "Pessoa de produto",
            "github": "ana",
            "linkedin": "https://www.linkedin.com/in/ana",
            "contact_email": "ana@publico.dev",
            "slug": "ana-publica",
            "is_public": True,
            "show_contact": True,
        },
        headers=first_headers,
    )
    assert ok.status_code == 200
    assert ok.json()["card"]["slug"] == "ana-publica"
    assert ok.json()["card"]["is_public"] is True


def test_stats_min_max_average(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-stats@trusttheprompt.dev")
    db_session.add_all(
        [
            Assessment(
                user_id=user["id"],
                quiz_id="statsquizlow01",
                track="fullstack",
                status="completed",
                exam_token="secret",
                finished_at=datetime.now(timezone.utc) - timedelta(days=2),
                final_score=40,
                level="Júnior",
            ),
            Assessment(
                user_id=user["id"],
                quiz_id="statsquizhigh1",
                track="data",
                status="completed",
                exam_token="secret",
                finished_at=datetime.now(timezone.utc) - timedelta(days=1),
                final_score=80,
                level="Pleno",
            ),
            Assessment(
                user_id=user["id"],
                quiz_id="statsquizopen1",
                track="ai",
                status="in_progress",
                exam_token="secret",
            ),
        ]
    )
    db_session.commit()
    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    stats = me.json()["stats"]
    assert stats["completed"] == 2
    assert stats["average"] == 60
    assert stats["highest"] == 80
    assert stats["lowest"] == 40


def test_private_profile_is_404(client: TestClient) -> None:
    headers, user = _register(client, "ana-private@trusttheprompt.dev")
    slug = user["card"]["slug"]
    hidden = client.get(f"/api/v1/u/{slug}")
    assert hidden.status_code == 404

    client.patch(
        "/api/v1/me/card",
        json={
            "headline": "Dev",
            "github": "",
            "linkedin": "",
            "contact_email": "",
            "slug": slug,
            "is_public": True,
            "show_contact": False,
        },
        headers=headers,
    )
    shown = client.get(f"/api/v1/u/{slug}")
    assert shown.status_code == 200
    body = shown.json()
    assert body["name"] == "Ana Silva"
    assert "email" not in body
    assert body["contact_email"] == ""


def test_files_only_when_public(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(profiles_mod, "UPLOADS", tmp_path)
    headers, user = _register(client, "ana-files@trusttheprompt.dev")
    slug = user["card"]["slug"]

    avatar = client.post("/api/v1/me/avatar", files={"file": ("foto.png", PNG, "image/png")}, headers=headers)
    assert avatar.status_code == 200
    assert avatar.json()["card"]["has_avatar"] is True

    cv = client.post("/api/v1/me/cv", files={"file": ("cv.pdf", PDF, "application/pdf")}, headers=headers)
    assert cv.status_code == 200
    assert cv.json()["card"]["has_cv"] is True

    mine = client.get("/api/v1/me/avatar", headers=headers)
    assert mine.status_code == 200
    assert mine.content[:8] == b"\x89PNG\r\n\x1a\n"

    assert client.get(f"/api/v1/u/{slug}/avatar").status_code == 404
    assert client.get(f"/api/v1/u/{slug}/cv").status_code == 404

    client.patch(
        "/api/v1/me/card",
        json={
            "headline": "",
            "github": "",
            "linkedin": "",
            "contact_email": "",
            "slug": slug,
            "is_public": True,
            "show_contact": False,
        },
        headers=headers,
    )
    public_avatar = client.get(f"/api/v1/u/{slug}/avatar")
    assert public_avatar.status_code == 200
    public_cv = client.get(f"/api/v1/u/{slug}/cv")
    assert public_cv.status_code == 200
    assert public_cv.content.startswith(b"%PDF")


def test_delete_avatar_and_cv(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(profiles_mod, "UPLOADS", tmp_path)
    headers, _user = _register(client, "ana-apaga@trusttheprompt.dev")
    assert client.post("/api/v1/me/avatar", files={"file": ("foto.png", PNG, "image/png")}, headers=headers).status_code == 200
    assert client.post("/api/v1/me/cv", files={"file": ("cv.pdf", PDF, "application/pdf")}, headers=headers).status_code == 200

    gone_photo = client.delete("/api/v1/me/avatar", headers=headers)
    assert gone_photo.status_code == 200
    assert gone_photo.json()["card"]["has_avatar"] is False
    assert client.get("/api/v1/me/avatar", headers=headers).status_code == 404

    gone_cv = client.delete("/api/v1/me/cv", headers=headers)
    assert gone_cv.status_code == 200
    assert gone_cv.json()["card"]["has_cv"] is False
    assert client.get("/api/v1/me/cv", headers=headers).status_code == 404


def test_public_name_follows_certificate_consent(client: TestClient) -> None:
    headers, user = _register(client, "ana-anon@trusttheprompt.dev")
    slug = "ana-anonima"
    client.patch(
        "/api/v1/me/card",
        json={
            "headline": "Dev",
            "github": "",
            "linkedin": "",
            "contact_email": "ana@publico.dev",
            "slug": slug,
            "is_public": True,
            "show_contact": True,
        },
        headers=headers,
    )
    off = client.patch("/api/v1/me/consents", json={"allow_public_certificate_name": False}, headers=headers)
    assert off.status_code == 200
    public = client.get(f"/api/v1/u/{slug}")
    assert public.status_code == 200
    assert public.json()["name"] == "Candidato"
    assert public.json()["contact_email"] == "ana@publico.dev"
    assert public.json()["show_contact"] is True


def test_named_certificate_hidden_when_consent_off(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-cert@trusttheprompt.dev")
    slug = user["card"]["slug"]
    row = Assessment(
        user_id=user["id"],
        quiz_id="namedcertquiz1",
        track="fullstack",
        status="completed",
        exam_token="secret",
        finished_at=datetime.now(timezone.utc),
        final_score=80,
        level="Pleno",
    )
    db_session.add(row)
    db_session.flush()
    payload = {"name": "Ana Silva", "score": 80, "track": "fullstack"}
    digest, signature = sign_payload(payload)
    db_session.add(
        Certificate(
            assessment_id=row.id,
            payload=payload,
            payload_hash=digest,
            signature=signature,
        )
    )
    db_session.commit()
    client.patch(
        "/api/v1/me/card",
        json={
            "headline": "Dev",
            "github": "ana",
            "linkedin": "",
            "contact_email": "",
            "slug": slug,
            "is_public": True,
            "show_contact": False,
        },
        headers=headers,
    )
    client.patch("/api/v1/me/consents", json={"allow_public_certificate_name": False}, headers=headers)
    public = client.get(f"/api/v1/u/{slug}")
    assert public.status_code == 200
    assert public.json()["name"] == "Candidato"
    assert public.json()["stats"]["certificates"] == []


def test_github_rejects_foreign_host(client: TestClient) -> None:
    headers, user = _register(client, "ana-link@trusttheprompt.dev")
    bad = client.patch(
        "/api/v1/me/card",
        json={
            "headline": "",
            "github": "https://evil.example/ana",
            "linkedin": "",
            "contact_email": "",
            "slug": user["card"]["slug"],
            "is_public": False,
            "show_contact": False,
        },
        headers=headers,
    )
    assert bad.status_code == 422


def _publish(client: TestClient, headers: dict, user: dict, headline: str = "Dev") -> None:
    response = client.patch(
        "/api/v1/me/card",
        json={
            "headline": headline,
            "github": "",
            "linkedin": "",
            "contact_email": "",
            "slug": user["card"]["slug"],
            "is_public": True,
            "show_contact": False,
        },
        headers=headers,
    )
    assert response.status_code == 200


def test_public_profile_includes_certificate_dates_and_statuses(db_session: Session) -> None:
    user = User(
        full_name="Ana Pública",
        email="ana-public-certs@trusttheprompt.dev",
        password_hash="not-used-by-this-test",
    )
    db_session.add(user)
    db_session.flush()
    slug = "ana-public-certs"
    db_session.add(
        Profile(
            user_id=user.id,
            slug=slug,
            headline="Dev",
            is_public=True,
        )
    )
    db_session.add(
        UserConsent(
            user_id=user.id,
            consent_type=ConsentType.PUBLIC_CERTIFICATE_NAME.value,
            policy_version="1.0",
        )
    )
    now = datetime.now(timezone.utc)

    certificates = []
    for quiz_id, expires_at in (
        ("publicvalidquiz01", now + timedelta(days=30)),
        ("publicexpiredquiz1", now - timedelta(days=1)),
    ):
        assessment = Assessment(
            user_id=user.id,
            quiz_id=quiz_id,
            track="fullstack",
            status="completed",
            exam_token="secret",
            finished_at=now,
            final_score=85,
            level="Sênior",
        )
        db_session.add(assessment)
        db_session.flush()
        payload = {
            "name": "Ana Pública",
            "score": 85,
            "track": "fullstack",
            "issued_at": (now - timedelta(days=10)).isoformat(),
            "valid_until": expires_at.isoformat(),
        }
        payload_hash, signature = sign_payload(payload)
        certificate = Certificate(
            assessment_id=assessment.id,
            payload=payload,
            payload_hash=payload_hash,
            signature=signature,
            valid_until=expires_at,
        )
        db_session.add(certificate)
        certificates.append((certificate, expires_at))
    db_session.commit()

    response = get_public_profile(slug, db_session)
    body = response.model_dump(mode="json")
    public_certs = {item["id"]: item for item in body["stats"]["certificates"]}
    for certificate, expires_at in certificates:
        item = public_certs[certificate.id]
        assert item["issued_at"].startswith((now - timedelta(days=10)).date().isoformat())
        assert item["valid_until"].startswith(expires_at.date().isoformat())
        assert item["status"] == ("expired" if expires_at < now else "valid")
        assert "payload_hash" not in item
        assert "signature" not in item
    assert user.id not in str(body)


def test_ranking_lists_public_completed_only(client: TestClient, db_session: Session) -> None:
    first_headers, first = _register(client, "ana-rank@trusttheprompt.dev", "Ana Rank")
    second_headers, second = _register(client, "bruno-rank@trusttheprompt.dev", "Bruno Rank")
    hidden_headers, hidden = _register(client, "carla-rank@trusttheprompt.dev", "Carla Rank")
    _publish(client, first_headers, first, "Pessoa de produto")
    _publish(client, second_headers, second, "Backend")
    db_session.add_all(
        [
            Assessment(
                user_id=first["id"],
                quiz_id="rankquizana001",
                track="fullstack",
                status="completed",
                exam_token="secret",
                final_score=40,
                level="Júnior",
            ),
            Assessment(
                user_id=second["id"],
                quiz_id="rankquizbruno01",
                track="data",
                status="completed",
                exam_token="secret",
                final_score=88,
                level="Sênior",
            ),
            Assessment(
                user_id=hidden["id"],
                quiz_id="rankquizcarla01",
                track="ai",
                status="completed",
                exam_token="secret",
                final_score=99,
                level="Tech lead",
            ),
            Assessment(
                user_id=first["id"],
                quiz_id="rankquizanaopen",
                track="fullstack",
                status="in_progress",
                exam_token="secret",
            ),
        ]
    )
    db_session.commit()

    fullstack = client.get("/api/v1/ranking")
    assert fullstack.status_code == 200
    body = fullstack.json()
    assert body["track"] == "fullstack"
    assert body["ranked"] == 1
    assert body["completed"] == 1
    assert body["pending"] == 1
    slugs = [item["slug"] for item in body["entries"]]
    assert first["card"]["slug"] in slugs
    assert second["card"]["slug"] not in slugs
    assert hidden["card"]["slug"] not in slugs
    assert body["entries"][0]["highest"] == 40
    assert body["entries"][0]["name"] == "Ana Rank"
    assert body["entries"][0]["initials"] == "AR"

    data = client.get("/api/v1/ranking?track=data")
    assert data.status_code == 200
    entries = data.json()["entries"]
    assert data.json()["track"] == "data"
    assert data.json()["ranked"] == 1
    assert entries[0]["slug"] == second["card"]["slug"]
    assert entries[0]["highest"] == 88
    assert entries[0]["name"] == "Bruno Rank"

    ai = client.get("/api/v1/ranking?track=ai")
    assert ai.status_code == 200
    assert hidden["card"]["slug"] not in [item["slug"] for item in ai.json()["entries"]]

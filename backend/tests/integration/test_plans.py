from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.domain.models import Assessment


def _register(client: TestClient, email: str) -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Plano",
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
    return {"Authorization": f"Bearer {body['tokens']['access_token']}"}, body["user"]


def test_catalog_lists_free_and_member(client: TestClient) -> None:
    response = client.get("/api/v1/plans")
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["plans"]]
    assert ids == ["free", "member"]
    methods = [item["id"] for item in response.json()["methods"]]
    assert "pix" in methods and "credit" in methods and "boleto" in methods


def test_new_account_is_free(client: TestClient) -> None:
    headers, user = _register(client, "ana-free@trusttheprompt.dev")
    assert user["plan"] == "free"
    assert user["wait_days"] == 30
    assert user["has_study_path"] is False
    me = client.get("/api/v1/me", headers=headers)
    assert me.json()["plan"] == "free"


def test_checkout_member_with_pix_year(client: TestClient) -> None:
    headers, _user = _register(client, "ana-pix@trusttheprompt.dev")
    paid = client.post("/api/v1/me/plan", json={"interval": "year", "method": "pix"}, headers=headers)
    assert paid.status_code == 200
    body = paid.json()
    assert body["plan"] == "member"
    assert body["plan_interval"] == "year"
    assert body["wait_days"] == 10
    assert body["has_study_path"] is True
    assert body["plan_renews_at"]


def test_checkout_rejects_unknown_method(client: TestClient) -> None:
    headers, _user = _register(client, "ana-badpay@trusttheprompt.dev")
    bad = client.post("/api/v1/me/plan", json={"interval": "month", "method": "cheque"}, headers=headers)
    assert bad.status_code == 400


def test_free_locked_after_one_day_member_opens_after_eleven(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-wait@trusttheprompt.dev")
    db_session.add(
        Assessment(
            user_id=user["id"],
            quiz_id="planwaitquiz01",
            track="fullstack",
            status="completed",
            exam_token="secret",
            finished_at=datetime.now(timezone.utc) - timedelta(days=11),
            final_score=70,
            level="Pleno",
        )
    )
    db_session.commit()
    locked = client.post(
        "/api/v1/assessments",
        json={"area": "fullstack", "languages": ["Python"]},
        headers=headers,
    )
    assert locked.status_code == 409
    assert locked.json()["detail"]["wait_days"] == 30
    listed = client.get("/api/v1/assessments", headers=headers)
    assert listed.json()["wait_days"] == 30
    assert listed.json()["locks"]

    client.post("/api/v1/me/plan", json={"interval": "month", "method": "credit"}, headers=headers)
    member = client.get("/api/v1/assessments", headers=headers)
    assert member.json()["wait_days"] == 10
    assert member.json()["has_study_path"] is True
    assert member.json()["locks"] == {}

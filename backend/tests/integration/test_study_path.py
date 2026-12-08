from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from src.modules.assessments.domain.models import Assessment

AREAS = [
    {"name": "Arquitetura", "score": 38},
    {"name": "API e contrato", "score": 42},
    {"name": "Testes", "score": 50},
    {"name": "Segurança", "score": 44},
    {"name": "Código e legibilidade", "score": 80},
    {"name": "Comunicação técnica", "score": 72},
]


def _register(client: TestClient, email: str) -> tuple[dict, dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ana Trilha",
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


def _member(client: TestClient, headers: dict) -> None:
    paid = client.post("/api/v1/me/plan", json={"interval": "month", "method": "pix"}, headers=headers)
    assert paid.status_code == 200
    assert paid.json()["plan"] == "member"


def _exam(db_session: Session, user_id: str, quiz: str = "studyquiz00001") -> None:
    db_session.add(
        Assessment(
            user_id=user_id,
            quiz_id=quiz,
            track="fullstack",
            status="completed",
            exam_token="secret",
            finished_at=datetime.now(timezone.utc),
            final_score=52,
            level="Júnior",
            competency_scores={"areas": AREAS, "average": 52, "level": "Júnior"},
        )
    )
    db_session.commit()


def test_free_cannot_read_trail(client: TestClient) -> None:
    headers, _user = _register(client, "ana-free-trilha@trusttheprompt.dev")
    blocked = client.get("/api/v1/study-trail", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "member_required"
    status = client.get("/api/v1/study-trail/status", headers=headers)
    assert status.status_code == 200
    assert status.json()["state"] == "paywall"


def test_member_without_exam_is_oriented(client: TestClient) -> None:
    headers, _user = _register(client, "ana-sem-prova@trusttheprompt.dev")
    _member(client, headers)
    status = client.get("/api/v1/study-trail/status", headers=headers)
    assert status.json()["state"] == "need_exam"
    missing = client.get("/api/v1/study-trail", headers=headers)
    assert missing.status_code == 409
    assert missing.json()["detail"]["code"] == "need_exam"


def test_member_gets_catalog_only_trail_and_checkpoint_gate(client: TestClient, db_session: Session) -> None:
    headers, user = _register(client, "ana-membro-trilha@trusttheprompt.dev")
    _member(client, headers)
    _exam(db_session, user["id"])
    trail = client.get("/api/v1/study-trail", headers=headers)
    assert trail.status_code == 200
    body = trail.json()
    assert body["modules"]
    assert body["progress"] == 0
    learn = [item for item in body["modules"] if item["kind"] == "learn"]
    assert learn[0]["status"] != "locked"
    assert learn[1]["status"] == "locked"
    assert learn[0]["steps"][0]["locked"] is False
    assert learn[0]["steps"][1]["locked"] is True
    slugs = [step["resource_slug"] for module in body["modules"] for step in module["steps"]]
    assert slugs
    checkpoint = next(step for step in learn[0]["steps"] if step["type"] == "checkpoint")
    for step in learn[0]["steps"]:
        if step["type"] == "checkpoint":
            continue
        done = client.post("/api/v1/study-trail/steps/complete", json={"step_id": step["id"]}, headers=headers)
        assert done.status_code == 200
    resource = client.get(f"/api/v1/study-trail/resources/{checkpoint['resource_slug']}", headers=headers)
    assert resource.status_code == 200
    assert "answer" not in str(resource.json().get("extra"))
    fail = client.post(
        "/api/v1/study-trail/checkpoint",
        json={"step_id": checkpoint["id"], "answers": [0, 0, 0]},
        headers=headers,
    )
    assert fail.status_code == 200
    assert fail.json()["checkpoint"]["passed"] is False
    still = client.get("/api/v1/study-trail", headers=headers)
    learn_after = [item for item in still.json()["modules"] if item["kind"] == "learn"]
    assert learn_after[1]["status"] == "locked"
    assert any(step["type"] == "reinforce" for step in learn_after[0]["steps"])
    ok = client.post(
        "/api/v1/study-trail/checkpoint",
        json={"step_id": checkpoint["id"], "answers": [1, 1, 1]},
        headers=headers,
    )
    assert ok.json()["checkpoint"]["passed"] is True
    opened = client.get("/api/v1/study-trail", headers=headers)
    learn_open = [item for item in opened.json()["modules"] if item["kind"] == "learn"]
    assert learn_open[1]["status"] != "locked"

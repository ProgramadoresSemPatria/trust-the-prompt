from fastapi.testclient import TestClient

from src.modules.assessments.application.certificates import sign_payload, verify_signature
from src.modules.assessments.engine import catalog_slug, exam_slug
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

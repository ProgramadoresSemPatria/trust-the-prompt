from fastapi.testclient import TestClient


def test_healthcheck(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_tracks_catalog_has_three_tracks_with_competencies_and_rubrics(client: TestClient) -> None:
    response = client.get("/api/v1/tracks")
    assert response.status_code == 200
    tracks = response.json()
    slugs = {t["slug"] for t in tracks}
    assert slugs == {"fullstack", "data", "ai"}

    for slug in slugs:
        detail_resp = client.get(f"/api/v1/tracks/{slug}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert detail["certificate_validity_days"] == 180
        assert len(detail["competencies"]) == 6
        assert detail["active_scoring_policy"] is not None
        assert len(detail["active_rubrics"]) == 3


def test_register_requires_mandatory_lgpd_consents(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Maria Silva",
            "email": "maria@trusttheprompt.dev",
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": False,
            "accept_ai_processing": True,
        },
    )
    assert response.status_code == 422


def test_full_auth_flow_register_login_refresh_and_me(client: TestClient) -> None:
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "João Desenvolvedor",
            "email": "joao@trusttheprompt.dev",
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
            "allow_public_certificate_name": True,
        },
    )
    assert register_resp.status_code == 201
    reg_body = register_resp.json()
    assert reg_body["user"]["email"] == "joao@trusttheprompt.dev"
    assert reg_body["user"]["role"] == "CANDIDATE"
    consent_types = {c["consent_type"] for c in reg_body["user"]["consents"]}
    assert consent_types == {"TERMS", "PRIVACY_LGPD", "AI_PROCESSING", "PUBLIC_CERTIFICATE_NAME"}

    # Duplicidade de e-mail deve retornar 409
    dup_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Outro Nome",
            "email": "JOAO@trusttheprompt.dev",
            "password": "StrongPassword123!",
            "accept_terms": True,
            "accept_privacy_lgpd": True,
            "accept_ai_processing": True,
        },
    )
    assert dup_resp.status_code == 409

    # Acesso sem token deve retornar 401
    unauth_me = client.get("/api/v1/me")
    assert unauth_me.status_code == 401

    # Acesso autenticado ao /me
    access_token = reg_body["tokens"]["access_token"]
    me_resp = client.get("/api/v1/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "joao@trusttheprompt.dev"

    # Login com senha correta
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "joao@trusttheprompt.dev", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    refresh_token = login_resp.json()["tokens"]["refresh_token"]

    # Refresh token gera novo par de tokens; refresh token não pode ser usado como access token
    wrong_use = client.get("/api/v1/me", headers={"Authorization": f"Bearer {refresh_token}"})
    assert wrong_use.status_code == 401

    refresh_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_resp.status_code == 200
    assert "access_token" in refresh_resp.json()

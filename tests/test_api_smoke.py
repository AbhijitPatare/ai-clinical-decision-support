"""
Basic smoke tests. Run with: pytest
Note: requires a running Postgres + Qdrant (see docker-compose.yml) and
a valid OPENAI_API_KEY in .env for the full suite; test_health_check
runs standalone.
"""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_health_check():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_register_and_login():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        register_payload = {
            "email": "test.clinician@example.com",
            "full_name": "Test Clinician",
            "password": "SecurePass123!",
            "role": "clinician",
        }
        reg_response = await client.post("/api/v1/auth/register", json=register_payload)
        assert reg_response.status_code in (201, 400)  # 400 if already exists from a prior run

        login_response = await client.post(
            "/api/v1/auth/login",
            json={"email": register_payload["email"], "password": register_payload["password"]},
        )
        assert login_response.status_code == 200
        body = login_response.json()
        assert "access_token" in body
        assert "refresh_token" in body


@pytest.mark.asyncio
async def test_login_invalid_credentials():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": "wrongpassword"},
        )
    assert response.status_code == 401

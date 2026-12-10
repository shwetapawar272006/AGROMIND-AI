import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["app"] == "AgroMind AI"


def test_register_login_and_rbac():
    email = "phase1_test_farmer@agromind.in"
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Phase1 Farmer",
            "password": "TestPassword123",
            "role": "farmer",
            "state": "Karnataka",
            "district": "Mandya",
        },
    )
    if reg.status_code == 409:
        login = client.post("/api/auth/login", json={"email": email, "password": "TestPassword123"})
        assert login.status_code == 200
        token = login.json()["access_token"]
    else:
        assert reg.status_code == 201
        token = reg.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "farmer"

    # Farmer cannot access admin analytics
    forbidden = client.get("/api/admin/analytics", headers={"Authorization": f"Bearer {token}"})
    assert forbidden.status_code == 403

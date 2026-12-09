import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from fastapi.testclient import TestClient
from app.main import app


def test_root_endpoint():
    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        assert "Auto Dealer Vehicle Service Tracker" in res.text


def test_health_endpoint():
    with TestClient(app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json()["status"] == "healthy"


def test_create_and_fetch_booking():
    with TestClient(app) as client:
        payload = {
            "vehicle_reg": "ka01mj2026",
            "owner_name": "Priya Nair",
            "service_type": "Brake Pad Replacement",
        }
        create_res = client.post("/bookings", json=payload)
        assert create_res.status_code == 201
        data = create_res.json()
        assert data["vehicle_reg"] == "KA01MJ2026"
        assert data["status"] == "SCHEDULED"

        list_res = client.get("/bookings?vehicle_reg=KA01MJ2026")
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1
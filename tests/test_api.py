import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import get_service
from app.services.device_service import DeviceService


@pytest.fixture
def client():
    service = DeviceService(InMemoryDeviceRepository())
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_endpoints_and_transition(client):
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.post("/devices", json=device).status_code == 409
    assert client.get("/devices").json() == [device]
    assert client.get("/devices/RTR-101").json() == device
    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404


@pytest.mark.parametrize(
    "field,value",
    [("ip_address", "2001:db8::1"), ("ip_address", "invalid"),
     ("device_type", "desktop"), ("status", "unknown")],
)
def test_invalid_device_returns_422(client, field, value):
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        field: value,
    }
    assert client.post("/devices", json=device).status_code == 422


def test_openapi_documents_routes_and_errors(client):
    schema = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in schema["paths"].values()) == 8
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]


def test_summary_and_probe(client):
    router = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }
    switch = {
        **router,
        "device_id": "SW-102",
        "name": "Floor Switch",
        "device_type": "switch",
        "ip_address": "192.168.10.2",
    }

    assert client.post("/devices", json=router).status_code == 201
    assert client.post("/devices", json=switch).status_code == 201
    assert client.get("/devices/summary").json() == {
        "total_devices": 2,
        "online_count": 2,
        "offline_count": 0,
        "device_types": ["router", "switch"],
    }

    assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 200
    assert len(client.get("/alerts").json()) == 1

    probe = client.get("/devices/RTR-101/probe")
    assert probe.status_code == 200
    assert probe.json() == {"device_id": "RTR-101", "reachable": True, "simulated": True}
    assert client.get("/devices/RTR-101").json()["status"] == "offline"
    assert len(client.get("/alerts").json()) == 1


def test_invalid_list_pagination_returns_422(client):
    assert client.get("/devices?limit=0").status_code == 422
    assert client.get("/devices?limit=101").status_code == 422
    assert client.get("/devices?offset=-1").status_code == 422
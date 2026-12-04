import asyncio

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


def make_service():
    return DeviceService(InMemoryDeviceRepository())


def make_device(device_id: str, device_type: str = "router", status: str = "online"):
    return DeviceCreate(
        device_id=device_id,
        name=f"Device {device_id}",
        device_type=device_type,
        ip_address="192.168.10.1",
        status=status,
    )


def test_empty_device_summary():
    summary = make_service().get_device_summary()
    assert summary.total_devices == 0
    assert summary.online_count == 0
    assert summary.offline_count == 0
    assert summary.device_types == []


def test_populated_summary_uses_unique_sorted_types():
    service = make_service()
    service.register(make_device("RTR-101", "router"))
    service.register(make_device("RTR-102", "router"))
    service.register(make_device("SW-102", "switch", "offline"))

    summary = service.get_device_summary()
    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_duplicate_and_missing_domain_exceptions():
    service = make_service()
    device = make_device("RTR-101")
    service.register(device)

    try:
        service.register(device)
        assert False, "Expected DeviceAlreadyExistsError"
    except DeviceAlreadyExistsError:
        pass

    try:
        service.get_device("missing")
        assert False, "Expected DeviceNotFoundError"
    except DeviceNotFoundError:
        pass


def test_simulated_probe():
    result = asyncio.run(simulate_device_probe("RTR-101"))
    assert result == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }

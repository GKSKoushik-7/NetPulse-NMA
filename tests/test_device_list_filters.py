import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import DeviceService


@pytest.fixture
def service():
    service = DeviceService(InMemoryDeviceRepository())
    devices = [
        DeviceCreate(device_id="SW-2", name="Cisco Switch", device_type="switch", ip_address="10.0.0.2", status="offline"),
        DeviceCreate(device_id="RTR-1", name="Cisco Router", device_type="router", ip_address="192.168.0.1", status="online"),
        DeviceCreate(device_id="SRV-3", name="Monitoring Server", device_type="server", ip_address="172.16.0.3", status="online"),
    ]
    for device in devices:
        service.register(device)
    return service


def test_status_device_type_search_and_sort(service):
    devices = service.list(status="offline")
    assert [device.device_id for device in devices] == ["SW-2"]

    devices = service.list(device_type="router")
    assert [device.device_id for device in devices] == ["RTR-1"]

    devices = service.list(search="cisco")
    assert [device.device_id for device in devices] == ["RTR-1", "SW-2"]


def test_limit_offset_and_sorted_pagination(service):
    assert [device.device_id for device in service.list(limit=2, offset=1)] == ["SRV-3", "SW-2"]


def test_offset_without_limit_uses_all_matching_records(service):
    devices = service.list(offset=1)
    assert [device.device_id for device in devices] == ["SRV-3", "SW-2"]

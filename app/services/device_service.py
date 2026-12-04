from __future__ import annotations

from app.events import create_offline_alert
import structlog
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
)
from app.repositories.contracts import DeviceRepository


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self.repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        registered = self.repository.add_device(DeviceResponse(**device.model_dump()))
        structlog.get_logger("netpulse.service").info(
            "device_registered",
            device_id=registered.device_id,
        )
        return registered

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        devices = self.repository.list_devices()

        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [device for device in devices if device.device_type == device_type]
        if search:
            needle = search.casefold()
            devices = [
                device
                for device in devices
                if needle in device.device_id.casefold()
                or needle in device.name.casefold()
                or needle in device.device_type.casefold()
                or needle in str(device.ip_address).casefold()
            ]

        devices.sort(key=lambda device: device.device_id)
        effective_limit = limit if limit is not None else (100 if offset > 0 else None)
        if effective_limit is None:
            return devices[offset:]
        return devices[offset:offset + effective_limit]

    def get(self, device_id: str) -> DeviceResponse:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def get_device(self, device_id: str) -> DeviceResponse:
        return self.get(device_id)

    def get_device_summary(self) -> DeviceSummary:
        devices = self.repository.list_devices()
        device_types = {device.device_type for device in devices}
        return DeviceSummary(
            total_devices=len(devices),
            online_count=sum(device.status == "online" for device in devices),
            offline_count=sum(device.status == "offline" for device in devices),
            device_types=sorted(device_types),
        )

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        previous = self.get(device_id)
        updated = self.repository.update_status(device_id, status)
        if updated is None:
            raise DeviceNotFoundError(device_id)
        if previous.status == "online" and updated.status == "offline":
            create_offline_alert(self.repository, device_id)
        return updated

    def list_alerts(self) -> list[AlertResponse]:
        return self.repository.list_alerts()
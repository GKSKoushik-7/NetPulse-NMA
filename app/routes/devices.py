from fastapi import APIRouter, Depends, Query, status
import structlog

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceStatus,
    DeviceType,
    DeviceResponse,
    DeviceSummary,
    ProbeResponse,
    StatusUpdate,
)
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter()


def get_service(session: Session = Depends(get_session, scope="function")) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
)
def register_device(device: DeviceCreate, service: DeviceService = Depends(get_service)):
    logger = structlog.get_logger("netpulse.route")
    logger.info("device_registration_requested", device_id=device.device_id)
    return service.register(device)


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(
    status: DeviceStatus | None = Query(default=None),
    device_type: DeviceType | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    service: DeviceService = Depends(get_service),
):
    return service.list(status=status, device_type=device_type, search=search, limit=limit, offset=offset)


@router.get("/devices/summary", response_model=DeviceSummary)
def get_device_summary(service: DeviceService = Depends(get_service)):
    return service.get_device_summary()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def get_device(device_id: str, service: DeviceService = Depends(get_service)):
    return service.get(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def update_device_status(
    device_id: str, update: StatusUpdate, service: DeviceService = Depends(get_service)
):
    updated = service.update_status(device_id, update.status)
    structlog.get_logger("netpulse.route").info(
        "device_status_changed",
        device_id=device_id,
        status=updated.status,
    )
    return updated


@router.get(
    "/devices/{device_id}/probe",
    response_model=ProbeResponse,
    responses={404: {"description": "Device not found"}},
)
async def probe_device(device_id: str, service: DeviceService = Depends(get_service)):
    service.get_device(device_id)
    return await simulate_device_probe(device_id)


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: DeviceService = Depends(get_service)):
    return service.list_alerts()


@router.get("/health", response_model=dict[str, str])
def health():
    return {"status": "ok"}
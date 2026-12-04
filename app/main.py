from fastapi import FastAPI
from fastapi.responses import JSONResponse
import structlog

from app.db.database import engine
from app.db.models import Base
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError
from app.logging_config import configure_logging
from app.middleware.request_id import request_id_middleware


configure_logging()
Base.metadata.create_all(bind=engine)

app = FastAPI(title="NetPulse", description="A persistent SQLite device-monitoring API")
app.middleware("http")(request_id_middleware)


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(request, error: DeviceAlreadyExistsError):
    structlog.get_logger("netpulse.error").warning(
        "device_already_exists",
        error_type="DeviceAlreadyExistsError",
        device_id=str(error),
    )
    return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request, error: DeviceNotFoundError):
    structlog.get_logger("netpulse.error").warning(
        "device_not_found",
        error_type="DeviceNotFoundError",
        device_id=str(error),
    )
    return JSONResponse(status_code=404, content={"detail": "Device not found"})


app.include_router(router)
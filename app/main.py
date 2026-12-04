from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.db.database import engine
from app.db.models import Base
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


Base.metadata.create_all(bind=engine)

app = FastAPI(title="NetPulse", description="A persistent SQLite device-monitoring API")


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(request, error: DeviceAlreadyExistsError):
    return JSONResponse(status_code=409, content={"detail": "Device ID already exists"})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request, error: DeviceNotFoundError):
    return JSONResponse(status_code=404, content={"detail": "Device not found"})


app.include_router(router)
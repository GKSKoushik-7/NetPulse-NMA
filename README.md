# NetPulse

A small FastAPI network monitoring architecture exercise. Device and alert data persist in the local SQLite database `netpulse.db`; it does not connect to real devices or an external database.

Registered devices and alerts are stored in `netpulse.db` and survive a Uvicorn restart.

## Setup and run

From the NetPulse project root on Linux or macOS:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. In VS Code, open the NetPulse folder and select the `.venv` Python interpreter. Open http://127.0.0.1:8000/docs for Swagger UI or http://127.0.0.1:8000/openapi.json for the generated contract.

Run the isolated tests from the project root:

```sh
python -m pytest -q
```

For the Hands-on 5 dashboard, seed the SQLite demo devices, keep Uvicorn running on port 8000, and start Vite in a second terminal:

```sh
python scripts/seed_devices.py
python scripts/seed_devices.py
python -m uvicorn app.main:app --reload

cd frontend
npm install
npm run build
npm run dev
```

The seed identifies demo rows by name or IP address and skips duplicates. The React dashboard fetches `/api/devices`; Vite proxies that path to FastAPI. It displays total, online and offline counts plus the device inventory table.

## Swagger walkthrough

Restart the server for a clean state. In `/docs`, use **Try it out** on `POST /devices` and submit:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. Run `PATCH /devices/{device_id}/status` with `RTR-101` and `{"status":"offline"}`; expect 200 and the offline status. Run `GET /alerts` to see one alert. Repeat the PATCH and GET; the alert count remains one. Re-registering the same ID returns 409. If the ID already exists, restart the server or use another ID such as `RTR-102`.

## Architecture and runtime

- Routes validate requests through Pydantic models and call `DeviceService`.
- `DeviceService` owns duplicate, missing-device, summary, and online-to-offline alert rules.
- `SQLAlchemyDeviceRepository` converts ORM rows to and from the existing Pydantic response models.
- Each request receives one SQLAlchemy `Session`. Successful requests commit once; exceptions roll back and close the session.

Uvicorn is the ASGI server and `app.main:app` is the FastAPI ASGI application. ASGI supports async endpoints, including the non-mutating simulated probe. A synchronous SQLAlchemy lookup may block the async event loop, so this small lab accepts that trade-off; production code could move database work to sync route handlers or worker threads. WSGI is the older synchronous Python web interface that ASGI extends for async operation.

## Structured logging and tracing

NetPulse writes application events as one JSON object per line. Use `request_id` to correlate every event for one HTTP response, and use `device_id` to identify the device operation. A supplied `X-Request-ID` is returned only when it contains 1-64 letters, numbers, underscores or hyphens; otherwise a UUID is generated.

Example fields:

```json
{"event":"device_status_changed","level":"info","timestamp":"2026-12-04T00:00:00Z","request_id":"lab-trace-401","device_id":"RTR-401","status":"offline"}
```

Use `INFO` for normal workflow events, `WARNING` for handled 404/409 errors, and `ERROR` for unexpected failures. Logs contain event names and safe identifiers only. Request bodies, query strings, passwords, tokens, API keys and authorization values must not be logged. Exact sensitive field names are masked as `***` by a final safety-net processor.
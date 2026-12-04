# NetPulse

A small, in-memory network monitoring architecture exercise. It does not ping devices or persist data.

All registered devices and alerts are stored only in the running server process. Restarting Uvicorn resets this data completely.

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

## Architecture

- Routes validate requests through models, call the service, and translate business errors into HTTP responses.
- The service enforces duplicate and missing-device rules and detects online-to-offline transitions.
- The repository owns the instance-level device dictionary and alert list, returning copies to callers.
- The event function builds a UTC alert and saves it through the repository.

FastAPI generates `/openapi.json` from route declarations and Pydantic models, including examples and response codes; Swagger UI displays that contract. The layers run together as one deployable modular monolith. A future database repository can implement the same methods and be injected into the service without changing its business rules. In-memory data is shared across requests in one process and is lost on restart; separate server processes do not share state. This is a learning exercise, not a production monitoring system.
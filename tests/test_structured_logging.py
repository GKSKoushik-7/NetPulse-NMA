import io
import json
import logging
import re

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.database import get_session
from app.db.models import AlertRow, Base
from app.logging_config import redact_sensitive_fields
from app.main import app


@pytest.fixture
def isolated_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'tracing.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_session():
        session = SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    stream = io.StringIO()
    capture_handler = logging.StreamHandler(stream)
    capture_handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=[
                structlog.contextvars.merge_contextvars,
                structlog.stdlib.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                redact_sensitive_fields,
            ],
        )
    )
    netpulse_logger = logging.getLogger("netpulse")
    netpulse_logger.addHandler(capture_handler)
    try:
        with TestClient(app) as client:
            yield client, SessionLocal, stream
    finally:
        netpulse_logger.removeHandler(capture_handler)
        app.dependency_overrides.clear()
        engine.dispose()


def parse_captured_json(captured: str):
    records = []
    for line in captured.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def test_supplied_request_id_is_returned_and_logged(isolated_client):
    client, _, stream = isolated_client

    response = client.get("/health", headers={"X-Request-ID": "lab-trace-101"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "lab-trace-101"
    records = parse_captured_json(stream.getvalue())
    completion = next(record for record in records if record.get("event") == "request_completed")
    assert completion["request_id"] == "lab-trace-101"
    assert completion["status_code"] == 200


def test_generated_request_id_is_safe(isolated_client):
    client, _, _ = isolated_client

    generated = client.get("/health")
    invalid = client.get("/health", headers={"X-Request-ID": "bad header!"})

    assert re.fullmatch(r"[0-9a-f]{32}", generated.headers["X-Request-ID"])
    assert re.fullmatch(r"[0-9a-f]{32}", invalid.headers["X-Request-ID"])


def test_redaction_masks_fake_sensitive_value():
    event = {
        "event": "redaction_demo",
        "device_id": "RTR-TEST",
        "token": "DEMO-DO-NOT-USE",
    }
    event = redact_sensitive_fields(None, "info", event)
    rendered = structlog.processors.JSONRenderer()(None, "info", event)

    assert "***" in rendered
    assert "RTR-TEST" in rendered
    assert "DEMO-DO-NOT-USE" not in rendered


def test_status_transition_creates_one_alert_and_logs_trace(isolated_client):
    client, SessionLocal, stream = isolated_client
    headers = {"X-Request-ID": "lab-trace-401"}

    assert client.post("/devices", json={
        "device_id": "RTR-401",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.41",
        "status": "online",
    }).status_code == 201

    assert client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers=headers).headers["X-Request-ID"] == "lab-trace-401"
    assert client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers=headers).status_code == 200

    with SessionLocal() as session:
        alerts = session.scalars(select(AlertRow)).all()
        assert len(alerts) == 1
        assert alerts[0].device_id == "RTR-401"

    records = parse_captured_json(stream.getvalue())
    matching = [record for record in records if record.get("request_id") == "lab-trace-401"]
    events = {record.get("event") for record in matching}
    assert "device_status_changed" in events
    assert "offline_alert_created" in events
    assert "request_completed" in events


def test_domain_404_logs_warning_and_request_completion(isolated_client):
    client, _, stream = isolated_client
    headers = {"X-Request-ID": "lab-trace-301"}

    response = client.get("/devices/unknown-404", headers=headers)

    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "lab-trace-301"
    records = parse_captured_json(stream.getvalue())
    matching = [record for record in records if record.get("request_id") == "lab-trace-301"]
    warning = next(record for record in matching if record.get("event") == "device_not_found")
    completion = next(record for record in matching if record.get("event") == "request_completed")
    assert warning["level"] == "warning"
    assert warning["device_id"] == "unknown-404"
    assert completion["status_code"] == 404

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import AlertRow, Base, DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def session(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    database_session = SessionLocal()
    yield database_session
    database_session.close()
    engine.dispose()


def make_device(device_id: str, device_type: str = "router", status: str = "online"):
    return DeviceCreate(
        device_id=device_id,
        name=f"Device {device_id}",
        device_type=device_type,
        ip_address="192.168.10.1",
        status=status,
    )


def test_create_read_update_summary_and_persistence(session):
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.register(make_device("RTR-201"))
    service.register(make_device("SW-202", "switch", "offline"))

    summary = service.get_device_summary()
    assert summary.total_devices == 2
    assert summary.online_count == 1
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]

    session.commit()
    assert service.get_device("RTR-201").status == "online"


def test_duplicate_missing_and_single_alert(session):
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    device = make_device("RTR-201")
    service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)

    with pytest.raises(DeviceNotFoundError):
        service.get_device("missing")

    service.update_status("RTR-201", "offline")
    service.update_status("RTR-201", "offline")
    session.commit()

    alerts = session.scalars(select(AlertRow)).all()
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-201"


def test_failed_transaction_rolls_back_status_and_alert(session):
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.register(make_device("RTR-201"))
    session.commit()

    service.update_status("RTR-201", "offline")
    try:
        from app.events import create_offline_alert
        create_offline_alert(service.repository, "RTR-201")
        raise RuntimeError("deliberate test failure")
    except RuntimeError:
        session.rollback()

    row = session.get(DeviceRow, "RTR-201")
    alert_count = len(session.scalars(select(AlertRow)).all())
    assert row.status == "online"
    assert alert_count == 0


def test_persistence_across_separate_sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'persistent.db'}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as first:
        repository = SQLAlchemyDeviceRepository(first)
        DeviceService(repository).register(make_device("RTR-201"))
        first.commit()

    with SessionLocal() as second:
        row = second.get(DeviceRow, "RTR-201")
        assert row is not None
        assert row.name == "Device RTR-201"

    engine.dispose()

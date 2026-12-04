from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import Base, DeviceRow


DATABASE_URL = "sqlite:///./sqlite_crud_demo.db"


def main() -> None:
    engine = create_engine(DATABASE_URL)
    Base.metadata.create_all(bind=engine)

    with Session(engine) as session:
        existing = session.get(DeviceRow, "CRUD-101")
        if existing is not None:
            session.delete(existing)
            session.commit()

        device = DeviceRow(
            device_id="CRUD-101",
            name="CRUD Sample",
            device_type="server",
            ip_address="192.168.10.100",
            status="online",
        )
        session.add(device)
        session.commit()
        print("Create: added CRUD-101")

        found = session.get(DeviceRow, "CRUD-101")
        print("Read:", found.device_id if found is not None else None)

        found.status = "offline"
        session.commit()
        print("Update: CRUD-101 status is offline")

        session.delete(found)
        session.commit()
        print("Delete: removed CRUD-101")

    engine.dispose()


if __name__ == "__main__":
    main()

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Enum, Integer, String
from app.database import Base
from app.status_rules import ParcelStatus


def utc_now():
    return datetime.now(timezone.utc)


class Parcel(Base):
    __tablename__ = "parcels"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    tracking_number = Column(String(100), unique=True, nullable=False, index=True)
    sender_name = Column(String(255), nullable=False)
    receiver_name = Column(String(255), nullable=False)
    destination = Column(String(500), nullable=False)
    status = Column(
        Enum(ParcelStatus, native_enum=False),
        nullable=False,
        default=ParcelStatus.PENDING,
        index=True,
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )
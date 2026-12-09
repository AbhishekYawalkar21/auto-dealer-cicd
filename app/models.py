from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Integer, String
from app.database import Base


class ServiceBooking(Base):
    __tablename__ = "service_bookings"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_reg = Column(String(20), nullable=False, index=True)
    owner_name = Column(String(100), nullable=False)
    service_type = Column(String(100), nullable=False)
    status = Column(String(30), default="SCHEDULED", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
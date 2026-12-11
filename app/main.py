import os
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import ServiceBooking

APP_VERSION = os.getenv("APP_VERSION", "1.2.0")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Auto Dealer Service Tracker", version=APP_VERSION, lifespan=lifespan)


class BookingCreate(BaseModel):
    vehicle_reg: str = Field(..., min_length=4, max_length=20, examples=["KA01AB1234"])
    owner_name: str = Field(..., min_length=2, max_length=100, examples=["Rohan Kulkarni"])
    service_type: str = Field(..., min_length=3, max_length=100, examples=["Periodic Maintenance"])


class BookingResponse(BookingCreate):
    id: int
    status: str
    model_config = ConfigDict(from_attributes=True)


@app.get("/", response_class=HTMLResponse)
def root():
    return f"""
    <!doctype html>
    <html>
    <head>
      <title>Auto Dealer Service Tracker</title>
      <style>
        body {{ font-family: system-ui, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 16px; color: #1f2937; }}
        form {{ display: grid; gap: 10px; background: #f8fafc; padding: 16px; border-radius: 8px; border: 1px solid #cbd5e1; }}
        input, button {{ padding: 10px; font-size: 14px; border-radius: 6px; border: 1px solid #cbd5e1; }}
        button {{ background: #1d4ed8; color: white; border: none; cursor: pointer; font-weight: 600; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
        th, td {{ border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }}
      </style>
    </head>
    <body>
      <h2>Auto Dealer Vehicle Service Tracker <small>(v{APP_VERSION})</small></h2>
      <form id="bookingForm">
        <input id="reg" placeholder="Vehicle Reg (e.g. KA01AB1234)" required />
        <input id="owner" placeholder="Owner Name" required />
        <input id="type" placeholder="Service Type (e.g. Brake Inspection)" required />
        <button type="submit">Book Service</button>
      </form>
      <h3>Service History</h3>
      <table>
        <thead><tr><th>ID</th><th>Vehicle</th><th>Owner</th><th>Service</th><th>Status</th></tr></thead>
        <tbody id="rows"></tbody>
      </table>
      <script>
        async function loadBookings() {{
          const res = await fetch('/bookings');
          const data = await res.json();
          document.getElementById('rows').innerHTML = data.map(b =>
            `<tr><td>${{b.id}}</td><td>${{b.vehicle_reg}}</td><td>${{b.owner_name}}</td><td>${{b.service_type}}</td><td>${{b.status}}</td></tr>`
          ).join('');
        }}
        document.getElementById('bookingForm').onsubmit = async (e) => {{
          e.preventDefault();
          await fetch('/bookings', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{
              vehicle_reg: document.getElementById('reg').value,
              owner_name: document.getElementById('owner').value,
              service_type: document.getElementById('type').value
            }})
          }});
          e.target.reset();
          loadBookings();
        }};
        loadBookings();
      </script>
    </body>
    </html>
    """


@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    if os.getenv("SIMULATE_FAILURE", "false").lower() == "true":
        raise HTTPException(status_code=500, detail="Simulated release failure")
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unreachable: {exc}") from exc
    return {"status": "healthy", "version": APP_VERSION}


@app.post("/bookings", response_model=BookingResponse, status_code=201)
def create_booking(payload: BookingCreate, db: Session = Depends(get_db)):
    booking = ServiceBooking(
        vehicle_reg=payload.vehicle_reg.upper(),
        owner_name=payload.owner_name,
        service_type=payload.service_type,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


@app.get("/bookings", response_model=list[BookingResponse])
def list_bookings(vehicle_reg: str | None = None, db: Session = Depends(get_db)):
    query = db.query(ServiceBooking)
    if vehicle_reg:
        query = query.filter(ServiceBooking.vehicle_reg == vehicle_reg.upper())
    return query.order_by(ServiceBooking.id.desc()).all()
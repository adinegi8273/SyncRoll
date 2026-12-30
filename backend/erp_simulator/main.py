"""A pretend college ERP, used until we have access to a real one.

It keeps data in memory, so everything is cleared when it restarts.
"""

import secrets
from datetime import datetime
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from backend.app.core.config import settings


class AttendanceIn(BaseModel):

    attendance_id: str
    version: int
    roll_number: str
    subject_code: str
    section: str
    class_starts_at: datetime
    status: str


class OutageIn(BaseModel):

    down: bool


app = FastAPI(title="Simulated college ERP")

lock = Lock()
records: dict[str, AttendanceIn] = {}
state = {"down": False}


def check_key(x_api_key: Annotated[str, Header()] = ""):

    expected = settings.erp_api_key.get_secret_value()

    if not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "Wrong API key")


@app.post("/attendance", dependencies=[Depends(check_key)])
def receive_attendance(data: AttendanceIn):

    if state["down"]:
        raise HTTPException(503, "ERP is down for maintenance")

    with lock:

        saved = records.get(data.attendance_id)

        # A repeated or older message must not undo newer data.
        if saved is not None and data.version <= saved.version:
            return {"result": "ignored", "version": saved.version}

        records[data.attendance_id] = data

    return {"result": "saved", "version": data.version}


@app.get("/attendance", dependencies=[Depends(check_key)])
def list_attendance():

    with lock:
        return list(records.values())


@app.post("/simulator/outage", dependencies=[Depends(check_key)])
def set_outage(data: OutageIn):
    """Turn the ERP off or on, to test retries."""

    state["down"] = data.down

    return state

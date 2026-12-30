import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.services.erp import (
    ERPClient,
    ERPRejectedError,
    ERPUnavailableError
)
from backend.erp_simulator import main as simulator


PAYLOAD = {
    "attendance_id": "a1",
    "version": 2,
    "roll_number": "CSE001",
    "subject_code": "DBMS",
    "section": "A",
    "class_starts_at": "2026-12-29T04:30:00+00:00",
    "status": "present"
}


@pytest.fixture
def erp():

    simulator.records.clear()
    simulator.state["down"] = False

    client = ERPClient()
    client.http = TestClient(
        simulator.app,
        headers={"X-API-Key": settings.erp_api_key.get_secret_value()}
    )

    yield client

    simulator.records.clear()
    simulator.state["down"] = False


def test_older_version_does_not_overwrite(erp):

    erp.send(PAYLOAD)
    erp.send(PAYLOAD | {"version": 1, "status": "absent"})

    assert simulator.records["a1"].status == "present"


def test_outage_and_wrong_key_are_temporary(erp):

    simulator.state["down"] = True
    with pytest.raises(ERPUnavailableError):
        erp.send(PAYLOAD)

    simulator.state["down"] = False
    erp.http.headers["X-API-Key"] = "wrong"
    with pytest.raises(ERPUnavailableError):
        erp.send(PAYLOAD)


def test_bad_data_is_permanent(erp):

    with pytest.raises(ERPRejectedError):
        erp.send(PAYLOAD | {"class_starts_at": "not a date"})

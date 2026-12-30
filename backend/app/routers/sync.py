from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.dependencies import require_faculty, require_staff
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.schemas.attendance import (
    OfflineBundle,
    SyncRequest,
    SyncResponse
)
from backend.app.services.classes import build_offline_bundle
from backend.app.services.sync import process_batch


router = APIRouter(prefix="/api/v1/sync", tags=["Synchronization"])


@router.get("/bundle", response_model=OfflineBundle)
def read_offline_bundle(
    db: Annotated[Session, Depends(get_db)],
    faculty: Annotated[User, Depends(require_faculty)],
    days_back: Annotated[int, Query(ge=0, le=60)] = 14,
    days_ahead: Annotated[int, Query(ge=0, le=60)] = 14
):

    now = datetime.now(timezone.utc)

    return {
        "generated_at": now,
        "sessions": build_offline_bundle(
            db,
            faculty,
            now - timedelta(days=days_back),
            now + timedelta(days=days_ahead)
        )
    }


@router.post("/attendance", response_model=SyncResponse)
def sync_attendance(
    data: SyncRequest,
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[User, Depends(require_staff)]
):

    return {"results": process_batch(db, staff, data.operations)}

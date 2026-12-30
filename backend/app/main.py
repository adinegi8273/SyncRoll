import mimetypes

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.config import BASE_DIR
from backend.app.core.exceptions import ServiceError
from backend.app.database.session import engine
from backend.app.routers.academic import router as academic_router
from backend.app.routers.admin import router as admin_router
from backend.app.routers.auth import router as auth_router
from backend.app.routers.classes import router as classes_router
from backend.app.routers.departments import router as departments_router
from backend.app.routers.profiles import router as profiles_router
from backend.app.routers.reports import router as reports_router
from backend.app.routers.sync import router as sync_router
from backend.app.routers.users import router as users_router


app = FastAPI(
    title="SyncRoll API",
    description=(
        "Offline-first attendance and "
        "ERP synchronization platform"
    ),
    version="2.0.0"
)


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(departments_router)
app.include_router(profiles_router)
app.include_router(academic_router)
app.include_router(classes_router)
app.include_router(sync_router)
app.include_router(reports_router)
app.include_router(admin_router)


@app.exception_handler(ServiceError)
def handle_service_error(request: Request, exc: ServiceError):

    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )


@app.get("/")
def root():

    return {
        "message": "Welcome to SyncRoll API",
        "version": "2.0.0"
    }


@app.get("/api/v1/health")
def health_check():

    return {
        "status": "healthy",
        "service": "syncroll-backend"
    }


@app.get("/api/v1/health/ready")
def readiness_check():
    """Can we really save data? The web app asks this before syncing."""

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "database unavailable"}
        )

    return {"status": "ready"}


# After "npm run build", the web app opens at /app/
WEB_APP = BASE_DIR / "web" / "dist"

# Some Windows computers call .js files "text/plain", and then the
# browser refuses to run them.
mimetypes.add_type("text/javascript", ".js")

if WEB_APP.is_dir():
    app.mount("/app", StaticFiles(directory=WEB_APP, html=True), name="web")

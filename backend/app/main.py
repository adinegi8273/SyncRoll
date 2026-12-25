from fastapi import FastAPI

app = FastAPI(title="SyncRoll API", description="Offline-first attendance and ERP synchronization platform", version="2.0.0")


@app.get("/")
def root():
    return { "message": "Welcome to SyncRoll API", "version": "2.0.0" }


@app.get("/api/v1/health")
def health_check():
    return { "status": "healthy","service": "syncroll-backend" }
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api import analysis
from app.api.papers import router
from app.core.database import Base, engine, get_db
from app.models import AgentLog, AgentRun

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    try:
        with Session(engine) as db:
            now = datetime.now(UTC).replace(tzinfo=None)
            stale_runs = (
                db.query(AgentRun)
                .filter(AgentRun.status.in_(("queued", "running")))
                .all()
            )
            for run in stale_runs:
                run.status = "failed"
            stale_logs = (
                db.query(AgentLog)
                .filter(AgentLog.status == "running")
                .all()
            )
            for log in stale_logs:
                log.status = "failed"
                log.error = log.error or "Server restarted while analysis was in progress."
                log.finished_at = now
            if stale_runs or stale_logs:
                db.commit()
    except OperationalError:
        pass
    yield


app = FastAPI(title="PaperPilot API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(analysis.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/database-health")
def database_health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1 FROM papers LIMIT 1"))
    return {"status": "ok"}


if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found.")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

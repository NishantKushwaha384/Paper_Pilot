from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.workflow import run
from app.api.papers import find
from app.config import Settings, get_settings
from app.core.database import get_db
from app.models import AgentRun, Paper
from app.services.llm import LLM, get_fast_llm, get_llm
from app.services.report import render
from app.services.retrieval import Embed, get_embedder, search

router = APIRouter(prefix="/api", tags=["analysis"])


def find_run(run_id: int, db: Session = Depends(get_db)) -> AgentRun:
    record = db.get(AgentRun, run_id)
    if record is None:
        raise HTTPException(404, "Run not found.")
    return record


@router.get("/search/{paper_id}")
def semantic_search(
    q: str,
    k: int = 5,
    paper: Paper = Depends(find),
    embed: Embed = Depends(get_embedder),
    settings: Settings = Depends(get_settings),
):
    hits = search(paper, q, embed, settings, max(1, min(k, 20)))
    return [
        {"chunk_id": c.id, "page": c.page_number, "text": c.text, "score": s} for c, s in hits
    ]


@router.post("/analysis/{paper_id}/start", status_code=202)
def start(
    tasks: BackgroundTasks,
    paper: Paper = Depends(find),
    db: Session = Depends(get_db),
    llm: LLM = Depends(get_llm),
    fast_llm: LLM = Depends(get_fast_llm),
    embed: Embed = Depends(get_embedder),
    settings: Settings = Depends(get_settings),
):
    if paper.status != "ready":
        raise HTTPException(409, "Paper has no extractable text.")
    active = db.scalar(
        select(AgentRun.id).where(
            AgentRun.paper_id == paper.id,
            AgentRun.status.in_(("queued", "running")),
        )
    )
    if active is not None:
        raise HTTPException(409, "An analysis run is already in progress for this paper.")
    record = AgentRun(paper_id=paper.id)
    db.add(record)
    db.commit()
    tasks.add_task(run, db.get_bind(), record.id, llm, embed, settings, fast_llm)
    return {"run_id": record.id}


@router.get("/analysis/{run_id}/status")
def status(record: AgentRun = Depends(find_run)):
    keys = ("agent", "status", "error", "started_at", "finished_at")
    return {
        "status": record.status,
        "logs": [{k: getattr(log, k) for k in keys} for log in record.logs],
    }


@router.get("/analysis/{run_id}/result")
def result(record: AgentRun = Depends(find_run)):
    return record.result


@router.get("/reports/{run_id}", response_class=PlainTextResponse)
def report(record: AgentRun = Depends(find_run)):
    if record.status != "completed":
        raise HTTPException(409, "Run is not completed.")
    return render(record.result)


@router.get("/runs")
def list_runs(paper_id: int | None = None, db: Session = Depends(get_db)):
    query = select(AgentRun).order_by(AgentRun.id.desc())
    if paper_id is not None:
        query = query.where(AgentRun.paper_id == paper_id)
    keys = ("id", "paper_id", "status", "created_at")
    return [{k: getattr(run, k) for k in keys} for run in db.scalars(query)]

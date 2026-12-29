from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.database import get_db
from app.models import Paper
from app.services import papers
from app.services.pdf import InvalidPDF

router = APIRouter(prefix="/api/papers", tags=["papers"])


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_name: str
    title: str | None
    page_count: int
    pages_without_text: int
    status: str
    created_at: datetime


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    page_number: int
    text: str


def find(paper_id: int, db: Session = Depends(get_db)) -> Paper:
    paper = db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(404, "Paper not found.")
    return paper


@router.post("/upload", response_model=PaperOut, status_code=201)
def upload(
    file: UploadFile,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB.")
    try:
        return papers.ingest(db, settings, file.filename or "paper.pdf", data)
    except InvalidPDF as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("", response_model=list[PaperOut])
def list_papers(db: Session = Depends(get_db)):
    return db.scalars(select(Paper).order_by(Paper.id.desc())).all()


@router.get("/{paper_id}", response_model=PaperOut)
def get_paper(paper: Paper = Depends(find)):
    return paper


@router.get("/{paper_id}/chunks", response_model=list[ChunkOut])
def get_chunks(paper: Paper = Depends(find)):
    return paper.chunks


@router.get("/{paper_id}/file")
def get_file(paper: Paper = Depends(find), settings: Settings = Depends(get_settings)):
    path = settings.upload_dir / paper.stored_name
    if not path.is_file():
        raise HTTPException(404, "PDF file not found.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=paper.original_name,
        content_disposition_type="inline",
    )


@router.delete("/{paper_id}", status_code=204)
def delete(
    paper: Paper = Depends(find),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    path = settings.upload_dir / paper.stored_name
    (settings.index_dir / f"{paper.id}.faiss").unlink(missing_ok=True)
    db.delete(paper)
    db.commit()
    path.unlink(missing_ok=True)

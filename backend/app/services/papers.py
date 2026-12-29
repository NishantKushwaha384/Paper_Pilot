from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import Settings
from app.models import DocumentChunk, Paper
from app.services import pdf


def ingest(db: Session, settings: Settings, name: str, data: bytes) -> Paper:
    extracted = pdf.extract(data)
    chunks = pdf.chunk_pages(extracted.pages, settings.chunk_words, settings.chunk_overlap)
    missing = extracted.pages_without_text
    paper = Paper(
        original_name=name,
        stored_name=f"{uuid4().hex}.pdf",
        title=extracted.title,
        page_count=len(extracted.pages),
        pages_without_text=missing,
        status="needs_ocr" if missing == len(extracted.pages) else "ready",
        chunks=[
            DocumentChunk(chunk_index=i, page_number=page, text=text)
            for i, (page, text) in enumerate(chunks)
        ],
    )
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / paper.stored_name
    path.write_bytes(data)
    try:
        db.add(paper)
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return paper

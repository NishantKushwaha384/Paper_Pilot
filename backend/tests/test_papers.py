import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.database import Base, get_db, make_engine
from app.main import app
from app.models import DocumentChunk
from app.services.pdf import chunk_pages


@pytest.fixture
def env(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/t.db")
    Base.metadata.create_all(engine)
    settings = Settings(upload_dir=tmp_path / "up", max_upload_mb=1)

    def db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides = {get_db: db, get_settings: lambda: settings}
    yield TestClient(app), engine, settings
    app.dependency_overrides = {}


def make_pdf(*pages: str) -> bytes:
    doc = pymupdf.open()
    for body in pages:
        doc.new_page().insert_text((72, 72), body)
    return doc.tobytes()


def upload(client, data):
    return client.post("/api/papers/upload", files={"file": ("a.pdf", data)})


def test_upload_keeps_pages_and_delete_cascades(env):
    client, engine, settings = env
    body = upload(client, make_pdf("First page about retrieval.", "Second page about results.")).json()
    assert body["status"] == "ready" and body["page_count"] == 2
    chunks = client.get(f"/api/papers/{body['id']}/chunks").json()
    assert [c["page_number"] for c in chunks] == [1, 2]
    assert client.delete(f"/api/papers/{body['id']}").status_code == 204
    with Session(engine) as db:
        assert db.scalar(select(func.count(DocumentChunk.id))) == 0
    assert not list(settings.upload_dir.iterdir())


def test_invalid_oversized_and_image_only(env):
    client = env[0]
    assert upload(client, b"hello").status_code == 400
    assert upload(client, b"%PDF-broken").status_code == 400
    assert upload(client, b"0" * (1024 * 1024 + 1)).status_code == 413
    assert upload(client, make_pdf("")).json()["status"] == "needs_ocr"


def test_chunk_overlap():
    chunks = chunk_pages(["a b c d e"], size=3, overlap=1)
    assert chunks == [(1, "a b c"), (1, "c d e")]


def test_missing_pdf_file_returns_404(env):
    client, _, settings = env
    body = upload(client, make_pdf("Page one text.")).json()
    for path in settings.upload_dir.iterdir():
        path.unlink()
    assert client.get(f"/api/papers/{body['id']}/file").status_code == 404

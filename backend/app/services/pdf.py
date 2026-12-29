from dataclasses import dataclass

import pymupdf

MIN_PAGE_CHARS = 20


class InvalidPDF(ValueError):
    pass


@dataclass
class ExtractedPDF:
    title: str | None
    pages: list[str]

    @property
    def pages_without_text(self) -> int:
        return sum(len(page) < MIN_PAGE_CHARS for page in self.pages)


def extract(data: bytes) -> ExtractedPDF:
    if not data.startswith(b"%PDF-"):
        raise InvalidPDF("File is not a PDF.")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise InvalidPDF("Password-protected PDFs are not supported.")
            pages = [page.get_text(sort=False).strip() for page in doc]
            title = (doc.metadata or {}).get("title") or None
    except InvalidPDF:
        raise
    except Exception as exc:
        raise InvalidPDF("PDF is damaged or unreadable.") from exc
    if not pages:
        raise InvalidPDF("PDF has no pages.")
    return ExtractedPDF(title, pages)


def chunk_pages(pages: list[str], size: int, overlap: int) -> list[tuple[int, str]]:
    """Split each page separately, so every chunk has exactly one page number."""
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and smaller than chunk size")
    chunks: list[tuple[int, str]] = []
    for number, text in enumerate(pages, start=1):
        words = text.split()
        for start in range(0, len(words), size - overlap):
            chunks.append((number, " ".join(words[start : start + size])))
            if start + size >= len(words):
                break
    return chunks

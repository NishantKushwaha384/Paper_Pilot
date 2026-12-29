# Progress

## Done
- FastAPI, SQLite (foreign keys on), Alembic migration for papers and document_chunks
- PDF validation, page-wise extraction, image-only detection (no OCR)
- Page-bounded chunking: each chunk cites one page. Trade-off: text spanning a page break is split.

- FAISS search, OpenAI-compatible LLM client, 5 agents, quote checking, reproducibility, report

## Remaining
- Annotated dataset and measured results, baseline A/B/C comparison, charts
- Multi-paper comparison, Settings page, PDF.js highlighting, literature review
- Claims/Evidence/Report/ReproducibilityItem/User tables (results are stored as JSON on the run)
- Not tested with the real embedding model or a real LLM

## Known limits
- Full-text agents read only the first max_context_words; the report states coverage
- A matching quote proves the text exists, not that it supports the verdict
- A server restart leaves an in-progress run as "running"

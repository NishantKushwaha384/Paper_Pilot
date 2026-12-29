# Paper_Pilot

PaperPilot is a research assistant for analyzing academic papers. It ingests PDFs, extracts page-bounded text, finds relevant passages, and runs an agent workflow that produces a report with citations to the source text.

## What it does

- Uploads, lists, views, and deletes research-paper PDFs.
- Extracts text page by page with PyMuPDF and records pages without extractable text.
- Splits text into page-bounded chunks, embeds them, and searches them with FAISS.
- Runs a five-step analysis workflow and records step status and logs.
- Checks that cited quotes occur in passages shown to the model.
- Produces a report in code from the analysis result.
- Uses SQLite for paper and analysis metadata, with Alembic migrations.
- Calls an OpenAI-compatible chat-completions endpoint. Ollama can provide a local endpoint; the current local example uses `qwen2.5:7b`.

## How it is organized

```text
Paper_Pilot/
├── backend/
│   ├── app/
│   │   ├── agents/          # Analysis workflow and agent schemas
│   │   ├── api/             # FastAPI paper and analysis routes
│   │   ├── core/            # Database setup and shared infrastructure
│   │   ├── services/        # PDF ingestion, embeddings/search, LLM, reports
│   │   ├── config.py        # Environment-backed application settings
│   │   ├── main.py          # FastAPI application and health endpoints
│   │   └── models.py        # SQLAlchemy database models
│   ├── migrations/          # Alembic migration environment and revisions
│   ├── tests/               # Backend workflow and API tests
│   ├── data/                # Runtime data location (contents ignored by Git)
│   ├── .env.example         # Safe starting point for local configuration
│   ├── alembic.ini          # Alembic configuration
│   ├── requirements.txt     # Python dependencies
│   └── ruff.toml            # Ruff lint configuration
├── frontend/
│   ├── src/
│   │   ├── pages/           # Library and paper-analysis workspace
│   │   ├── api.ts           # Frontend API client
│   │   ├── types.ts         # Shared frontend types
│   │   ├── main.tsx         # React entry point and app routes
│   │   └── index.css        # Global styles
│   ├── index.html           # Vite HTML entry
│   ├── package.json         # Frontend scripts and dependencies
│   └── vite.config.ts       # Vite and local API proxy configuration
├── docs/
│   ├── architecture.md      # System design and data flow
│   └── progress.md          # Implemented work, remaining work, limitations
├── research/
│   ├── evaluation_dataset/  # Template for manually annotated papers
│   └── evaluate.py          # Evaluation runner
├── .gitignore
└── README.md
```

### Request and analysis flow

The React frontend calls the FastAPI backend. During local development, Vite proxies `/api` requests to `http://localhost:8000`. Paper routes save uploaded PDFs and extracted chunks; analysis routes run semantic search and launch the analysis workflow. Embeddings and FAISS indexes support passage retrieval. The workflow uses an OpenAI-compatible LLM endpoint and stores its result and step logs in SQLite. Reports are rendered from the stored result.

## Requirements

- Python 3.11 or newer
- Node.js and npm
- Ollama for local inference, or another reachable OpenAI-compatible chat-completions API

The embedding model (`BAAI/bge-small-en-v1.5`) is downloaded on first use and needs network access then.

## Local setup

### Backend

From the repository root in PowerShell:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen2.5:7b
alembic upgrade head
python -m uvicorn app.main:app --reload
```

The API is at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. Ollama must be running locally for local model requests. The alternative direct entry point is `python app\main.py` from `backend/` or `python main.py` from `backend/app/`; direct script mode does not enable auto-reload.

Edit `backend/.env` to select the model or endpoint. The `.env` file is local configuration and must not be committed. Settings use the `PAPERPILOT_` prefix. Common settings include:

| Variable | Purpose |
| --- | --- |
| `PAPERPILOT_DATABASE_URL` | SQLAlchemy database URL; defaults to a backend-local SQLite database |
| `PAPERPILOT_UPLOAD_DIR` | Directory for uploaded PDFs |
| `PAPERPILOT_MAX_UPLOAD_MB` | Maximum accepted PDF upload size |
| `PAPERPILOT_CHUNK_WORDS` / `PAPERPILOT_CHUNK_OVERLAP` | Text chunking parameters |
| `PAPERPILOT_EMBEDDING_MODEL` | Sentence-transformer embedding model |
| `PAPERPILOT_LLM_BASE_URL` | Base URL for the OpenAI-compatible LLM endpoint |
| `PAPERPILOT_LLM_MODEL` | Model identifier sent to that endpoint |
| `PAPERPILOT_LLM_API_KEY` | Optional endpoint API key; keep secrets out of source control |
| `PAPERPILOT_FAST_LLM_BASE_URL`, `PAPERPILOT_FAST_LLM_MODEL`, `PAPERPILOT_FAST_LLM_API_KEY` | Optional separate fast-model endpoint |
| `PAPERPILOT_MAX_CONTEXT_WORDS` | Maximum extracted text words sent for analysis |
| `PAPERPILOT_AUTH_REQUIRED` | Fail startup unless a valid single-user login is configured |
| `PAPERPILOT_AUTH_PASSWORD`, `PAPERPILOT_AUTH_SECRET` | Set both to enable login and signed HTTP-only sessions; required mode enforces strong lengths |
| `PAPERPILOT_AUTH_COOKIE_SECURE` | Set `true` when served over HTTPS; local HTTP example uses `false` |

### Frontend

In another terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL printed in the terminal (normally `http://localhost:5173`). Keep the backend running in the first terminal.

## API overview

- `GET /health` and `GET /database-health` — service and database health checks.
- `POST /api/papers/upload` — ingest a PDF (`multipart/form-data` field `file`).
- `GET /api/papers` and `GET /api/papers/{paper_id}` — list and retrieve papers.
- `GET /api/papers/{paper_id}/chunks` and `/file` — retrieve extracted chunks or the PDF.
- `DELETE /api/papers/{paper_id}` — delete a paper and its local search index.
- `GET /api/search/{paper_id}?q=...&k=5` — semantic passage search.
- `POST /api/analysis/{paper_id}/start` — start an analysis run.
- `GET /api/analysis/{run_id}/status` and `/result` — inspect run progress and result.
- `GET /api/reports/{run_id}` — retrieve the completed report as text.
- `GET /api/runs?paper_id=...` — list analysis runs.

## Checks

From `backend/`:

```powershell
pytest
ruff check app tests
```

From `frontend/`:

```powershell
npm run build
```

## Evaluation

Copy `research/evaluation_dataset/template.json`, annotate a paper, and use the command documented at the top of `research/evaluate.py`.

## Current limitations

- Scanned/image-only PDFs are detected but OCR is not implemented.
- Analysis reads up to `PAPERPILOT_MAX_CONTEXT_WORDS`; the report indicates its coverage.
- Quote validation checks that a quote appears in the supplied text, not that it supports the model's conclusion.
- An in-progress analysis may remain marked as running if the server stops unexpectedly.
- Evaluation data and real-model benchmark results are not yet included.
- Authentication is disabled by default for local development. Set both `PAPERPILOT_AUTH_PASSWORD` and `PAPERPILOT_AUTH_SECRET` to enable the single-user login before exposing an instance publicly.

See [docs/architecture.md](docs/architecture.md) for additional architecture notes and [docs/progress.md](docs/progress.md) for project status.
Fly.io container setup is documented in [docs/deployment.md](docs/deployment.md). It is prepared but not provisioned; Fly resources may incur charges.

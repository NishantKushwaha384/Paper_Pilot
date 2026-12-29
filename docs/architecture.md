# Architecture

React (frontend/) → FastAPI routes (app/api) → services (PDF, retrieval, LLM) and orchestrator (app/agents) → SQLite + FAISS.

- The orchestrator runs five fixed steps and logs each one; the UI polls every 2 seconds.
- The report is assembled by code, without a model call.
- A citation is kept only if its quote appears in a passage the model was shown.

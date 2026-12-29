# Fly.io deployment

The app can run as one container: the image builds the React frontend, serves it from FastAPI, and runs the API on port 8080. `fly.toml` configures HTTPS, health checks, automatic machine stop/start, and a persistent volume for SQLite, PDF uploads, and FAISS indexes.

## Current state, cost, and access

The Fly app shell has been created, but no machine, volume, or deployment has been provisioned. Fly.io can charge for the 4 GB machine and persistent volume even when the application is idle. `auto_stop_machines` can reduce compute charges but does not make storage or other usage free.

The deployment configuration requires authentication at startup. Set these values in the Fly dashboard's Secrets page before deploying:

- `PAPERPILOT_AUTH_PASSWORD`: unique password of at least 20 characters.
- `PAPERPILOT_AUTH_SECRET`: random signing secret of at least 32 characters.
- `PAPERPILOT_LLM_API_KEY`: Groq API key for the configured model.

The base URL and model ID (`https://api.groq.com/openai/v1` and `openai/gpt-oss-120b`) are already configured in `fly.toml`. Never put secret values in `fly.toml`, source control, or chat. `PAPERPILOT_AUTH_COOKIE_SECURE=true` is set because the service forces HTTPS.

The existing local Ollama endpoint (`localhost:11434`) is not reachable by a Fly machine. A cloud-compatible model endpoint is required for analysis after deployment.

## Provisioning after cost approval

1. Install and authenticate Fly's CLI, then verify the app name in `fly.toml` is available.
2. Set the three required secrets above in the Fly dashboard.
3. Confirm the `paperpilot_data` volume exists in the configured region; `initial_size` can create it on first launch.
4. Deploy from the repository root with `fly deploy`.
5. Verify `/health`, the login screen, and a test paper upload before using real papers.

The API currently has single-user password protection, not user accounts or per-user data isolation. Anyone with the configured password can access all papers in that deployment.

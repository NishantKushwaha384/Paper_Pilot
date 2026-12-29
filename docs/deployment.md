# Fly.io deployment

The app can run as one container: the image builds the React frontend, serves it from FastAPI, and runs the API on port 8080. `fly.toml` configures HTTPS, health checks, automatic machine stop/start, and a persistent volume for SQLite, PDF uploads, and FAISS indexes.

## Important: cost and access

This deployment has not been provisioned. Fly.io can charge for the 4 GB machine and persistent volume even when the application is idle. Do not create the Fly app, volume, or machine until the owner approves those costs. `auto_stop_machines` can reduce compute charges but does not make storage or other usage free.

The deployment configuration requires authentication at startup. Both `PAPERPILOT_AUTH_PASSWORD` and `PAPERPILOT_AUTH_SECRET` must be set as Fly secrets; use a unique password of at least 20 characters and a random signing secret of at least 32 characters. Also set `PAPERPILOT_LLM_BASE_URL`, `PAPERPILOT_LLM_MODEL`, and `PAPERPILOT_LLM_API_KEY` using the selected cloud provider. Never put these values in `fly.toml`, source control, or chat. `PAPERPILOT_AUTH_COOKIE_SECURE=true` is set in `fly.toml` because the service forces HTTPS.

The existing local Ollama endpoint (`localhost:11434`) is not reachable by a Fly machine. A cloud-compatible model endpoint is required for analysis after deployment.

## Provisioning after cost approval

1. Install and authenticate Fly's CLI, then verify the app name in `fly.toml` is available.
2. Set the required password, signing secret, and cloud-model settings in the Fly dashboard's secret settings.
3. Create the Fly app using `fly.toml`. Its `initial_size` mount setting can create the `paperpilot_data` volume on first launch; confirm it exists in the configured region before deploying.
4. Deploy from the repository root with `fly deploy`.
5. Verify `/health`, the login screen, and a test paper upload before using real papers.

The API currently has single-user password protection, not user accounts or per-user data isolation. Anyone with the configured password can access all papers in that deployment.

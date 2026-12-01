# Deploy SmartStudent AI (Python/FastAPI)

This app is Python-based, so it cannot be deployed to Freebuff Sites (Workers-only).
Use a Python-capable host (Render, Railway, Fly.io, VPS, etc.).

## Files added
- `requirements.txt` — pinned Python dependencies
- `Dockerfile` — container build
- `render.yaml` — Render blueprint (optional)
- `.dockerignore`

## Quick deploy (Render)
1. Push this folder to a Git repository.
2. In Render: **New + → Blueprint** (or Web Service) and select the repo.
3. Render will build the Docker image and mount a disk at `/app/data`.
4. Set environment variables (at least):
   - `SMARTSTUDENT_APP_URL` = your public URL (https://...)
   - `SMARTSTUDENT_SECURE_COOKIES` = `1`
   - `SMARTSTUDENT_OWNER_EMAIL`, `SMARTSTUDENT_OWNER_PASSWORD`
   - Optional: Google/SMTP/LLM keys.
5. Deploy. First boot creates the owner account and seeds data.

## Notes
- SQLite DB and uploads live in `/app/data` (mounted disk). Without a persistent disk, data resets on redeploy.
- Heavy ML deps (torch/transformers) are included. To reduce size/time, set:
  - `SMARTSTUDENT_ENABLE_SEMANTIC=false`
  - `SMARTSTUDENT_LOCAL_CHAT=off`
  and remove unused packages from `requirements.txt`.
- Do not commit `.env` (secrets). Set secrets in the host dashboard.
# UK Wind Forecast Monitor

A full-stack monitor for UK wind power forecasts.

Work in progress

## Run with Docker

```bash
docker compose up --build
```

Open the dashboard at http://localhost:8080. API docs are at http://localhost:8000/docs.

## Deployment (Vercel)

One Vercel project runs two services, defined in `vercel.json`:

- **web** — the Vite app in `frontend/`.
- **api** — FastAPI in `backend/`, entrypoint `app.main:app`.

Public traffic for `/api/…` is rewritten to the API service with the original path, so `/api/health` is still `/api/health` in FastAPI. Everything else is served by the web service. The browser calls relative `/api` URLs, so the dashboard and API stay on the same origin.

A service only ships files under its own root. The CSVs therefore live in `backend/data`, which is the loader’s default directory (`DATA_DIR` still overrides it).

Live dashboard: `<your-vercel-url>`
Live API: `<your-vercel-url>/api/health`
